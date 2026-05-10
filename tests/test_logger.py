"""Tests for pyimgsorter.logger module."""

from __future__ import annotations

import logging
import sys

from pyimgsorter.logger import LOG_FORMAT, setup_logger
from pyimgsorter.progress import ProgressAwareHandler


class TestSetupLogger:
    """Tests for the setup_logger function."""

    def test_default_level_is_info(self) -> None:
        """Default logger should have INFO level."""
        logger = setup_logger()
        assert logger.level == logging.INFO

    def test_verbose_sets_debug_level(self) -> None:
        """Verbose flag should set DEBUG level."""
        logger = setup_logger(verbose=True)
        assert logger.level == logging.DEBUG

    def test_quiet_sets_warning_level(self) -> None:
        """Quiet flag should set WARNING level."""
        logger = setup_logger(quiet=True)
        assert logger.level == logging.WARNING

    def test_handler_outputs_to_stderr(self) -> None:
        """Logger handler should write to stderr."""
        logger = setup_logger()
        assert len(logger.handlers) >= 1
        handler = logger.handlers[0]
        assert isinstance(handler, logging.StreamHandler)
        assert handler.stream is sys.stderr

    def test_log_format_contains_level(self) -> None:
        """Log format should include the level field."""
        assert "%(levelname)s" in LOG_FORMAT

    def test_log_format_contains_message(self) -> None:
        """Log format should include the message field."""
        assert "%(message)s" in LOG_FORMAT

    def test_logger_name_is_pyimgsorter(self) -> None:
        """Logger should be named 'pyimgsorter'."""
        logger = setup_logger()
        assert logger.name == "pyimgsorter"

    def test_repeated_setup_does_not_add_duplicate_handlers(self) -> None:
        """Calling setup_logger multiple times should not add duplicate handlers."""
        logger1 = setup_logger()
        handler_count = len(logger1.handlers)
        logger2 = setup_logger()
        assert len(logger2.handlers) == handler_count


class TestExifreadLoggerRedirect:
    """Tests for exifread logger redirection through ProgressAwareHandler."""

    def test_exifread_logger_uses_progress_aware_handler(self) -> None:
        """exifread logger should use ProgressAwareHandler after setup."""
        setup_logger()
        exif_logger = logging.getLogger("exifread")
        assert len(exif_logger.handlers) >= 1
        assert isinstance(exif_logger.handlers[0], ProgressAwareHandler)

    def test_exifread_logger_writes_to_stderr(self) -> None:
        """exifread logger handler should write to stderr."""
        setup_logger()
        exif_logger = logging.getLogger("exifread")
        handler = exif_logger.handlers[0]
        assert isinstance(handler, logging.StreamHandler)
        assert handler.stream is sys.stderr

    def test_exifread_logger_does_not_propagate(self) -> None:
        """exifread logger should not propagate to root logger (avoid duplicates)."""
        setup_logger()
        exif_logger = logging.getLogger("exifread")
        assert exif_logger.propagate is False

    def test_exifread_logger_format_contains_exif_prefix(self) -> None:
        """exifread log messages should be prefixed with [EXIF]."""
        setup_logger()
        exif_logger = logging.getLogger("exifread")
        handler = exif_logger.handlers[0]
        fmt = handler.formatter._fmt if handler.formatter else ""
        assert "[EXIF]" in fmt

    def test_exifread_logger_level_matches_app(self) -> None:
        """exifread logger level should match the app logger level."""
        setup_logger()
        app_logger = logging.getLogger("pyimgsorter")
        exif_logger = logging.getLogger("exifread")
        assert exif_logger.level == app_logger.level
