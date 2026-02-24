"""File operation tools for code analysis."""

import os
from pathlib import Path
from typing import Optional
from agents import function_tool


def _build_tree_impl(directory: str, max_depth: int = 5, show_hidden: bool = False) -> str:
    """Build a tree representation of the directory structure."""
    directory = Path(directory)
    if not directory.exists():
        return f"Error: Directory '{directory}' does not exist"
    if not directory.is_dir():
        return f"Error: '{directory}' is not a directory"

    lines = []

    def _walk(path: Path, prefix: str = "", depth: int = 0):
        if depth > max_depth:
            return

        try:
            entries = sorted(path.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
        except PermissionError:
            lines.append(f"{prefix}[Permission Denied]")
            return

        # Filter hidden files if needed
        if not show_hidden:
            entries = [e for e in entries if not e.name.startswith('.')]

        # Filter common non-essential directories
        skip_dirs = {'node_modules', '__pycache__', '.git', 'venv', '.venv', 'dist', 'build', '.idea', '.vscode'}
        entries = [e for e in entries if not (e.is_dir() and e.name in skip_dirs)]

        for i, entry in enumerate(entries):
            is_last = i == len(entries) - 1
            connector = "└── " if is_last else "├── "

            if entry.is_dir():
                lines.append(f"{prefix}{connector}{entry.name}/")
                extension = "    " if is_last else "│   "
                _walk(entry, prefix + extension, depth + 1)
            else:
                lines.append(f"{prefix}{connector}{entry.name}")

    lines.append(f"{directory.name}/")
    _walk(directory)

    return "\n".join(lines)


def _read_file_impl(file_path: str, start_line: Optional[int] = None, end_line: Optional[int] = None) -> str:
    """Read the contents of a file, optionally with line numbers."""
    path = Path(file_path)
    if not path.exists():
        return f"Error: File '{file_path}' does not exist"
    if not path.is_file():
        return f"Error: '{file_path}' is not a file"

    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
    except Exception as e:
        return f"Error reading file: {str(e)}"

    # Apply line range if specified
    total_lines = len(lines)
    start_idx = (start_line - 1) if start_line and start_line > 0 else 0
    end_idx = end_line if end_line and end_line <= total_lines else total_lines

    # Format output with line numbers
    output_lines = []
    for i, line in enumerate(lines[start_idx:end_idx], start=start_idx + 1):
        # Remove trailing newline for cleaner output
        line = line.rstrip('\n\r')
        output_lines.append(f"{i:4d} | {line}")

    header = f"File: {file_path} (lines {start_idx + 1}-{end_idx} of {total_lines})\n"
    header += "-" * 60 + "\n"

    return header + "\n".join(output_lines)


# Wrap as agent tools
@function_tool
def build_tree(directory: str, max_depth: int = 5, show_hidden: bool = False) -> str:
    """
    Build a tree representation of the directory structure.

    Args:
        directory: Path to the directory to analyze
        max_depth: Maximum depth to traverse (default: 5)
        show_hidden: Whether to show hidden files/folders (default: False)

    Returns:
        A string representation of the directory tree
    """
    return _build_tree_impl(directory, max_depth, show_hidden)


@function_tool
def read_file(
    file_path: str,
    start_line: Optional[int] = None,
    end_line: Optional[int] = None
) -> str:
    """
    Read the contents of a file, optionally with line numbers.

    Args:
        file_path: Path to the file to read
        start_line: Starting line number (1-based, optional)
        end_line: Ending line number (1-based, optional)

    Returns:
        File contents with line numbers
    """
    return _read_file_impl(file_path, start_line, end_line)


if __name__ == "__main__":
    print("=" * 60)
    print("测试 build_tree（当前项目目录）")
    print("=" * 60)
    project_dir = str(Path(__file__).resolve().parent.parent.parent)
    print(_build_tree_impl(project_dir, max_depth=3))

    print()

    print("=" * 60)
    print("测试 read_file（读取本文件前 20 行）")
    print("=" * 60)
    this_file = str(Path(__file__).resolve())
    print(_read_file_impl(this_file, start_line=1, end_line=20))
