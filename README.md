# ai-context

Pack a whole project into one text file you can paste into an LLM chat. It respects `.gitignore`, skips build output and binaries, and puts a project tree at the top so the model sees the structure before the code.

Standard library only. Python 3.8+. No install step.

## Tools

| Script | What it does |
| --- | --- |
| `ai_context_generator.py` | Writes every text file in a project to one file, with a tree and a `FILE:` header per file |
| `project_tree_generator.py` | Prints a Markdown project tree, optionally with sizes and a depth limit |
| `semantic_search.py` | Finds the parts of a project that match a question by meaning, using a local Ollama model |
| `python_gui_app.py` | Tkinter GUI over the export and tree tools |

## Usage

```bash
# Export a project to ai_context.txt
python ai_context_generator.py path/to/project

# Custom output, skip the tree, ignore extra patterns, skip folders
python ai_context_generator.py path/to/project -o context.txt --no-tree \
    --extra-ignore "*.csv,*.lock" --skip-folders "fixtures,migrations"

# Markdown tree, two levels deep, with file sizes
python project_tree_generator.py path/to/project -d 2 -s

# GUI
python python_gui_app.py
```

Run any script with `--help` for all options.

## Semantic search

A whole project is often too big for one chat. Ask a question instead and get only the parts that matter.

```bash
# Once: install Ollama (https://ollama.com), then get the embedding model
ollama pull nomic-embed-text

python semantic_search.py "where are passwords checked?" path/to/project

# Ten results, written to a file you can paste into a chat
python semantic_search.py "how are payments retried?" path/to/project -n 10 -o context.txt
```

How it works:

1. **Chunk.** Each file is split into blocks of 40 lines. Blocks overlap by 10 lines, so a function on a boundary stays whole in one of them.
2. **Embed.** Ollama turns each block into a vector. Blocks with similar meaning get vectors that point the same way.
3. **Cache.** Vectors are stored in SQLite under a hash of the model and the text, in `~/.cache/ai-context/`. Only changed blocks are embedded again.
4. **Rank.** The question becomes a vector too, and blocks are sorted by cosine similarity.

This is the retrieval half of RAG. You paste the results into the chat yourself.

Your files go only to the Ollama address you use, which is your own computer unless you pass `--host`. The search compares every block in plain Python, which suits a single project. Tens of thousands of blocks would need a vector index.

## Output format

```text
# AI Context - Project Files
Generated: 2026-11-11 11:31:39
Total files: 7

## Project Structure
...

## File Contents
================================================================================
FILE: gui.py
================================================================================
<file contents>
```

## What gets skipped

- Anything matched by the project's `.gitignore` and `~/.gitignore_global`
- Hidden files (unless `--include-hidden`)
- `.env` and `.env.*` files, always
- `node_modules`, virtualenvs, `__pycache__`, `dist`, `build`, logs, caches
- Files over 1 MB (change with `--max-size`)

Patterns match the whole name, so `build` skips a folder called `build` but keeps `builder.py`. Nested `.gitignore` files are not read.

## Tests

```bash
python -m unittest
```

The tests need no packages and no Ollama. CI runs them on Linux and Windows with Python 3.8 and 3.13.

## License

MIT
