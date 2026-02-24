"""Safe ZIP file extraction utilities."""

import os
import zipfile
from pathlib import Path
from typing import Union


class ZipExtractionError(Exception):
    """Exception raised for ZIP extraction errors."""
    pass


def extract_zip_safely(
    zip_path: Union[str, Path],
    extract_to: Union[str, Path],
    max_size_mb: int = 100,
    max_files: int = 1000
) -> Path:
    """
    Safely extract a ZIP file with security checks.

    Args:
        zip_path: Path to the ZIP file
        extract_to: Directory to extract files to
        max_size_mb: Maximum total size in MB (default: 100)
        max_files: Maximum number of files to extract (default: 1000)

    Returns:
        Path to the extraction directory

    Raises:
        ZipExtractionError: If extraction fails or security check fails
    """
    zip_path = Path(zip_path)
    extract_to = Path(extract_to)

    if not zip_path.exists():
        raise ZipExtractionError(f"ZIP file not found: {zip_path}")

    # Create extraction directory
    extract_to.mkdir(parents=True, exist_ok=True)

    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            # Check number of files
            file_list = zf.namelist()
            if len(file_list) > max_files:
                raise ZipExtractionError(
                    f"ZIP contains too many files: {len(file_list)} > {max_files}"
                )

            # Check total uncompressed size
            total_size = sum(info.file_size for info in zf.infolist())
            max_size_bytes = max_size_mb * 1024 * 1024
            if total_size > max_size_bytes:
                raise ZipExtractionError(
                    f"ZIP uncompressed size too large: {total_size / 1024 / 1024:.1f}MB > {max_size_mb}MB"
                )

            # Check for path traversal attacks
            for member in zf.namelist():
                member_path = extract_to / member

                # Resolve the path and check it's within extract_to
                try:
                    resolved = member_path.resolve()
                    extract_resolved = extract_to.resolve()

                    # Check that the resolved path is within the extraction directory
                    if not str(resolved).startswith(str(extract_resolved)):
                        raise ZipExtractionError(
                            f"Path traversal detected in ZIP member: {member}"
                        )
                except Exception as e:
                    raise ZipExtractionError(f"Invalid path in ZIP: {member} - {e}")

            # Extract all files
            zf.extractall(extract_to)

    except zipfile.BadZipFile:
        raise ZipExtractionError("Invalid or corrupted ZIP file")
    except Exception as e:
        if isinstance(e, ZipExtractionError):
            raise
        raise ZipExtractionError(f"Failed to extract ZIP: {str(e)}")

    return extract_to


def get_zip_info(zip_path: Union[str, Path]) -> dict:
    """
    Get information about a ZIP file without extracting.

    Args:
        zip_path: Path to the ZIP file

    Returns:
        Dictionary with file count, total size, and file list
    """
    zip_path = Path(zip_path)

    with zipfile.ZipFile(zip_path, 'r') as zf:
        info_list = zf.infolist()
        return {
            "file_count": len(info_list),
            "total_size_bytes": sum(i.file_size for i in info_list),
            "compressed_size_bytes": sum(i.compress_size for i in info_list),
            "files": [i.filename for i in info_list[:100]],  # First 100 files
        }
