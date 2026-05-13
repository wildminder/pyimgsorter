"""Video metadata reader for PyImgSorter.

Reads the 'Encoded date' from video containers (MP4, MOV, etc.)
using pymediainfo. Falls back to the file's modification timestamp
if no metadata date is found.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("pyimgsorter")

# Pattern for MediaInfo encoded_date: "UTC 2024-03-15 14:30:00"
_ENCODED_DATE_PATTERN = re.compile(
    r"UTC\s+(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})"
)

# Video file extensions (lowercase, with dot)
VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".avi", ".mkv", ".3gp"})


def is_video_file(filepath: Path) -> bool:
    """Check if a file is a video based on its extension.

    Args:
        filepath: Path to the file.

    Returns:
        True if the file extension matches a known video format.
    """
    return filepath.suffix.lower() in VIDEO_EXTENSIONS


def parse_encoded_date(date_string: str) -> datetime | None:
    """Parse a MediaInfo encoded_date string.

    MediaInfo encoded_date format: ``UTC 2024-03-15 14:30:00``
    The ``UTC`` prefix and timezone info are stripped.

    Args:
        date_string: The encoded_date string from MediaInfo.

    Returns:
        A datetime object if parsing succeeds, None otherwise.
    """
    if not date_string or not date_string.strip():
        return None

    match = _ENCODED_DATE_PATTERN.search(date_string)
    if match:
        date_part = match.group(1)
        try:
            return datetime.strptime(date_part, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            logger.debug("Failed to parse encoded date: %r", date_part)
            return None

    # Try without UTC prefix (some formats omit it)
    date_string = date_string.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue

    logger.debug("Could not parse encoded date string: %r", date_string)
    return None


def read_video_date(filepath: Path) -> datetime | None:
    """Read the encoded date from a video file's metadata.

    Uses pymediainfo to extract the ``encoded_date`` field from the
    General track. If no encoded date is found, falls back to the
    file's modification timestamp.

    Args:
        filepath: Path to the video file.

    Returns:
        A datetime object if a date is found, None otherwise.
    """
    try:
        from pymediainfo import MediaInfo

        media_info = MediaInfo.parse(str(filepath))
    except ImportError:
        logger.warning("pymediainfo not installed — falling back to file mtime for %s", filepath.name)
        return _get_file_modified_date(filepath)
    except (OSError, ValueError, RuntimeError) as exc:
        logger.debug("Cannot parse video metadata for %s: %s", filepath.name, exc)
        return _get_file_modified_date(filepath)

    # Search for encoded_date in General track(s)
    for track in media_info.tracks:
        if track.track_type == "General":
            encoded_date = getattr(track, "encoded_date", None)
            if encoded_date:
                parsed = parse_encoded_date(str(encoded_date))
                if parsed is not None:
                    logger.debug(
                        "Found encoded_date in %s: %s", filepath.name, encoded_date
                    )
                    return parsed

    logger.debug("No encoded_date in video metadata for %s", filepath.name)
    return _get_file_modified_date(filepath)


def _get_file_modified_date(filepath: Path) -> datetime | None:
    """Get the file's modification timestamp as a fallback date.

    Args:
        filepath: Path to the file.

    Returns:
        A datetime object from the file's mtime, or None on error.
    """
    try:
        mtime = filepath.stat().st_mtime
        return datetime.fromtimestamp(mtime)
    except OSError as exc:
        logger.warning("Cannot stat file %s: %s", filepath, exc)
        return None
