"""Tests for pyimgsorter.exif_reader module."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from pyimgsorter.exif_reader import parse_exif_date_string, read_exif_date


class TestParseExifDateString:
    """Tests for the parse_exif_date_string function."""

    def test_valid_exif_date_string(self) -> None:
        """Should parse a valid EXIF date string."""
        result = parse_exif_date_string("2024:03:15 14:30:00")
        assert result == datetime(2024, 3, 15, 14, 30, 0)

    def test_invalid_format_returns_none(self) -> None:
        """Should return None for an invalid date format."""
        result = parse_exif_date_string("not-a-date")
        assert result is None

    def test_empty_string_returns_none(self) -> None:
        """Should return None for an empty string."""
        result = parse_exif_date_string("")
        assert result is None

    def test_whitespace_only_returns_none(self) -> None:
        """Should return None for a whitespace-only string."""
        result = parse_exif_date_string("   ")
        assert result is None

    def test_partial_date_returns_none(self) -> None:
        """Should return None for a partial date string."""
        result = parse_exif_date_string("2024:03:15")
        assert result is None

    def test_strips_whitespace(self) -> None:
        """Should handle leading/trailing whitespace."""
        result = parse_exif_date_string("  2024:03:15 14:30:00  ")
        assert result == datetime(2024, 3, 15, 14, 30, 0)


class TestReadExifDate:
    """Tests for the read_exif_date function."""

    def test_reads_datetime_original(self, jpg_with_exif: Path) -> None:
        """Should read EXIF DateTimeOriginal from a JPEG."""
        result = read_exif_date(jpg_with_exif)
        assert result is not None
        assert result.year == 2024
        assert result.month == 3
        assert result.day == 15

    def test_reads_datetime_fallback(self, jpg_with_exif_datetime_only: Path) -> None:
        """Should fall back to EXIF DateTime when DateTimeOriginal is absent."""
        result = read_exif_date(jpg_with_exif_datetime_only)
        assert result is not None
        assert result.year == 2024
        assert result.month == 6
        assert result.day == 20

    def test_returns_none_for_no_exif(self, jpg_without_exif: Path) -> None:
        """Should return None for a JPEG without EXIF data."""
        result = read_exif_date(jpg_without_exif)
        assert result is None

    def test_returns_none_for_corrupted_file(self, corrupted_jpg: Path) -> None:
        """Should return None for a corrupted file (not a valid JPEG)."""
        result = read_exif_date(corrupted_jpg)
        assert result is None

    def test_returns_none_for_nonexistent_file(self, tmp_path: Path) -> None:
        """Should return None for a file that doesn't exist."""
        result = read_exif_date(tmp_path / "nonexistent.jpg")
        assert result is None
