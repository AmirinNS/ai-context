#!/usr/bin/env python3
"""
Semantic Search
Finds the parts of a project that match a question by meaning, not by keyword.

How it works:
1. Split each text file into overlapping chunks of lines.
2. Ask a local Ollama model to turn every chunk into a vector (an embedding).
3. Turn the question into a vector and rank the chunks by cosine similarity.

Vectors are cached in SQLite by content, so only changed chunks are embedded again.
"""

import argparse
import hashlib
import json
import math
import sqlite3
import sys
import urllib.error
import urllib.request
from array import array
from pathlib import Path

from ai_context_generator import (
    build_ignore_patterns,
    collect_files,
    load_gitignore_patterns,
)

DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MODEL = "nomic-embed-text"
DEFAULT_CACHE = Path.home() / ".cache" / "ai-context" / "embeddings.db"
MAX_FILE_SIZE = 1024 * 1024
CHUNK_LINES = 40
OVERLAP_LINES = 10
MAX_CHUNK_CHARS = 4000
BATCH_SIZE = 32


class EmbeddingError(Exception):
    """The embedding server could not be reached or gave an unusable answer."""


def chunk_text(text, size=CHUNK_LINES, overlap=OVERLAP_LINES):
    """Split text into (first_line, last_line, chunk). Lines are numbered from 1.

    The overlap keeps a function that crosses a boundary whole in one chunk.
    """
    lines = text.splitlines()
    chunks = []
    for start in range(0, len(lines), size - overlap):
        block = lines[start:start + size]
        body = "\n".join(block)[:MAX_CHUNK_CHARS]
        if body.strip():
            chunks.append((start + 1, start + len(block), body))
        if start + size >= len(lines):
            break
    return chunks


def with_task_prefix(texts, model, task):
    """nomic-embed-text was trained with a task prefix. Other models take plain text."""
    if model.split(":")[0].endswith("nomic-embed-text"):
        return [f"search_{task}: {text}" for text in texts]
    return list(texts)


def request_embeddings(texts, model, host):
    """Return one vector per text from Ollama's /api/embed endpoint."""
    request = urllib.request.Request(
        host.rstrip("/") + "/api/embed",
        data=json.dumps({"model": model, "input": texts}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            vectors = json.load(response).get("embeddings", [])
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace").strip()
        raise EmbeddingError(
            f"Ollama answered {error.code}: {detail}\nTry: ollama pull {model}"
        ) from error
    except (OSError, ValueError) as error:
        raise EmbeddingError(
            f"No usable answer from {host}: {error}\nIs Ollama running?"
        ) from error
    if len(vectors) != len(texts):
        raise EmbeddingError(f"Asked for {len(texts)} vectors, got {len(vectors)}")
    return vectors


def open_cache(path):
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    cache = sqlite3.connect(str(path))
    cache.execute(
        "CREATE TABLE IF NOT EXISTS embeddings (key TEXT PRIMARY KEY, vector BLOB NOT NULL)"
    )
    return cache


def embed_documents(texts, model, host, cache):
    """Return one vector per text, asking the model only for texts it has not seen."""
    prompts = with_task_prefix(texts, model, "document")
    keys = [hashlib.sha256(f"{model}\0{p}".encode("utf-8")).hexdigest() for p in prompts]
    vectors = {}
    missing = {}
    for key, prompt in zip(keys, prompts):
        row = cache.execute("SELECT vector FROM embeddings WHERE key = ?", (key,)).fetchone()
        if row:
            vectors[key] = array("f", row[0])
        else:
            missing[key] = prompt

    todo = list(missing.items())
    for start in range(0, len(todo), BATCH_SIZE):
        batch = todo[start:start + BATCH_SIZE]
        answers = request_embeddings([prompt for _, prompt in batch], model, host)
        with cache:  # commit each batch, so an interrupted run keeps its progress
            for (key, _), answer in zip(batch, answers):
                vectors[key] = array("f", answer)
                cache.execute(
                    "INSERT OR REPLACE INTO embeddings VALUES (?, ?)",
                    (key, vectors[key].tobytes()),
                )
    return [vectors[key] for key in keys]


def cosine_similarity(a, b):
    """1.0 means the same direction (same meaning), 0.0 means unrelated."""
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


def load_chunks(project_path, extra_ignore=None):
    """Chunk every text file that ai_context_generator would export."""
    files = collect_files(
        project_path,
        build_ignore_patterns(extra_ignore=extra_ignore),
        load_gitignore_patterns(project_path),
        project_path,
        MAX_FILE_SIZE,
    )
    chunks = []
    for info in sorted(files, key=lambda f: f["rel_path"].as_posix()):
        text = info["path"].read_text(encoding="utf-8", errors="replace")
        for first, last, body in chunk_text(text):
            chunks.append({
                "file": info["rel_path"].as_posix(),
                "first": first,
                "last": last,
                "text": body,
            })
    return chunks


def search(question, chunks, model, host, cache, limit=5):
    """Return the best chunks for the question, highest score first."""
    # shortcut: compares every chunk in plain Python. Move to a vector index
    # (such as sqlite-vec) if projects reach tens of thousands of chunks.
    vectors = embed_documents(
        [f"{chunk['file']}\n{chunk['text']}" for chunk in chunks], model, host, cache
    )
    target = request_embeddings(with_task_prefix([question], model, "query"), model, host)[0]
    scored = [
        {**chunk, "score": cosine_similarity(target, vector)}
        for chunk, vector in zip(chunks, vectors)
    ]
    return sorted(scored, key=lambda chunk: chunk["score"], reverse=True)[:limit]


def format_results(question, results):
    parts = [f"# Search results for: {question}\n"]
    for result in results:
        parts.append(
            f"{'=' * 80}\n"
            f"FILE: {result['file']} (lines {result['first']}-{result['last']}, "
            f"score {result['score']:.3f})\n"
            f"{'=' * 80}\n{result['text']}\n"
        )
    return "\n".join(parts)


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def main():
    parser = argparse.ArgumentParser(
        description="Find the parts of a project that match a question by meaning"
    )
    parser.add_argument("question", help="What to look for, in plain words")
    parser.add_argument("path", nargs="?", default=".", help="Path to project directory")
    parser.add_argument("-n", "--limit", type=positive_int, default=5,
                        help="Number of results (default: 5)")
    parser.add_argument("-o", "--output", help="Write the results to a file")
    parser.add_argument("--extra-ignore", help="Additional patterns to ignore (comma-separated)")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Ollama embedding model (default: {DEFAULT_MODEL})")
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help=f"Ollama address; your files are sent here (default: {DEFAULT_HOST})")
    args = parser.parse_args()

    project_path = Path(args.path).resolve()
    if not project_path.is_dir():
        print(f"Error: Path '{args.path}' is not a directory", file=sys.stderr)
        return 1

    chunks = load_chunks(project_path, args.extra_ignore)
    if not chunks:
        print("No text files found. Check your ignore patterns.", file=sys.stderr)
        return 1

    cache = open_cache(DEFAULT_CACHE)
    try:
        results = search(args.question, chunks, args.model, args.host, cache, args.limit)
    except EmbeddingError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        cache.close()

    report = format_results(args.question, results)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {len(results)} results to: {args.output}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
