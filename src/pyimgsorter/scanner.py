"""Image file scanner for PyImgSorter."""

from __future__ import annotations

import logging
from pathlib import Path

from pyimgsorter.config import DEFAULT_EXTENSIONS

logger = logging.getLogger("pyimgsorter")


def is_image_file(filepath: Path, extensions: tuple[str, ...]) -> bool:
    """Check if a file has a matching image extension.

    Extension matching is case-insensitive.

    Args:
        filepath: Path to the file.
        extensions: Tuple of lowercase extensions with leading dots.

    Returns:
        True if the file extension matches one of the allowed extensions.
    """
    return filepath.suffix.lower() in extensions


def scan_images(
    directory: Path,
    extensions: tuple[str, ...] = DEFAULT_EXTENSIONS,
    recursive: bool = True,
) -> list[Path]:
    """Scan a directory for image files.

    Args:
        directory: Directory to scan.
        extensions: Tuple of allowed file extensions (lowercase, with dot).
        recursive: If True, scan subdirectories recursively.

    Returns:
        Sorted list of image file paths.
    """
    if not directory.is_dir():
        logger.warning("Scan directory does not exist or is not a directory: %s", directory)
        return []

    image_files: list[Path] = []

    if recursive:
        for dirpath, _dirnames, filenames in directory.walk():
            for filename in filenames:
                filepath = dirpath / filename
                if is_image_file(filepath, extensions):
                    image_files.append(filepath)
    else:
        for filepath in directory.iterdir():
            if filepath.is_file() and is_image_file(filepath, extensions):
                image_files.append(filepath)

    image_files.sort()
    logger.debug("Found %d image files in %s", len(image_files), directory)
    return image_files
