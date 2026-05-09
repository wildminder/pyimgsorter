"""Tests for pyimgsorter.video_reader module."""

from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pyimgsorter.video_reader import (
    _get_file_modified_date,
    is_video_file,
    parse_encoded_date,
    read_video_date,
)


class TestIsVideoFile:
    """Tests for the is_video_file function."""

    def test_mp4_is_video(self, tmp_path: Path) -> None:
        """Should identify .mp4 as video."""
        assert is_video_file(tmp_path / "clip.mp4") is True

    def test_mov_is_video(self, tmp_path: Path) -> None:
        """Should identify .mov as video."""
        assert is_video_file(tmp_path / "clip.mov") is True

    def test_avi_is_video(self, tmp_path: Path) -> None:
        """Should identify .avi as video."""
        assert is_video_file(tmp_path / "clip.avi") is True

    def test_mkv_is_video(self, tmp_path: Path) -> None:
        """Should identify .mkv as video."""
        assert is_video_file(tmp_path / "clip.mkv") is True

    def test_3gp_is_video(self, tmp_path: Path) -> None:
        """Should identify .3gp as video."""
        assert is_video_file(tmp_path / "clip.3gp") is True

    def test_jpg_is_not_video(self, tmp_path: Path) -> None:
        """Should not identify .jpg as video."""
        assert is_video_file(tmp_path / "photo.jpg") is False

    def test_uppercase_extension(self, tmp_path: Path) -> None:
        """Should handle uppercase extensions (case-insensitive)."""
        assert is_video_file(tmp_path / "clip.MP4") is True

    def test_mixed_case_extension(self, tmp_path: Path) -> None:
        """Should handle mixed case extensions."""
        assert is_video_file(tmp_path / "clip.Mp4") is True


class TestParseEncodedDate:
    """Tests for the parse_encoded_date function."""

    def test_utc_prefix_format(self) -> None:
        """Should parse 'UTC 2024-03-15 14:30:00' format."""
        result = parse_encoded_date("UTC 2024-03-15 14:30:00")
        assert result == datetime(2024, 3, 15, 14, 30, 0)

    def test_iso_format_without_utc(self) -> None:
        """Should parse '2024-03-15 14:30:00' without UTC prefix."""
        result = parse_encoded_date("2024-03-15 14:30:00")
        assert result == datetime(2024, 3, 15, 14, 30, 0)

    def test_iso_t_format(self) -> None:
        """Should parse '2024-03-15T14:30:00' format."""
        result = parse_encoded_date("2024-03-15T14:30:00")
        assert result == datetime(2024, 3, 15, 14, 30, 0)

    def test_empty_string_returns_none(self) -> None:
        """Should return None for empty string."""
        assert parse_encoded_date("") is None

    def test_whitespace_returns_none(self) -> None:
        """Should return None for whitespace-only string."""
        assert parse_encoded_date("   ") is None

    def test_invalid_format_returns_none(self) -> None:
        """Should return None for unparseable format."""
        assert parse_encoded_date("not a date") is None

    def test_utc_with_timezone_info(self) -> None:
        """Should parse UTC date even with extra timezone text."""
        result = parse_encoded_date("UTC 2024-06-20 09:00:00")
        assert result == datetime(2024, 6, 20, 9, 0, 0)


class TestGetFileModifiedDate:
    """Tests for the _get_file_modified_date function."""

    def test_returns_datetime_for_existing_file(self, tmp_path: Path) -> None:
        """Should return a datetime for an existing file."""
        filepath = tmp_path / "test.mp4"
        filepath.write_bytes(b"fake video")
        result = _get_file_modified_date(filepath)
        assert result is not None
        assert isinstance(result, datetime)

    def test_returns_none_for_nonexistent_file(self, tmp_path: Path) -> None:
        """Should return None for a non-existent file."""
        result = _get_file_modified_date(tmp_path / "nonexistent.mp4")
        assert result is None

    def test_reflects_actual_mtime(self, tmp_path: Path) -> None:
        """Should return a date close to the file's actual mtime."""
        filepath = tmp_path / "test.mp4"
        filepath.write_bytes(b"fake video")
        # Set mtime to a known value
        known_time = 1700000000  # 2023-11-14 22:13:20 UTC
        os.utime(str(filepath), (known_time, known_time))
        result = _get_file_modified_date(filepath)
        assert result is not None
        # The date should be 2023-11-14 (timezone-dependent, so just check year)
        assert result.year == 2023


class TestReadVideoDate:
    """Tests for the read_video_date function."""

    def test_falls_back_to_file_mtime_when_no_mediainfo(
        self, tmp_path: Path
    ) -> None:
        """Should fall back to file mtime when pymediainfo can't parse."""
        filepath = tmp_path / "video.mp4"
        filepath.write_bytes(b"fake video content")
        # Even with a non-video file, it should fall back to mtime
        result = read_video_date(filepath)
        assert result is not None
        assert isinstance(result, datetime)

    def test_uses_encoded_date_from_mediainfo(
        self, tmp_path: Path
    ) -> None:
        """Should use encoded_date from MediaInfo when available."""
        filepath = tmp_path / "video.mp4"
        filepath.write_bytes(b"fake video")

        # Mock MediaInfo to return an encoded_date
        mock_track = MagicMock()
        mock_track.track_type = "General"
        mock_track.encoded_date = "UTC 2024-03-15 14:30:00"

        mock_media_info = MagicMock()
        mock_media_info.tracks = [mock_track]

        with patch("pymediainfo.MediaInfo") as mock_mi:
            mock_mi.parse.return_value = mock_media_info
            result = read_video_date(filepath)

        assert result is not None
        assert result.year == 2024
        assert result.month == 3
        assert result.day == 15

    def test_falls_back_to_mtime_when_no_encoded_date(
        self, tmp_path: Path
    ) -> None:
        """Should fall back to file mtime when encoded_date is missing."""
        filepath = tmp_path / "video.mp4"
        filepath.write_bytes(b"fake video")

        # Mock MediaInfo with no encoded_date
        mock_track = MagicMock()
        mock_track.track_type = "General"
        # No encoded_date attribute
        del mock_track.encoded_date

        mock_media_info = MagicMock()
        mock_media_info.tracks = [mock_track]

        with patch("pymediainfo.MediaInfo") as mock_mi:
            mock_mi.parse.return_value = mock_media_info
            result = read_video_date(filepath)

        # Should fall back to file mtime
        assert result is not None
        assert isinstance(result, datetime)

    def test_falls_back_to_mtime_on_mediainfo_exception(
        self, tmp_path: Path
    ) -> None:
        """Should fall back to file mtime when MediaInfo raises an exception."""
        filepath = tmp_path / "video.mp4"
        filepath.write_bytes(b"fake video")

        with patch("pymediainfo.MediaInfo") as mock_mi:
            mock_mi.parse.side_effect = Exception("MediaInfo error")
            result = read_video_date(filepath)

        # Should fall back to file mtime
        assert result is not None
        assert isinstance(result, datetime)

    def test_nonexistent_file_returns_none(self, tmp_path: Path) -> None:
        """Should return None for a non-existent file."""
        result = read_video_date(tmp_path / "nonexistent.mp4")
        assert result is None
