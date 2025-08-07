#!/usr/bin/env python3
"""
AI Context Generator
Exports all project files for AI context while respecting .gitignore patterns.
"""

import os
import argparse
import fnmatch
from pathlib import Path
from datetime import datetime

def parse_gitignore(gitignore_path):
    """Parse .gitignore file and return list of patterns."""
    patterns = []
    try:
        with open(gitignore_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Skip empty lines and comments
                if line and not line.startswith('#'):
                    patterns.append(line)
    except (FileNotFoundError, PermissionError):
        pass
    return patterns

def should_ignore(item_path, base_path, ignore_patterns, gitignore_patterns):
    """Check if a file/folder should be ignored based on patterns."""
    name = item_path.name
    
    # Always ignore .git directory
    if name == '.git':
        return True
    
    # Check hardcoded patterns
    if any(pattern in name or name.startswith(pattern) for pattern in ignore_patterns):
        return True
    
    # Check gitignore patterns - this is crucial for node_modules etc.
    for pattern in gitignore_patterns:
        try:
            rel_path = item_path.relative_to(base_path)
            rel_path_str = str(rel_path)
            
            # Handle different gitignore pattern types
            if pattern.endswith('/'):
                # Directory pattern like "node_modules/"
                pattern_name = pattern[:-1]
                if item_path.is_dir() and (fnmatch.fnmatch(name, pattern_name) or 
                                         fnmatch.fnmatch(rel_path_str, pattern_name)):
                    return True
                # Also check if any parent directory matches
                for parent in item_path.parents:
                    try:
                        parent_rel = parent.relative_to(base_path)
                        if fnmatch.fnmatch(parent.name, pattern_name) or fnmatch.fnmatch(str(parent_rel), pattern_name):
                            return True
                    except ValueError:
                        continue
            else:
                # File or directory pattern
                if (fnmatch.fnmatch(name, pattern) or 
                    fnmatch.fnmatch(rel_path_str, pattern) or
                    fnmatch.fnmatch(rel_path_str, f"*/{pattern}") or
                    any(fnmatch.fnmatch(str(parent.relative_to(base_path)), pattern) 
                        for parent in item_path.parents 
                        if parent != base_path)):
                    return True
        except ValueError:
            continue
    
    return False

def is_text_file(file_path):
    """Check if a file is likely to be a text file suitable for AI context."""
    # Common text file extensions for code and documentation
    text_extensions = {
        '.txt', '.md', '.py', '.js', '.ts', '.jsx', '.tsx', '.html', '.htm', 
        '.css', '.scss', '.sass', '.json', '.xml', '.yaml', '.yml', '.toml', 
        '.ini', '.cfg', '.conf', '.sh', '.bat', '.ps1', '.sql', '.r', '.rb', 
        '.php', '.java', '.c', '.cpp', '.h', '.hpp', '.cs', '.go', '.rs', 
        '.kt', '.swift', '.scala', '.clj', '.elm', '.hs', '.ml', '.fs', '.pl', 
        '.pm', '.tcl', '.lua', '.vim', '.dockerfile', '.gitignore', 
        '.gitattributes', '.editorconfig', '.env', '.env.example', '.flaskenv'
    }
    
    # Check extension
    if file_path.suffix.lower() in text_extensions:
        return True
    
    # Check if it's a known text file without extension
    if file_path.name.lower() in {'readme', 'license', 'changelog', 'makefile', 'dockerfile', 'requirements'}:
        return True
    
    # Try to read first few bytes to check if it's text
    try:
        with open(file_path, 'rb') as f:
            sample = f.read(512)
            # Check if it's mostly printable ASCII/UTF-8
            try:
                sample.decode('utf-8')
                # Check for null bytes (common in binary files)
                if b'\x00' not in sample:
                    return True
            except UnicodeDecodeError:
                pass
    except (PermissionError, OSError):
        pass
    
    return False

def collect_files(directory, ignore_patterns, gitignore_patterns, base_path, max_file_size=None, skip_folders=None):
    """Collect all text files from directory recursively."""
    files = []
    
    if skip_folders is None:
        skip_folders = []
    
    def should_skip_directory(dir_path):
        """Check if a directory should be completely skipped."""
        # Check if directory itself should be ignored
        if should_ignore(dir_path, base_path, ignore_patterns, gitignore_patterns):
            return True
        
        # Check skip folders patterns
        dir_name = dir_path.name
        try:
            rel_path = dir_path.relative_to(base_path)
            rel_path_str = str(rel_path)
            
            for pattern in skip_folders:
                if (fnmatch.fnmatch(dir_name, pattern) or 
                    fnmatch.fnmatch(rel_path_str, pattern)):
                    return True
        except ValueError:
            pass
        
        return False
    
    def walk_directory(current_dir):
        """Recursively walk directory, respecting ignore rules."""
        try:
            for item in current_dir.iterdir():
                if item.is_dir():
                    # Skip directories that should be ignored
                    if should_skip_directory(item):
                        continue
                    # Recursively walk subdirectories
                    walk_directory(item)
                elif item.is_file():
                    # Check if file should be ignored
                    if should_ignore(item, base_path, ignore_patterns, gitignore_patterns):
                        continue
                    
                    # Check file size limit
                    if max_file_size:
                        try:
                            if item.stat().st_size > max_file_size:
                                continue
                        except (PermissionError, OSError):
                            continue
                    
                    # Only include text files for AI context
                    if not is_text_file(item):
                        continue
                    
                    # Get relative path
                    try:
                        rel_path = item.relative_to(base_path)
                        files.append({
                            'path': item,
                            'rel_path': rel_path
                        })
                    except ValueError:
                        continue
                        
        except (PermissionError, OSError) as e:
            print(f"Warning: Could not access {current_dir}: {e}")
    
    # Start walking from the base directory
    walk_directory(Path(directory))
    return files

def export_for_ai(files, output_file, include_tree=True):
    """Export files in a format optimized for AI context."""
    with open(output_file, 'w', encoding='utf-8') as f:
        # Header
        f.write("# AI Context - Project Files\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total files: {len(files)}\n\n")
        
        # File tree if requested
        if include_tree:
            f.write("## Project Structure\n\n")
            f.write("```\n")
            
            # Build directory tree
            sorted_files = sorted(files, key=lambda x: str(x['rel_path']))
            current_dirs = set()
            
            for file_info in sorted_files:
                rel_path = file_info['rel_path']
                parts = rel_path.parts
                
                # Show directory structure
                for i, part in enumerate(parts[:-1]):
                    dir_path = '/'.join(parts[:i+1])
                    if dir_path not in current_dirs:
                        f.write("  " * i + f"{part}/\n")
                        current_dirs.add(dir_path)
                
                # Show file
                indent = "  " * (len(parts) - 1)
                f.write(f"{indent}{parts[-1]}\n")
            
            f.write("```\n\n")
        
        # File contents
        f.write("## File Contents\n\n")
        
        for file_info in sorted(files, key=lambda x: str(x['rel_path'])):
            # Clear separator for each file
            f.write("=" * 80 + "\n")
            f.write(f"FILE: {file_info['rel_path']}\n")
            f.write("=" * 80 + "\n\n")
            
            try:
                with open(file_info['path'], 'r', encoding='utf-8', errors='replace') as content_file:
                    content = content_file.read()
                    f.write(content)
                    if not content.endswith('\n'):
                        f.write('\n')
            except (PermissionError, OSError, UnicodeDecodeError):
                f.write("*[Could not read file content]*\n")
            
            f.write("\n\n")

def main():
    parser = argparse.ArgumentParser(description="Generate AI context from project files")
    parser.add_argument("path", nargs="?", default=".", help="Path to project directory")
    parser.add_argument("-o", "--output", default="ai_context.txt", help="Output file (default: ai_context.txt)")
    parser.add_argument("--max-size", type=int, default=1024*1024, help="Maximum file size in bytes (default: 1MB)")
    parser.add_argument("--no-tree", action="store_true", help="Don't include project structure tree")
    parser.add_argument("--include-hidden", action="store_true", help="Include hidden files (not recommended)")
    parser.add_argument("--extra-ignore", help="Additional patterns to ignore (comma-separated)")
    parser.add_argument("--skip-folders", help="Folders to skip entirely (comma-separated)")
    
    args = parser.parse_args()
    
    # Validate path
    project_path = Path(args.path).resolve()
    if not project_path.exists():
        print(f"Error: Path '{args.path}' does not exist")
        return 1
    
    if not project_path.is_dir():
        print(f"Error: Path '{args.path}' is not a directory")
        return 1
    
    # Setup ignore patterns - focused on AI context needs
    ignore_patterns = {
        '__pycache__', '.vscode', '.idea', '.git',
        '.DS_Store', 'venv', 'env', '.venv', 'dist', 'build',
        '.pytest_cache', '.coverage', '*.pyc', '*.pyo', '*.pyd',
        'Thumbs.db', 'node_modules', '.next', '.nuxt',
        '*.log', '*.tmp', '*.temp', '*.cache'
    }
    
    # Hidden files are usually not needed for AI context
    if not args.include_hidden:
        ignore_patterns.add('.*')
    
    if args.extra_ignore:
        ignore_patterns.update(pattern.strip() for pattern in args.extra_ignore.split(','))
    
    # Parse skip folders
    skip_folders = []
    if args.skip_folders:
        skip_folders = [pattern.strip() for pattern in args.skip_folders.split(',')]
    
    # Parse .gitignore files - this is crucial for respecting project ignore rules
    gitignore_patterns = []
    gitignore_path = project_path / '.gitignore'
    gitignore_patterns = parse_gitignore(gitignore_path)
    
    # Also check for global .gitignore
    global_gitignore = Path.home() / '.gitignore_global'
    if global_gitignore.exists():
        gitignore_patterns.extend(parse_gitignore(global_gitignore))
    
    # Collect files
    print(f"Scanning: {project_path}")
    if gitignore_patterns:
        print(f"Found .gitignore with {len(gitignore_patterns)} patterns")
        print(f"Gitignore patterns: {gitignore_patterns[:5]}{'...' if len(gitignore_patterns) > 5 else ''}")  # Debug info
    
    files = collect_files(
        project_path,
        ignore_patterns,
        gitignore_patterns,
        project_path,
        args.max_size,
        skip_folders
    )
    
    if not files:
        print("No files found to export. Check your ignore patterns.")
        return 1
    
    print(f"Found {len(files)} text files for AI context")
    
    # Export for AI
    output_path = Path(args.output)
    
    try:
        export_for_ai(files, output_path, include_tree=not args.no_tree)
        print(f"AI context exported to: {output_path}")
        
        # Show summary
        total_size = sum(f['path'].stat().st_size for f in files if f['path'].exists())
        print(f"Total size: {total_size / (1024*1024):.1f} MB")
        
        # Show some stats about what was included
        extensions = {}
        for f in files:
            ext = f['path'].suffix.lower() or '[no extension]'
            extensions[ext] = extensions.get(ext, 0) + 1
        
        print(f"File types: {dict(sorted(extensions.items(), key=lambda x: x[1], reverse=True))}")
        
    except Exception as e:
        print(f"Error during export: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())