"""Search tools for code analysis."""

import os
import re
from pathlib import Path
from typing import List, Optional
from agents import function_tool


def _grep_search_impl(
    directory: str,
    pattern: str,
    file_pattern: Optional[str] = None,
    case_sensitive: bool = False,
    max_results: int = 50
) -> str:
    """Search for a pattern in files within a directory."""
    directory = Path(directory)
    if not directory.exists():
        return f"Error: Directory '{directory}' does not exist"
    if not directory.is_dir():
        return f"Error: '{directory}' is not a directory"

    # Compile regex
    flags = 0 if case_sensitive else re.IGNORECASE
    try:
        regex = re.compile(pattern, flags)
    except re.error as e:
        return f"Error: Invalid regex pattern: {str(e)}"

    # Directories to skip
    skip_dirs = {'node_modules', '__pycache__', '.git', 'venv', '.venv', 'dist', 'build', '.idea', '.vscode'}

    # Binary file extensions to skip
    binary_extensions = {'.pyc', '.pyo', '.exe', '.dll', '.so', '.dylib', '.bin', '.dat',
                        '.png', '.jpg', '.jpeg', '.gif', '.ico', '.pdf', '.zip', '.tar', '.gz'}

    results = []
    files_searched = 0

    def should_skip_dir(dir_path: Path) -> bool:
        return dir_path.name in skip_dirs

    def is_binary_file(file_path: Path) -> bool:
        return file_path.suffix.lower() in binary_extensions

    def matches_file_pattern(file_path: Path) -> bool:
        if not file_pattern:
            return True
        return file_path.match(file_pattern)

    for root, dirs, files in os.walk(directory):
        root_path = Path(root)

        # Filter out directories to skip
        dirs[:] = [d for d in dirs if not should_skip_dir(root_path / d)]

        for file_name in files:
            if len(results) >= max_results:
                break

            file_path = root_path / file_name

            # Skip binary files
            if is_binary_file(file_path):
                continue

            # Apply file pattern filter
            if not matches_file_pattern(file_path):
                continue

            files_searched += 1

            try:
                with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                    for line_num, line in enumerate(f, 1):
                        if regex.search(line):
                            relative_path = file_path.relative_to(directory)
                            # Truncate long lines
                            display_line = line.strip()
                            if len(display_line) > 200:
                                display_line = display_line[:200] + "..."
                            results.append(f"{relative_path}:{line_num}: {display_line}")

                            if len(results) >= max_results:
                                break
            except Exception:
                # Skip files that can't be read
                continue

        if len(results) >= max_results:
            break

    if not results:
        return f"No matches found for pattern '{pattern}' in {files_searched} files"

    header = f"Found {len(results)} matches (searched {files_searched} files)"
    if len(results) >= max_results:
        header += f" [truncated at {max_results} results]"
    header += "\n" + "-" * 60 + "\n"

    return header + "\n".join(results)


@function_tool
def grep_search(
    directory: str,
    pattern: str,
    file_pattern: Optional[str] = None,
    case_sensitive: bool = False,
    max_results: int = 50
) -> str:
    """
    Search for a pattern in files within a directory.

    Args:
        directory: Directory to search in
        pattern: Regular expression pattern to search for
        file_pattern: Optional glob pattern to filter files (e.g., "*.py", "*.js")
        case_sensitive: Whether the search should be case-sensitive (default: False)
        max_results: Maximum number of results to return (default: 50)

    Returns:
        Search results with file paths, line numbers, and matching lines
    """
    return _grep_search_impl(directory, pattern, file_pattern, case_sensitive, max_results)


if __name__ == "__main__":
    project_dir = str(Path(__file__).resolve().parent.parent.parent)

    # 测试1: 搜索所有 def 定义
    print("=" * 60)
    print("测试1: 搜索所有 py 文件中的函数定义")
    print("=" * 60)
    print(_grep_search_impl(project_dir, r"def \w+", file_pattern="*.py", max_results=20))

    print()

    # 测试2: 搜索 import 语句
    print("=" * 60)
    print("测试2: 搜索 'function_tool'")
    print("=" * 60)
    print(_grep_search_impl(project_dir, "function_tool"))

    print()

    # 测试3: 搜索不存在的内容
    print("=" * 60)
    print("测试3: 搜索不存在的模式")
    print("=" * 60)
    print(_grep_search_impl(project_dir, "this_pattern_does_not_exist_xyz"))
