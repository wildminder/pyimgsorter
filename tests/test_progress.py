"""Tests for pyimgsorter.progress module."""

from __future__ import annotations

import io
import logging
import os
import re
import sys
from pathlib import Path
from unittest.mock import patch

from pyimgsorter.progress import (
    CurrentFileFilter,
    ProgressBar,
    ProgressAwareHandler,
    _ICON_ERROR,
    _ICON_MOVED,
    _ICON_SKIP,
    _SPINNER_FRAMES,
    _ESC_CLEAR_LINE,
    _ESC_RESET,
    set_active_progress,
    set_current_file,
    supports_ansi,
)


class TestProgressBarInit:
    """Tests for ProgressBar initialization."""

    def test_default_values(self) -> None:
        """Should initialize with sensible defaults."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        assert bar.total == 10
        assert bar.width == 20
        assert bar.show_spinner is True
        assert bar._current == 0
        assert bar._moved == 0
        assert bar._skipped == 0
        assert bar._errors == 0

    def test_custom_width(self) -> None:
        """Should accept custom bar width."""
        bar = ProgressBar(total=10, width=30, color=False, stream=io.StringIO())
        assert bar.width == 30

    def test_spinner_disabled(self) -> None:
        """Should allow disabling the spinner."""
        bar = ProgressBar(total=10, show_spinner=False, color=False, stream=io.StringIO())
        assert bar.show_spinner is False


class TestProgressBarUpdate:
    """Tests for ProgressBar.update() action tracking."""

    def test_update_moved_increments_counters(self) -> None:
        """Should increment current and moved on 'moved' action."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        assert bar._current == 1
        assert bar._moved == 1
        assert bar._skipped == 0
        assert bar._errors == 0

    def test_update_skipped_increments_counters(self) -> None:
        """Should increment current and skipped on 'skipped' action."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("skipped", "photo.jpg")
        assert bar._current == 1
        assert bar._skipped == 1
        assert bar._moved == 0

    def test_update_error_increments_counters(self) -> None:
        """Should increment current and errors on 'error' action."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("error", "photo.jpg")
        assert bar._current == 1
        assert bar._errors == 1

    def test_update_dry_run_increments_moved(self) -> None:
        """Should increment current and moved on 'dry_run' action."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("dry_run", "photo.jpg")
        assert bar._current == 1
        assert bar._moved == 1

    def test_multiple_updates_accumulate(self) -> None:
        """Should accumulate counts across multiple updates."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar.update("moved", "a.jpg")
        bar.update("moved", "b.jpg")
        bar.update("skipped", "c.jpg")
        bar.update("error", "d.jpg")
        assert bar._current == 4
        assert bar._moved == 2
        assert bar._skipped == 1
        assert bar._errors == 1

    def test_filename_is_stored(self) -> None:
        """Should store the last filename."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        assert bar._last_filename == "photo.jpg"

    def test_empty_filename_preserves_previous(self) -> None:
        """Should keep the previous filename if empty string is passed."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        bar.update("moved", "")
        assert bar._last_filename == "photo.jpg"


class TestProgressBarRendering:
    """Tests for ProgressBar rendering output."""

    def _get_output(self, bar: ProgressBar) -> str:
        """Capture the rendered output from the progress bar's stream."""
        stream = bar.stream
        assert isinstance(stream, io.StringIO)
        return stream.getvalue()

    def test_renders_something(self) -> None:
        """Should produce output when updated."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        assert len(output) > 0

    def test_contains_percentage(self) -> None:
        """Should include percentage in output."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        assert "10%" in output

    def test_contains_counter(self) -> None:
        """Should include current/total counter."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        assert "1/10" in output

    def test_contains_filename(self) -> None:
        """Should include the current filename."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        assert "photo.jpg" in output

    def test_contains_status_icons(self) -> None:
        """Should include moved/skipped/error icons."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "a.jpg")
        output = self._get_output(bar)
        assert _ICON_MOVED in output
        assert _ICON_SKIP in output
        assert _ICON_ERROR in output

    def test_contains_bar_characters(self) -> None:
        """Should include block characters for the bar."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        # Should contain either filled or empty bar characters
        assert "█" in output or "░" in output

    def test_spinner_in_output_when_enabled(self) -> None:
        """Should include a spinner frame when show_spinner is True."""
        bar = ProgressBar(total=5, show_spinner=True, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        # One of the spinner frames should be in the output
        assert any(frame in output for frame in _SPINNER_FRAMES)

    def test_no_spinner_when_disabled(self) -> None:
        """Should not include spinner frames when show_spinner is False."""
        bar = ProgressBar(total=5, show_spinner=False, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        for frame in _SPINNER_FRAMES:
            assert frame not in output

    def test_100_percent_at_finish(self) -> None:
        """Should show 100% when finish is called."""
        bar = ProgressBar(total=2, color=False, stream=io.StringIO())
        bar.update("moved", "a.jpg")
        bar.update("moved", "b.jpg")
        bar.finish()
        output = self._get_output(bar)
        assert "100%" in output

    def test_finish_writes_newline(self) -> None:
        """Should write a newline on finish."""
        bar = ProgressBar(total=1, color=False, stream=io.StringIO())
        bar.update("moved", "a.jpg")
        bar.finish()
        output = self._get_output(bar)
        assert output.endswith("\n")

    def test_long_filename_is_truncated(self) -> None:
        """Should truncate filenames longer than 20 characters."""
        long_name = "a" * 30 + ".jpg"
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", long_name)
        output = self._get_output(bar)
        assert "…" in output
        # Should not contain the full long name
        assert long_name not in output

    def test_elapsed_time_shown(self) -> None:
        """Should include elapsed time indicator."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        # Should contain a time pattern like "0.0s"
        assert re.search(r"\d+\.\d+s", output) is not None


class TestProgressBarPercentage:
    """Tests for percentage calculation."""

    def test_zero_percent_at_start(self) -> None:
        """Should be 0% before any updates."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        assert bar._pct() == 0

    def test_50_percent_at_halfway(self) -> None:
        """Should be 50% at halfway."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar._current = 5
        assert bar._pct() == 50

    def test_100_percent_at_complete(self) -> None:
        """Should be 100% when all items processed."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar._current = 10
        assert bar._pct() == 100

    def test_zero_total_returns_100(self) -> None:
        """Should return 100% when total is 0 (nothing to do)."""
        bar = ProgressBar(total=0, color=False, stream=io.StringIO())
        assert bar._pct() == 100

    def test_capped_at_100(self) -> None:
        """Should not exceed 100% even if current > total."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar._current = 10
        assert bar._pct() == 100


class TestProgressBarBarBuild:
    """Tests for the visual bar construction."""

    def test_empty_bar_at_zero(self) -> None:
        """Should render an empty bar at 0%."""
        bar = ProgressBar(total=10, width=10, color=False, stream=io.StringIO())
        result = bar._build_bar()
        assert "░" in result
        assert "█" not in result

    def test_full_bar_at_100(self) -> None:
        """Should render a full bar at 100%."""
        bar = ProgressBar(total=10, width=10, color=False, stream=io.StringIO())
        bar._current = 10
        result = bar._build_bar()
        assert "█" in result

    def test_bar_has_brackets(self) -> None:
        """Should wrap the bar in brackets."""
        bar = ProgressBar(total=10, width=10, color=False, stream=io.StringIO())
        result = bar._build_bar()
        assert result.startswith("[")
        assert result.endswith("]")

    def test_partial_bar_has_both_chars(self) -> None:
        """Should contain both filled and empty characters at 50%."""
        bar = ProgressBar(total=10, width=10, color=False, stream=io.StringIO())
        bar._current = 5
        result = bar._build_bar()
        assert "█" in result
        assert "░" in result


class TestProgressBarColorMode:
    """Tests for color vs no-color rendering."""

    def test_no_color_mode_no_escape_codes(self) -> None:
        """Should not include ANSI escape codes when color is False."""
        bar = ProgressBar(total=5, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        assert _ESC_RESET not in output

    def test_color_mode_includes_escape_codes(self) -> None:
        """Should include ANSI escape codes when color is True."""
        bar = ProgressBar(total=5, color=True, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        output = self._get_output(bar)
        assert _ESC_RESET in output

    def _get_output(self, bar: ProgressBar) -> str:
        """Capture the rendered output from the progress bar's stream."""
        stream = bar.stream
        assert isinstance(stream, io.StringIO)
        return stream.getvalue()


class TestProgressBarWithOrganizer:
    """Integration tests for progress bar with organize_files."""

    @staticmethod
    def _create_jpeg_with_exif(path: Path, date_original: str = "2024:03:15 14:30:00") -> Path:
        import piexif
        from PIL import Image
        img = Image.new("RGB", (10, 10), color="blue")
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}
        exif_dict["Exif"][piexif.ExifIFD.DateTimeOriginal] = date_original
        exif_bytes = piexif.dump(exif_dict)
        img.save(str(path), "JPEG", exif=exif_bytes)
        return path

    @staticmethod
    def _create_jpeg(path: Path) -> Path:
        from PIL import Image
        img = Image.new("RGB", (10, 10), color="red")
        img.save(str(path), "JPEG")
        return path

    def test_progress_bar_receives_all_updates(self, tmp_path: Path) -> None:
        """Progress bar should receive updates for each processed file."""
        from pyimgsorter.config import SorterConfig
        from pyimgsorter.organizer import organize_files

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        self._create_jpeg_with_exif(input_dir / "photo1.jpg", "2024:03:15 14:30:00")
        self._create_jpeg_with_exif(input_dir / "photo2.jpg", "2024:06:20 09:00:00")

        config = SorterConfig(input_path=input_dir)
        files = [input_dir / "photo1.jpg", input_dir / "photo2.jpg"]

        bar = ProgressBar(total=2, color=False, stream=io.StringIO())
        result = organize_files(files, config, progress=bar)

        assert bar._current == 2
        assert bar._moved == 2
        assert len(result.moved) == 2

    def test_progress_bar_tracks_skips(self, tmp_path: Path) -> None:
        """Progress bar should track skipped files."""
        from pyimgsorter.config import SorterConfig
        from pyimgsorter.organizer import organize_files

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        self._create_jpeg(input_dir / "no_exif.jpg")

        config = SorterConfig(input_path=input_dir, no_exif_strategy="skip")
        files = [input_dir / "no_exif.jpg"]

        bar = ProgressBar(total=1, color=False, stream=io.StringIO())
        result = organize_files(files, config, progress=bar)

        assert bar._current == 1
        assert bar._skipped == 1
        assert len(result.skipped) == 1

    def test_organize_without_progress_bar_still_works(self, tmp_path: Path) -> None:
        """organize_files should work fine with progress=None."""
        from pyimgsorter.config import SorterConfig
        from pyimgsorter.organizer import organize_files

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        self._create_jpeg_with_exif(input_dir / "photo.jpg")

        config = SorterConfig(input_path=input_dir)
        files = [input_dir / "photo.jpg"]

        # Should not raise
        result = organize_files(files, config, progress=None)
        assert len(result.moved) == 1


class TestSetActiveProgress:
    """Tests for set_active_progress function."""

    def setup_method(self) -> None:
        """Clean up active progress bar before each test."""
        set_active_progress(None)

    def teardown_method(self) -> None:
        """Clean up active progress bar after each test."""
        set_active_progress(None)

    def test_register_progress_bar(self) -> None:
        """Should register a progress bar as active."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        set_active_progress(bar)
        # No exception means success; verify by using the handler

    def test_unregister_with_none(self) -> None:
        """Should unregister active progress bar when None is passed."""
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        set_active_progress(bar)
        set_active_progress(None)
        # No exception means success


class TestProgressAwareHandler:
    """Tests for ProgressAwareHandler that clears progress bar before log messages."""

    def setup_method(self) -> None:
        """Clean up active progress bar before each test."""
        set_active_progress(None)

    def teardown_method(self) -> None:
        """Clean up active progress bar after each test."""
        set_active_progress(None)

    def test_handler_clears_line_when_progress_active(self) -> None:
        """Should write clear-line escape before log message when progress bar is active."""
        stream = io.StringIO()
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")  # Render once so _last_draw_len > 0
        set_active_progress(bar)

        handler = ProgressAwareHandler(stream)
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logger = logging.getLogger("test_clear_active")
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        logger.info("Test message")

        output = stream.getvalue()
        # Should contain a line clear (ANSI or spaces depending on color mode)
        if bar.color:
            assert _ESC_CLEAR_LINE in output
        else:
            # Non-ANSI clear: \r + spaces + \r
            assert "\r" in output
        # Should contain the actual log message
        assert "Test message" in output

    def test_handler_no_clear_when_no_progress(self) -> None:
        """Should not write clear-line escape when no progress bar is active."""
        stream = io.StringIO()
        set_active_progress(None)

        handler = ProgressAwareHandler(stream)
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logger = logging.getLogger("test_clear_none")
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        logger.info("Test message")

        output = stream.getvalue()
        # Should NOT contain the clear-line escape code
        assert _ESC_CLEAR_LINE not in output
        # Should still contain the log message
        assert "Test message" in output

    def test_handler_no_clear_when_progress_not_drawn(self) -> None:
        """Should not clear when progress bar exists but hasn't been drawn yet."""
        stream = io.StringIO()
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        # Don't call update() — _last_draw_len stays 0
        set_active_progress(bar)

        handler = ProgressAwareHandler(stream)
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logger = logging.getLogger("test_clear_not_drawn")
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        logger.info("Test message")

        output = stream.getvalue()
        # Should NOT contain the clear-line escape code (bar hasn't been drawn)
        assert _ESC_CLEAR_LINE not in output

    def test_handler_writes_log_on_new_line(self) -> None:
        """Log message should start on a fresh line, not appended to progress bar."""
        stream = io.StringIO()
        bar = ProgressBar(total=10, color=False, stream=io.StringIO())
        bar.update("moved", "photo.jpg")
        set_active_progress(bar)

        handler = ProgressAwareHandler(stream)
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logger = logging.getLogger("test_newline")
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        logger.info("Moved photo")

        output = stream.getvalue()
        # The log message should be on its own line (after the clear)
        assert "[INFO] Moved photo" in output


class TestSetCurrentFile:
    """Tests for set_current_file function."""

    def setup_method(self) -> None:
        """Clean up current file before each test."""
        set_current_file("")

    def teardown_method(self) -> None:
        """Clean up current file after each test."""
        set_current_file("")

    def test_set_current_file(self) -> None:
        """Should set the current file name."""
        set_current_file("photo.jpg")
        # No exception means success

    def test_clear_current_file(self) -> None:
        """Should clear the current file name with empty string."""
        set_current_file("photo.jpg")
        set_current_file("")
        # No exception means success


class TestCurrentFileFilter:
    """Tests for CurrentFileFilter that prepends filename to log messages."""

    def setup_method(self) -> None:
        """Clean up current file before each test."""
        set_current_file("")

    def teardown_method(self) -> None:
        """Clean up current file after each test."""
        set_current_file("")

    def test_prepends_filename_when_set(self) -> None:
        """Should prepend [filename] to log message when current file is set."""
        set_current_file("IMG_001.jpg")
        record = logging.LogRecord(
            name="exifread", level=logging.WARNING, pathname="", lineno=0,
            msg="Possibly corrupted field Tag 0x2449", args=None, exc_info=None,
        )
        filt = CurrentFileFilter()
        result = filt.filter(record)
        assert result is True
        assert "[IMG_001.jpg]" in record.msg
        assert "Possibly corrupted field Tag 0x2449" in record.msg

    def test_no_prepend_when_not_set(self) -> None:
        """Should not modify message when no current file is set."""
        set_current_file("")
        record = logging.LogRecord(
            name="exifread", level=logging.WARNING, pathname="", lineno=0,
            msg="Possibly corrupted field", args=None, exc_info=None,
        )
        filt = CurrentFileFilter()
        filt.filter(record)
        assert record.msg == "Possibly corrupted field"

    def test_no_prepend_when_filename_already_in_message(self) -> None:
        """Should not double-prepend if filename is already in the message."""
        set_current_file("IMG_001.jpg")
        record = logging.LogRecord(
            name="exifread", level=logging.WARNING, pathname="", lineno=0,
            msg="Processing IMG_001.jpg: corrupted field", args=None, exc_info=None,
        )
        filt = CurrentFileFilter()
        filt.filter(record)
        # Should not add [IMG_001.jpg] prefix since filename is already in message
        assert record.msg == "Processing IMG_001.jpg: corrupted field"

    def test_filter_always_returns_true(self) -> None:
        """Filter should always return True (never blocks records)."""
        set_current_file("photo.jpg")
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=None, exc_info=None,
        )
        filt = CurrentFileFilter()
        assert filt.filter(record) is True

    def test_integration_with_exifread_logger(self) -> None:
        """EXIF warnings should include filename when set_current_file is used."""
        stream = io.StringIO()
        handler = ProgressAwareHandler(stream)
        handler.setFormatter(logging.Formatter("[EXIF] %(message)s"))

        exif_logger = logging.getLogger("exifread_test_integration")
        exif_logger.handlers.clear()
        exif_logger.addHandler(handler)
        exif_logger.addFilter(CurrentFileFilter())
        exif_logger.setLevel(logging.WARNING)

        set_current_file("corrupted.jpg")
        exif_logger.warning("Possibly corrupted field Tag 0x2449")
        set_current_file("")

        output = stream.getvalue()
        assert "[corrupted.jpg]" in output
        assert "Possibly corrupted field" in output
    
    
class TestSupportsAnsi:
    """Tests for the supports_ansi() terminal capability check."""

    def test_returns_false_for_non_tty(self) -> None:
        """Should return False when the stream is not a TTY."""
        # StringIO is never a TTY
        stream = io.StringIO()
        assert supports_ansi(stream) is False

    def test_returns_false_when_no_color_set(self) -> None:
        """Should return False when NO_COLOR environment variable is set."""
        with patch.dict(os.environ, {"NO_COLOR": "1"}):
            # Even with a mock TTY, NO_COLOR should disable ANSI
            mock_stream = io.StringIO()
            mock_stream.isatty = lambda: True  # type: ignore[attr-defined]
            assert supports_ansi(mock_stream) is False

    def test_returns_false_when_isatty_false(self) -> None:
        """Should return False when isatty() returns False."""
        mock_stream = io.StringIO()
        mock_stream.isatty = lambda: False  # type: ignore[attr-defined]
        assert supports_ansi(mock_stream) is False

    def test_non_windows_tty_with_no_color_unset(self) -> None:
        """On non-Windows, a TTY without NO_COLOR should return True."""
        mock_stream = io.StringIO()
        mock_stream.isatty = lambda: True  # type: ignore[attr-defined]
        with patch.dict(os.environ, {}, clear=False):
            # Remove NO_COLOR if present
            os.environ.pop("NO_COLOR", None)
            with patch("pyimgsorter.progress.sys") as mock_sys:
                mock_sys.platform = "linux"
                mock_sys.stderr = mock_stream
                # Need to reimport or call directly
                from pyimgsorter.progress import _enable_windows_ansi
                # Simulate non-Windows by resetting the global
                import pyimgsorter.progress as prog_mod
                prog_mod._WINDOWS_ANSI_ENABLED = True
                assert supports_ansi(mock_stream) is True

    def test_defaults_to_stderr(self) -> None:
        """Should use sys.stderr when no stream is provided."""
        # In test environment, stderr is not a TTY
        assert supports_ansi() is False
