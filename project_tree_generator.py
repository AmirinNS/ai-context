#!/usr/bin/env python3
"""
Project Tree Generator
Scans a project folder and outputs the directory structure in markdown format.
"""

import os
import argparse
import fnmatch
from pathlib import Path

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
    
    # Check hardcoded patterns
    if any(pattern in name or name.startswith(pattern) for pattern in ignore_patterns):
        return True
    
    # Check gitignore patterns
    for pattern in gitignore_patterns:
        # Get relative path from project root
        try:
            rel_path = item_path.relative_to(base_path)
            rel_path_str = str(rel_path)
            
            # Handle different gitignore pattern types
            if pattern.endswith('/'):
                # Directory pattern
                if item_path.is_dir() and (fnmatch.fnmatch(name, pattern[:-1]) or 
                                         fnmatch.fnmatch(rel_path_str, pattern[:-1])):
                    return True
            else:
                # File or directory pattern
                if (fnmatch.fnmatch(name, pattern) or 
                    fnmatch.fnmatch(rel_path_str, pattern) or
                    fnmatch.fnmatch(rel_path_str, f"*/{pattern}")):
                    return True
        except ValueError:
            # item_path is not relative to base_path
            continue
    
    return False

def is_folder_only(item_path, base_path, folder_only_patterns):
    """Check if a folder should show only its name, not contents."""
    if not item_path.is_dir():
        return False
    
    name = item_path.name
    try:
        rel_path = item_path.relative_to(base_path)
        rel_path_str = str(rel_path)
        
        for pattern in folder_only_patterns:
            if (fnmatch.fnmatch(name, pattern) or 
                fnmatch.fnmatch(rel_path_str, pattern)):
                return True
    except ValueError:
        pass
    
    return False

def get_file_size(file_path):
    """Get human readable file size."""
    try:
        size = os.path.getsize(file_path)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f}{unit}"
            size /= 1024.0
        return f"{size:.1f}TB"
    except:
        return ""

def generate_tree(directory, prefix="", ignore_patterns=None, gitignore_patterns=None, 
                 base_path=None, show_size=False, max_depth=None, current_depth=0, folder_only_patterns=None):
    """Generate tree structure recursively."""
    if ignore_patterns is None:
        ignore_patterns = {
            '__pycache__', '.vscode', '.idea', 
            '.env', '.DS_Store', 'venv', 'env', '.venv', 'dist', 'build',
            '.pytest_cache', '.coverage', '*.pyc', '*.pyo', '*.pyd',
            'Thumbs.db'
        }
    
    if gitignore_patterns is None:
        gitignore_patterns = []
    
    if base_path is None:
        base_path = directory
    
    if folder_only_patterns is None:
        folder_only_patterns = []
    
    if max_depth is not None and current_depth >= max_depth:
        return []
    
    lines = []
    path = Path(directory)
    
    try:
        # Get all items and sort them (directories first, then files)
        items = list(path.iterdir())
        dirs = [item for item in items if item.is_dir() and not should_ignore(item, base_path, ignore_patterns, gitignore_patterns)]
        files = [item for item in items if item.is_file() and not should_ignore(item, base_path, ignore_patterns, gitignore_patterns)]
        
        # Sort alphabetically
        dirs.sort(key=lambda x: x.name.lower())
        files.sort(key=lambda x: x.name.lower())
        
        all_items = dirs + files
        
        for i, item in enumerate(all_items):
            is_last = i == len(all_items) - 1
            
            # Choose the appropriate prefix symbols
            current_prefix = "└── " if is_last else "├── "
            next_prefix = prefix + ("    " if is_last else "│   ")
            
            # Add file size if requested
            size_info = ""
            if show_size and item.is_file():
                size = get_file_size(item)
                size_info = f" ({size})" if size else ""
            
            # Add the current item
            lines.append(f"{prefix}{current_prefix}{item.name}{size_info}")
            
            # Recursively add subdirectories
            if item.is_dir():
                # Check if this folder should only show its name
                if is_folder_only(item, base_path, folder_only_patterns):
                    # Count items in the folder
                    try:
                        item_count = len([f for f in item.iterdir() if not should_ignore(f, base_path, ignore_patterns, gitignore_patterns)])
                        if item_count > 0:
                            lines.append(f"{next_prefix}└── ... ({item_count} items)")
                    except PermissionError:
                        lines.append(f"{next_prefix}└── [Permission Denied]")
                else:
                    lines.extend(generate_tree(
                        item, 
                        next_prefix, 
                        ignore_patterns,
                        gitignore_patterns,
                        base_path,
                        show_size, 
                        max_depth, 
                        current_depth + 1,
                        folder_only_patterns
                    ))
                
    except PermissionError:
        lines.append(f"{prefix}└── [Permission Denied]")
    
    return lines

def main():
    parser = argparse.ArgumentParser(description="Generate project tree in markdown format")
    parser.add_argument("path", nargs="?", default=".", help="Path to project directory (default: current directory)")
    parser.add_argument("-o", "--output", help="Output file (default: print to console)")
    parser.add_argument("-s", "--size", action="store_true", help="Show file sizes")
    parser.add_argument("-d", "--depth", type=int, help="Maximum depth to traverse")
    parser.add_argument("--ignore", help="Additional patterns to ignore (comma-separated)")
    parser.add_argument("--include-hidden", action="store_true", help="Include hidden files/folders")
    parser.add_argument("--no-gitignore", action="store_true", help="Don't read .gitignore files")
    parser.add_argument("--folder-only", help="Folders to show but not their contents (comma-separated)")
    
    args = parser.parse_args()
    
    # Validate path
    project_path = Path(args.path).resolve()
    if not project_path.exists():
        print(f"Error: Path '{args.path}' does not exist")
        return 1
    
    if not project_path.is_dir():
        print(f"Error: Path '{args.path}' is not a directory")
        return 1
    
    # Setup ignore patterns
    ignore_patterns = {
        '__pycache__', '.vscode', '.idea', 
        '.env', '.DS_Store', 'venv', 'env', '.venv', 'dist', 'build',
        '.pytest_cache', '.coverage', '*.pyc', '*.pyo', '*.pyd',
        'Thumbs.db'
    }
    
    # Always ignore .git directory
    ignore_patterns.add('.git')
    
    if not args.include_hidden:
        # Add pattern to ignore hidden files/folders
        ignore_patterns.add('.*')
    
    if args.ignore:
        ignore_patterns.update(pattern.strip() for pattern in args.ignore.split(','))
    
    # Parse folder-only patterns
    folder_only_patterns = []
    if args.folder_only:
        folder_only_patterns = [pattern.strip() for pattern in args.folder_only.split(',')]
    
    # Parse .gitignore files
    gitignore_patterns = []
    if not args.no_gitignore:
        # Look for .gitignore in project root
        gitignore_path = project_path / '.gitignore'
        gitignore_patterns = parse_gitignore(gitignore_path)
        
        # Also check for global .gitignore
        global_gitignore = Path.home() / '.gitignore_global'
        if global_gitignore.exists():
            gitignore_patterns.extend(parse_gitignore(global_gitignore))
    
    # Generate tree
    print(f"Scanning: {project_path}")
    if gitignore_patterns and not args.no_gitignore:
        print(f"Found .gitignore with {len(gitignore_patterns)} patterns")
    
    tree_lines = [f"# {project_path.name}/", ""]
    tree_lines.extend(generate_tree(
        project_path, 
        ignore_patterns=ignore_patterns,
        gitignore_patterns=gitignore_patterns,
        base_path=project_path,
        show_size=args.size,
        max_depth=args.depth,
        folder_only_patterns=folder_only_patterns
    ))
    
    # Output result
    output_content = "\n".join(tree_lines)
    
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(output_content)
            print(f"Tree saved to: {args.output}")
        except Exception as e:
            print(f"Error writing to file: {e}")
            return 1
    else:
        print("\n" + output_content)
    
    return 0

if __name__ == "__main__":
    exit(main())