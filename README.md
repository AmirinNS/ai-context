# ai-context

Pack a whole project into one text file you can paste into an LLM chat. It respects `.gitignore`, skips build output and binaries, and puts a project tree at the top so the model sees the structure before the code.

Standard library only. Python 3.8+. No install step.

## Tools

| Script | What it does |
| --- | --- |
| `ai_context_generator.py` | Writes every text file in a project to one file, with a tree and a `FILE:` header per file |
| `project_tree_generator.py` | Prints a Markdown project tree, optionally with sizes and a depth limit |
| `python_gui_app.py` | Tkinter GUI over both tools |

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
- `node_modules`, virtualenvs, `__pycache__`, `dist`, `build`, logs, caches
- Files over 1 MB (change with `--max-size`)

## License

MIT
