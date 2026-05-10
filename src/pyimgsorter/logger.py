"""Logging configuration for PyImgSorter."""

import logging
import sys

from pyimgsorter.progress import CurrentFileFilter, ProgressAwareHandler

LOG_FORMAT = "[%(levelname)s] %(message)s"


def setup_logger(verbose: bool = False, quiet: bool = False) -> logging.Logger:
    """Configure and return the application logger.

    Uses ProgressAwareHandler so that log messages clear the progress bar
    line before writing, preventing garbled output.

    Also redirects the ``exifread`` logger through the same handler so that
    EXIF warnings (e.g. "Possibly corrupted field Tag 0x2449") appear on
    their own lines instead of overwriting the progress bar.

    Args:
        verbose: Enable DEBUG level output.
        quiet: Suppress all output except WARNING and above.

    Returns:
        Configured logger instance.
    """
    logger = logging.getLogger("pyimgsorter")

    if quiet:
        level = logging.WARNING
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    logger.setLevel(level)

    if not logger.handlers:
        handler = ProgressAwareHandler(sys.stderr)
        handler.setLevel(level)
        formatter = logging.Formatter(LOG_FORMAT)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            handler.setLevel(level)

    # Redirect exifread logger through our ProgressAwareHandler
    # so EXIF warnings clear the progress bar before printing.
    _setup_exifread_logger(level)

    return logger


def _setup_exifread_logger(level: int) -> None:
    """Configure the exifread logger to use our ProgressAwareHandler.

    Removes any existing exifread handlers (which write to stdout and
    would overlap the progress bar) and adds our handler instead.

    Args:
        level: The logging level to set.
    """
    exif_logger = logging.getLogger("exifread")
    exif_logger.setLevel(level)

    # Remove exifread's default handlers (they write to stdout)
    exif_logger.handlers.clear()

    # Add our progress-aware handler
    handler = ProgressAwareHandler(sys.stderr)
    handler.setLevel(level)
    formatter = logging.Formatter("[EXIF] %(message)s")
    handler.setFormatter(formatter)
    exif_logger.addHandler(handler)

    # Add filter that prepends the current filename to exifread warnings
    exif_logger.addFilter(CurrentFileFilter())

    # Prevent propagation to root logger (avoid duplicate output)
    exif_logger.propagate = False
