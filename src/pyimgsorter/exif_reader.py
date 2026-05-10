"""EXIF metadata reader for PyImgSorter."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import exifread

from pyimgsorter.progress import set_current_file

logger = logging.getLogger("pyimgsorter")

EXIF_DATE_FORMAT = "%Y:%m:%d %H:%M:%S"


def parse_exif_date_string(date_string: str) -> datetime | None:
    """Parse an EXIF date string into a datetime object.

    EXIF dates are typically in the format ``YYYY:MM:DD HH:MM:SS``.

    Args:
        date_string: The EXIF date string to parse.

    Returns:
        A datetime object if parsing succeeds, None otherwise.
    """
    if not date_string or not date_string.strip():
        return None
    try:
        return datetime.strptime(date_string.strip(), EXIF_DATE_FORMAT)
    except (ValueError, TypeError):
        logger.debug("Failed to parse EXIF date string: %r", date_string)
        return None


def read_exif_date(filepath: Path) -> datetime | None:
    """Read the original date from EXIF metadata of an image file.

    Tries ``EXIF DateTimeOriginal`` first, then falls back to ``EXIF DateTime``.

    Args:
        filepath: Path to the image file.

    Returns:
        A datetime object if an EXIF date is found, None otherwise.
    """
    try:
        set_current_file(filepath.name)
        with open(filepath, "rb") as f:
            tags = exifread.process_file(f, details=False, stop_tag="DateTimeOriginal")
    except (OSError, IOError) as exc:
        logger.warning("Cannot open file for EXIF reading: %s — %s", filepath, exc)
        return None
    finally:
        set_current_file("")

    # Try DateTimeOriginal first (most accurate — capture date)
    # Then EXIF DateTime, then Image DateTime (0th IFD)
    for tag_name in ("EXIF DateTimeOriginal", "EXIF DateTime", "Image DateTime"):
        if tag_name in tags:
            date_str = str(tags[tag_name])
            parsed = parse_exif_date_string(date_str)
            if parsed is not None:
                logger.debug("Found %s in %s: %s", tag_name, filepath.name, date_str)
                return parsed
            logger.warning(
                "Found %s in %s but failed to parse value: %s",
                tag_name,
                filepath.name,
                date_str,
            )

    logger.debug("No EXIF date found in %s", filepath.name)
    return None
