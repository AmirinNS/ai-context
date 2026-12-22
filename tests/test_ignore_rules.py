import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ai_context_generator import (
    DEFAULT_IGNORE_PATTERNS,
    collect_files,
    parse_gitignore,
)

ROOT = Path(__file__).resolve().parent.parent


def write(base, rel, text="x = 1\n"):
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(script, *args):
    # An ASCII console is the worst case for the tree's box-drawing characters.
    env = {**os.environ, "PYTHONIOENCODING": "ascii"}
    return subprocess.run(
        [sys.executable, str(ROOT / script), *map(str, args)],
        capture_output=True, env=env,
    )


class IgnoreRulesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        # A child folder, so the temp folder's own name cannot affect a rule.
        self.base = Path(self._tmp.name).resolve() / "project"
        self.base.mkdir()

    def collected(self, gitignore="", hidden=False):
        write(self.base, ".gitignore", gitignore)
        patterns = set(DEFAULT_IGNORE_PATTERNS)
        if not hidden:
            patterns.add(".*")
        files = collect_files(
            self.base, patterns, parse_gitignore(self.base / ".gitignore"), self.base
        )
        return {f["rel_path"].as_posix() for f in files}

    def test_names_that_only_contain_a_default_pattern_are_kept(self):
        for name in ("distance.py", "environment.py", "builder.py"):
            write(self.base, name)
        self.assertEqual(
            self.collected(), {"distance.py", "environment.py", "builder.py"}
        )

    def test_default_folders_and_globs_are_skipped(self):
        for name in ("build/a.py", "node_modules/b.js", "app.log", "main.py"):
            write(self.base, name)
        self.assertEqual(self.collected(), {"main.py"})

    def test_hidden_files_are_skipped(self):
        write(self.base, ".npmrc", "token=fake\n")
        write(self.base, "main.py")
        self.assertEqual(self.collected(), {"main.py"})

    def test_env_files_stay_out_even_when_hidden_files_are_included(self):
        for name in (".env", ".env.production", ".editorconfig"):
            write(self.base, name)
        self.assertEqual(self.collected(hidden=True), {".editorconfig", ".gitignore"})

    def test_gitignore_anchored_and_nested_paths(self):
        for name in ("generated/a.txt", "src/generated/b.txt", "docs/private/c.md",
                     "docs/d.md"):
            write(self.base, name)
        self.assertEqual(
            self.collected("/generated\ndocs/private/\n"),
            {"src/generated/b.txt", "docs/d.md"},
        )

    def test_gitignore_star_stops_at_a_slash_and_double_star_does_not(self):
        for name in ("docs/a.md", "docs/deep/b.md", "logs/x/y.txt"):
            write(self.base, name)
        self.assertEqual(
            self.collected("docs/*.md\nlogs/**\n"), {"docs/deep/b.md"}
        )

    def test_gitignore_negation(self):
        write(self.base, "a.txt")
        write(self.base, "keep.txt")
        self.assertEqual(self.collected("*.txt\n!keep.txt\n"), {"keep.txt"})

    def test_export_does_not_include_its_own_earlier_output(self):
        write(self.base, "main.py")
        out = self.base / "ai_context.txt"
        for _ in range(2):
            result = run("ai_context_generator.py", self.base, "-o", out)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("FILE: ai_context.txt", out.read_text(encoding="utf-8"))

    def test_tree_prints_when_output_is_not_utf8(self):
        write(self.base, "src/environment.py")
        write(self.base, ".secret")
        result = run("project_tree_generator.py", self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = result.stdout.decode("utf-8")
        self.assertIn("environment.py", text)
        self.assertNotIn(".secret", text)


if __name__ == "__main__":
    unittest.main()
