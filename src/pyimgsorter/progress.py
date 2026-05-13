"""Animated progress bar for PyImgSorter with UTF-8 block characters."""

from __future__ import annotations

import logging
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Literal

# ── Visual elements ──────────────────────────────────────────────────────────

# Type for progress bar action parameter
ProgressAction = Literal["moved", "skipped", "error", "dry_run"]

# Block characters for smooth progress fill (empty → full)
_BAR_SEGMENTS = (" ", "▏", "▎", "▍", "▌", "▋", "▊", "▉", "█")

# Spinner frames (Braille-based)
_SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")

# Status icons
_ICON_MOVED = "✔"
_ICON_SKIP = "⏭"
_ICON_ERROR = "✖"
_ICON_DRY = "◌"

# ANSI escape codes
_ESC_CURSOR_LEFT = "\033[D"
_ESC_CLEAR_LINE = "\033[2K"
_ESC_RESET = "\033[0m"
_ESC_BOLD = "\033[1m"
_ESC_DIM = "\033[2m"
_ESC_GREEN = "\033[32m"
_ESC_YELLOW = "\033[33m"
_ESC_RED = "\033[31m"
_ESC_CYAN = "\033[36m"
_ESC_WHITE = "\033[37m"


# ── Windows ANSI support ────────────────────────────────────────────────────

_WINDOWS_ANSI_ENABLED: bool = False


def _enable_windows_ansi() -> bool:
    """Enable ANSI escape code processing on Windows consoles.

    On Windows 10+, the legacy ``cmd.exe`` console does not process ANSI
    escape codes by default.  This function calls the Win32 API to set the
    ``ENABLE_VIRTUAL_TERMINAL_PROCESSING`` flag on the stderr console handle.
    If the flag is already set (e.g. Windows Terminal), this is a no-op.

    Returns:
        True if ANSI was successfully enabled or was already available,
        False if the platform is Windows but the API call failed.
    """
    global _WINDOWS_ANSI_ENABLED  # noqa: PLW0603

    if sys.platform != "win32":
        _WINDOWS_ANSI_ENABLED = True
        return True

    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[union-attr]

        # Get handle to stderr (STD_ERROR_HANDLE = -12)
        STD_ERROR_HANDLE = -12
        handle = kernel32.GetStdHandle(STD_ERROR_HANDLE)
        if handle == -1:  # INVALID_HANDLE_VALUE
            _WINDOWS_ANSI_ENABLED = False
            return False

        # Get current console mode
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            _WINDOWS_ANSI_ENABLED = False
            return False

        # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        if mode.value & ENABLE_VIRTUAL_TERMINAL_PROCESSING:
            # Already enabled (e.g. Windows Terminal)
            _WINDOWS_ANSI_ENABLED = True
            return True

        # Try to enable it
        new_mode = wintypes.DWORD(mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING)
        if not kernel32.SetConsoleMode(handle, new_mode):
            _WINDOWS_ANSI_ENABLED = False
            return False

        _WINDOWS_ANSI_ENABLED = True
        return True

    except (OSError, AttributeError):
        # ctypes unavailable or not a real Windows console
        _WINDOWS_ANSI_ENABLED = False
        return False


def supports_ansi(stream: sys.TextIO | None = None) -> bool:
    """Check whether the given stream supports ANSI escape codes.

    Combines three checks:
    1. The stream must be a TTY (``isatty()`` returns True).
    2. On Windows, ``ENABLE_VIRTUAL_TERMINAL_PROCESSING`` must be
       available (attempting to enable it if not already set).
    3. The ``NO_COLOR`` environment variable is respected (see
       https://no-color.org/).

    Args:
        stream: The output stream to check. Defaults to ``sys.stderr``.

    Returns:
        True if ANSI escape codes can be used on this stream.
    """
    if stream is None:
        stream = sys.stderr

    # Respect NO_COLOR environment variable (https://no-color.org/)
    if os.environ.get("NO_COLOR", "") != "":
        return False

    # Must be connected to a terminal
    if not stream.isatty():
        return False

    # On Windows, ensure ANSI processing is enabled
    if sys.platform == "win32" and not _WINDOWS_ANSI_ENABLED:
        _enable_windows_ansi()
        if not _WINDOWS_ANSI_ENABLED:
            return False

    return True


@dataclass
class ProgressBar:
    """Animated terminal progress bar with UTF-8 block characters.

    Renders a single-line progress display that updates in-place:

        ⠋ ████████░░░░░░░░  40% │  8/20 │ ✔ 5  ⏭ 3  ✖ 0 │ photo.jpg

    Attributes:
        total: Total number of items to process.
        width: Width of the bar in terminal columns (default 20).
        show_spinner: Whether to animate a spinner prefix.
        color: Whether to use ANSI colors.
        stream: Output stream (default sys.stderr).
    """

    total: int
    width: int = 20
    show_spinner: bool = True
    color: bool = True
    stream: sys.TextIO = sys.stderr  # type: ignore[assignment] — sys.stderr is IO[str] which satisfies TextIO at runtime

    _current: int = field(default=0, init=False)
    _moved: int = field(default=0, init=False)
    _skipped: int = field(default=0, init=False)
    _errors: int = field(default=0, init=False)
    _spinner_idx: int = field(default=0, init=False)
    _last_filename: str = field(default="", init=False)
    _start_time: float = field(default=0.0, init=False)
    _last_draw_len: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        """Initialize start time."""
        self._start_time = time.monotonic()

    # ── Public API ────────────────────────────────────────────────────────

    def update(self, action: ProgressAction, filename: str = "") -> None:
        """Advance the progress bar by one step.

        Args:
            action: One of ``"moved"``, ``"skipped"``, ``"error"``, ``"dry_run"``.
            filename: Current file being processed (shown at the right edge).
        """
        self._current += 1
        if action == "moved":
            self._moved += 1
        elif action == "skipped":
            self._skipped += 1
        elif action == "error":
            self._errors += 1
        elif action == "dry_run":
            self._moved += 1

        if filename:
            self._last_filename = filename

        self._spinner_idx = (self._spinner_idx + 1) % len(_SPINNER_FRAMES)
        self._render()

    def finish(self) -> None:
        """Render the final 100% state and print a newline."""
        self._current = self.total
        self._render()
        self.stream.write("\n")
        self.stream.flush()
        self._last_draw_len = 0

    # ── Rendering ─────────────────────────────────────────────────────────

    def _render(self) -> None:
        """Render the progress bar to the output stream."""
        parts: list[str] = []

        # Spinner
        if self.show_spinner:
            spinner = _SPINNER_FRAMES[self._spinner_idx]
            parts.append(self._c(_ESC_CYAN, spinner) + " ")

        # Progress bar
        bar_str = self._build_bar()
        parts.append(bar_str + " ")

        # Percentage
        pct = self._pct()
        pct_str = f"{pct:3d}%"
        parts.append(self._c(_ESC_BOLD, pct_str) + " ")

        # Counter
        counter = f"│ {self._current}/{self.total} "
        parts.append(self._c(_ESC_DIM, counter))

        # Stats
        stats = (
            f"│ "
            f"{self._c(_ESC_GREEN, _ICON_MOVED)} {self._moved}  "
            f"{self._c(_ESC_YELLOW, _ICON_SKIP)} {self._skipped}  "
            f"{self._c(_ESC_RED, _ICON_ERROR)} {self._errors} "
        )
        parts.append(stats)

        # Elapsed time
        elapsed = time.monotonic() - self._start_time
        parts.append(self._c(_ESC_DIM, f"│ {elapsed:.1f}s "))

        # Current filename (truncated)
        if self._last_filename:
            max_name = 20
            name = self._last_filename
            if len(name) > max_name:
                name = "…" + name[-(max_name - 1):]
            parts.append(self._c(_ESC_DIM, f"│ {name}"))

        line = "".join(parts)

        # Clear previous render and write new line
        if self._last_draw_len > 0:
            if self.color:
                self.stream.write("\r" + _ESC_CLEAR_LINE)
            else:
                self.stream.write("\r" + " " * self._last_draw_len + "\r")
        self.stream.write(line)
        self.stream.flush()
        self._last_draw_len = len(line)

    def _build_bar(self) -> str:
        """Build the visual bar string with block characters.

        Uses fractional block elements for sub-character precision:
        '█' for full cells, '▏▎▍▌▋▊▉' for the partial cell, '░' for empty.

        Returns:
            The rendered bar string wrapped in brackets.
        """
        pct = self._pct() / 100.0
        filled = pct * self.width

        full_cells = int(filled)
        partial = filled - full_cells

        # Build filled portion
        bar = "█" * full_cells

        # Add partial cell
        if full_cells < self.width:
            seg_idx = int(partial * (len(_BAR_SEGMENTS) - 1))
            if seg_idx > 0:
                bar += _BAR_SEGMENTS[seg_idx]
                full_cells += 1  # count partial as filled for padding

        # Pad with empty indicator
        remaining = self.width - full_cells
        if remaining > 0:
            bar += "░" * remaining

        # Color the bar
        if self.color:
            if pct >= 1.0:
                colored = self._c(_ESC_GREEN, bar)
            else:
                colored = self._c(_ESC_CYAN, bar)
        else:
            colored = bar

        return f"[{colored}]"

    def _pct(self) -> int:
        """Return current percentage (0–100)."""
        if self.total <= 0:
            return 100
        return min(100, int(self._current / self.total * 100))

    def _c(self, code: str, text: str) -> str:
        """Wrap text in an ANSI escape code if colors are enabled."""
        if self.color:
            return f"{code}{text}{_ESC_RESET}"
        return text


# ── Module-level active progress bar reference ───────────────────────────────

_active_progress: ProgressBar | None = None


def set_active_progress(bar: ProgressBar | None) -> None:
    """Register the active progress bar so log messages can clear it first.

    Args:
        bar: The currently active ProgressBar, or None to unregister.
    """
    global _active_progress
    _active_progress = bar


# ── Current file filter for adding filename context to log messages ──────────

_current_file: str = ""


def set_current_file(filename: str) -> None:
    """Set the current file being processed, for use in log messages.

    When set, the ``CurrentFileFilter`` will prepend the filename to
    any log record that doesn't already contain it.

    Args:
        filename: The name of the file currently being processed, or
            empty string to clear.
    """
    global _current_file
    _current_file = filename


class CurrentFileFilter(logging.Filter):
    """Logging filter that prepends the current filename to log messages.

    This is useful for third-party loggers (like ``exifread``) that emit
    warnings without including the filename. The filter adds the filename
    as a prefix to ``record.msg`` so it appears in the output.

    Set the current filename via :func:`set_current_file` before calling
    the code that may emit log messages.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Prepend the current filename to the log message if set.

        Args:
            record: The log record to potentially modify.

        Returns:
            Always True (never filters out records).
        """
        if _current_file and _current_file not in record.getMessage():
            record.msg = f"[{_current_file}] {record.msg}"
        return True


class ProgressAwareHandler(logging.StreamHandler):
    """Logging handler that clears the progress bar before emitting log messages.

    When a progress bar is active on stderr, log messages would otherwise
    append to the same line, producing garbled output like::

        ⠋ [████████░░░░] 40% │ 4/10 │ ✔ 2 ⏭ 2 ✖ 0[INFO] Moved photo.jpg

    This handler clears the progress bar line, writes the log message on
    a fresh line, and then the progress bar re-renders on the next update.
    """

    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record, clearing the progress bar if active.

        Clears the progress bar line from the terminal, writes the log
        message on a fresh line, and resets the bar's draw state so it
        will fully redraw on the next update (instead of trying to
        overwrite the now-gone previous render).

        Args:
            record: The log record to emit.
        """
        if _active_progress is not None and _active_progress._last_draw_len > 0:
            try:
                if _active_progress.color:
                    self.stream.write("\r" + _ESC_CLEAR_LINE)
                else:
                    self.stream.write("\r" + " " * _active_progress._last_draw_len + "\r")
                self.stream.flush()
                _active_progress._last_draw_len = 0
            except (OSError, ValueError):
                pass # Terminal I/O error during progress bar clear — safe to ignore
        super().emit(record)
