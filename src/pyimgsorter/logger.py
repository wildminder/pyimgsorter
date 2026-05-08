"""Logging configuration for PyImgSorter."""

import logging
import sys

LOG_FORMAT = "[%(levelname)s] %(message)s"


def setup_logger(verbose: bool = False, quiet: bool = False) -> logging.Logger:
    """Configure and return the application logger.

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
        handler = logging.StreamHandler(sys.stderr)
        handler.setLevel(level)
        formatter = logging.Formatter(LOG_FORMAT)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            handler.setLevel(level)

    return logger
