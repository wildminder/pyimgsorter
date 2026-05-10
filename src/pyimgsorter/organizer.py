"""File organizer for PyImgSorter — moves images into date-based directories."""

from __future__ import annotations

import logging
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from pyimgsorter.config import SorterConfig
from pyimgsorter.exif_reader import read_exif_date
from pyimgsorter.video_reader import is_video_file, read_video_date

if TYPE_CHECKING:
    from pyimgsorter.progress import ProgressBar

logger = logging.getLogger("pyimgsorter")

# Common filename date patterns
_FILENAME_DATE_PATTERNS = [
    re.compile(r"(\d{4})[._-](\d{2})[._-](\d{2})"),  # 2024-03-15, 2024.03.15, 2024_03_15
    re.compile(r"(\d{4})(\d{2})(\d{2})[_\s]"),  # 20240315_, 20240315
    re.compile(r"(\d{4})(\d{2})(\d{2})\."),  # 20240315.jpg
]


@dataclass
class OrganizeResult:
    """Result of an organize operation.

    Attributes:
        moved: List of (source, destination) pairs for successfully moved files.
        skipped: List of (filepath, reason) pairs for skipped files.
        errors: List of (filepath, error_message) pairs for files that caused errors.
    """

    moved: list[tuple[Path, Path]] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)
    errors: list[tuple[Path, str]] = field(default_factory=list)


def parse_date_from_filename(filename: str) -> datetime | None:
    """Attempt to extract a date from a filename.

    Supported patterns:
    - ``YYYYMMDD_HHMMSS`` (e.g. ``20240315_143000``)
    - ``YYYY-MM-DD``, ``YYYY.MM.DD``, ``YYYY_MM_DD``
    - ``YYYYMMDD.`` (e.g. ``20240315.jpg``)

    Args:
        filename: The filename (with or without extension) to parse.

    Returns:
        A datetime object if a date pattern is found, None otherwise.
    """
    for pattern in _FILENAME_DATE_PATTERNS:
        match = pattern.search(filename)
        if match:
            year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
            try:
                return datetime(year, month, day)
            except ValueError:
                logger.debug("Invalid date extracted from filename %s: %s-%s-%s", filename, year, month, day)
                continue
    return None


def resolve_date(filepath: Path, no_exif_strategy: str, date_format: str) -> str | None:
    """Resolve the date string for a file based on metadata or fallback strategy.

    For image files: tries EXIF data first, then applies no_exif_strategy.
    For video files: tries encoded_date from container, then falls back to
    file modification date. The no_exif_strategy is not applied to videos
    since they always have a fallback (file mtime).

    Args:
        filepath: Path to the media file.
        no_exif_strategy: Strategy when no EXIF date is found: ``skip``, ``filename``, or ``now``.
        date_format: strftime format for the output date string.

    Returns:
        Formatted date string, or None if the file should be skipped.
    """
    # Video files: use video reader (encoded_date → file mtime)
    if is_video_file(filepath):
        video_date = read_video_date(filepath)
        if video_date is not None:
            return video_date.strftime(date_format)
        logger.debug("Skipping %s — no video date and no file mtime", filepath.name)
        return None

    # Image files: use EXIF reader
    exif_date = read_exif_date(filepath)
    if exif_date is not None:
        return exif_date.strftime(date_format)

    # No EXIF date — apply fallback strategy
    if no_exif_strategy == "skip":
        logger.debug("Skipping %s — no EXIF date and strategy is 'skip'", filepath.name)
        return None
    elif no_exif_strategy == "filename":
        filename_date = parse_date_from_filename(filepath.name)
        if filename_date is not None:
            return filename_date.strftime(date_format)
        logger.debug("Skipping %s — no EXIF date and no date in filename", filepath.name)
        return None
    elif no_exif_strategy == "now":
        return datetime.now().strftime(date_format)

    return None


def resolve_collision(dest_path: Path) -> Path:
    """Resolve a filename collision by appending an incrementing suffix.

    If ``photo.jpg`` already exists, returns ``photo_1.jpg``.
    If ``photo_1.jpg`` also exists, returns ``photo_2.jpg``, and so on.

    Args:
        dest_path: The intended destination path.

    Returns:
        A path that does not collide with existing files.
    """
    if not dest_path.exists():
        return dest_path

    stem = dest_path.stem
    suffix = dest_path.suffix
    parent = dest_path.parent
    counter = 1

    while True:
        new_path = parent / f"{stem}_{counter}{suffix}"
        if not new_path.exists():
            return new_path
        counter += 1


def organize_files(
    files: list[Path],
    config: SorterConfig,
    progress: ProgressBar | None = None,
) -> OrganizeResult:
    """Organize image files into date-based directories.

    For each file:
    1. Resolve its date using EXIF or the configured fallback strategy.
    2. Compute the destination path under the output directory.
    3. Handle filename collisions.
    4. Move the file (or log the action if dry-run).

    Args:
        files: List of image file paths to organize.
        config: Sorter configuration.
        progress: Optional progress bar to update during processing.

    Returns:
        An OrganizeResult summarizing moved, skipped, and errored files.
    """
    result = OrganizeResult()
    output_path = config.effective_output_path

    for filepath in files:
        try:
            date_str = resolve_date(filepath, config.no_exif_strategy, config.date_format)

            if date_str is None:
                result.skipped.append((filepath, "No date found"))
                if progress:
                    progress.update("skipped", filepath.name)
                continue

            dest_dir = output_path / date_str
            dest_path = dest_dir / filepath.name

            # Skip files already in the correct date directory
            if filepath.resolve().parent == dest_dir.resolve() and filepath.name == dest_path.name:
                logger.debug("Skipping %s — already in correct directory", filepath.name)
                result.skipped.append((filepath, "Already in correct directory"))
                if progress:
                    progress.update("skipped", filepath.name)
                continue

            # Handle collisions
            dest_path = resolve_collision(dest_path)

            if config.dry_run:
                logger.info("[DRY RUN] Would move %s -> %s", filepath, dest_path)
                result.moved.append((filepath, dest_path))
                if progress:
                    progress.update("dry_run", filepath.name)
            else:
                dest_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(filepath), str(dest_path))
                logger.info("Moved %s -> %s", filepath, dest_path)
                result.moved.append((filepath, dest_path))
                if progress:
                    progress.update("moved", filepath.name)

        except Exception as exc:
            logger.error("Error processing %s: %s", filepath, exc)
            result.errors.append((filepath, str(exc)))
            if progress:
                progress.update("error", filepath.name)

    if progress:
        progress.finish()

    return result
