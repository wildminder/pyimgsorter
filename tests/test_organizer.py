"""Tests for pyimgsorter.organizer module."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image

from pyimgsorter.config import SorterConfig
from pyimgsorter.organizer import (
    OrganizeResult,
    organize_files,
    parse_date_from_filename,
    resolve_collision,
    resolve_date,
)


def _create_jpeg(path: Path) -> Path:
    """Create a minimal JPEG file."""
    img = Image.new("RGB", (10, 10), color="red")
    img.save(str(path), "JPEG")
    return path


def _create_jpeg_with_exif(path: Path, date_original: str = "2024:03:15 14:30:00") -> Path:
    """Create a JPEG with EXIF DateTimeOriginal."""
    import piexif

    img = Image.new("RGB", (10, 10), color="blue")
    exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}
    exif_dict["Exif"][piexif.ExifIFD.DateTimeOriginal] = date_original
    exif_bytes = piexif.dump(exif_dict)
    img.save(str(path), "JPEG", exif=exif_bytes)
    return path


class TestParseDateFromFilename:
    """Tests for the parse_date_from_filename function."""

    def test_yyyymmdd_underscore_format(self) -> None:
        """Should parse YYYYMMDD_HHMMSS format."""
        result = parse_date_from_filename("20240315_143000.jpg")
        assert result == datetime(2024, 3, 15)

    def test_yyyy_mm_dd_format(self) -> None:
        """Should parse YYYY-MM-DD format."""
        result = parse_date_from_filename("2024-03-15_photo.jpg")
        assert result == datetime(2024, 3, 15)

    def test_yyyy_dot_mm_dot_dd_format(self) -> None:
        """Should parse YYYY.MM.DD format."""
        result = parse_date_from_filename("2024.03.15_photo.jpg")
        assert result == datetime(2024, 3, 15)

    def test_yyyy_underscore_mm_underscore_dd_format(self) -> None:
        """Should parse YYYY_MM_DD format."""
        result = parse_date_from_filename("2024_03_15_photo.jpg")
        assert result == datetime(2024, 3, 15)

    def test_yyyymmdd_dot_extension(self) -> None:
        """Should parse YYYYMMDD.jpg format."""
        result = parse_date_from_filename("20240315.jpg")
        assert result == datetime(2024, 3, 15)

    def test_no_date_in_filename_returns_none(self) -> None:
        """Should return None when no date pattern is found."""
        result = parse_date_from_filename("IMG_001.jpg")
        assert result is None

    def test_invalid_date_in_pattern_returns_none(self) -> None:
        """Should return None for an impossible date like month 99."""
        result = parse_date_from_filename("20249915_143000.jpg")
        assert result is None


class TestResolveDate:
    """Tests for the resolve_date function."""

    def test_with_exif_date_returns_formatted_string(self, jpg_with_exif: Path) -> None:
        """Should return formatted date string when EXIF date is present."""
        result = resolve_date(jpg_with_exif, "skip", "%Y-%m-%d")
        assert result == "2024-03-15"

    def test_no_exif_skip_strategy_returns_none(self, jpg_without_exif: Path) -> None:
        """Should return None when no EXIF and strategy is 'skip'."""
        result = resolve_date(jpg_without_exif, "skip", "%Y-%m-%d")
        assert result is None

    def test_no_exif_now_strategy_returns_todays_date(self, jpg_without_exif: Path) -> None:
        """Should return today's date when no EXIF and strategy is 'now'."""
        result = resolve_date(jpg_without_exif, "now", "%Y-%m-%d")
        assert result == datetime.now().strftime("%Y-%m-%d")

    def test_no_exif_filename_strategy_parses_filename(
        self, jpg_with_filename_date: Path
    ) -> None:
        """Should parse date from filename when no EXIF and strategy is 'filename'."""
        result = resolve_date(jpg_with_filename_date, "filename", "%Y-%m-%d")
        assert result == "2024-01-01"

    def test_no_exif_filename_strategy_no_date_returns_none(
        self, jpg_without_exif: Path
    ) -> None:
        """Should return None when no EXIF, no date in filename, and strategy is 'filename'."""
        result = resolve_date(jpg_without_exif, "filename", "%Y-%m-%d")
        assert result is None

    def test_custom_date_format(self, jpg_with_exif: Path) -> None:
        """Should use the custom date format."""
        result = resolve_date(jpg_with_exif, "skip", "%Y/%m")
        assert result == "2024/03"


class TestResolveCollision:
    """Tests for the resolve_collision function."""

    def test_no_collision_returns_original_path(self, tmp_path: Path) -> None:
        """Should return the original path when no collision exists."""
        dest = tmp_path / "photo.jpg"
        result = resolve_collision(dest)
        assert result == dest

    def test_one_collision_appends_1(self, tmp_path: Path) -> None:
        """Should append _1 when one collision exists."""
        dest = tmp_path / "photo.jpg"
        dest.write_bytes(b"existing")
        result = resolve_collision(dest)
        assert result == tmp_path / "photo_1.jpg"

    def test_multiple_collisions_increment(self, tmp_path: Path) -> None:
        """Should increment suffix for multiple collisions."""
        dest = tmp_path / "photo.jpg"
        dest.write_bytes(b"existing")
        (tmp_path / "photo_1.jpg").write_bytes(b"existing")
        (tmp_path / "photo_2.jpg").write_bytes(b"existing")
        result = resolve_collision(dest)
        assert result == tmp_path / "photo_3.jpg"


class TestOrganizeFiles:
    """Tests for the organize_files function."""

    def test_moves_files_to_date_directories(self, tmp_path: Path) -> None:
        """Should move files into date-based subdirectories."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        config = SorterConfig(input_path=input_dir)
        files = [input_dir / "photo.jpg"]
        result = organize_files(files, config)

        assert len(result.moved) == 1
        dest = result.moved[0][1]
        assert dest.parent.name == "2024-03-15"
        assert dest.exists()

    def test_dry_run_does_not_move_files(self, tmp_path: Path) -> None:
        """Dry run should not move any files."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        config = SorterConfig(input_path=input_dir, dry_run=True)
        files = [input_dir / "photo.jpg"]
        result = organize_files(files, config)

        assert len(result.moved) == 1
        # Original file should still exist in the original location
        assert (input_dir / "photo.jpg").exists()
        # Date directory should NOT have been created
        assert not (input_dir / "2024-03-15").exists()

    def test_skips_files_with_no_date_when_strategy_is_skip(self, tmp_path: Path) -> None:
        """Should skip files when no date found and strategy is 'skip'."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg(input_dir / "no_exif.jpg")

        config = SorterConfig(input_path=input_dir, no_exif_strategy="skip")
        files = [input_dir / "no_exif.jpg"]
        result = organize_files(files, config)

        assert len(result.skipped) == 1
        assert result.skipped[0][1] == "No date found"

    def test_creates_output_directories(self, tmp_path: Path) -> None:
        """Should create date directories as needed."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        config = SorterConfig(input_path=input_dir)
        files = [input_dir / "photo.jpg"]
        result = organize_files(files, config)

        assert (input_dir / "2024-03-15").is_dir()

    def test_handles_filename_collisions(self, tmp_path: Path) -> None:
        """Should handle filename collisions with incrementing suffix."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")
        # Pre-create the destination to cause a collision
        dest_dir = input_dir / "2024-03-15"
        dest_dir.mkdir()
        (dest_dir / "photo.jpg").write_bytes(b"existing")

        config = SorterConfig(input_path=input_dir)
        files = [input_dir / "photo.jpg"]
        result = organize_files(files, config)

        assert len(result.moved) == 1
        assert result.moved[0][1].name == "photo_1.jpg"

    def test_collects_errors_without_stopping(self, tmp_path: Path) -> None:
        """Should collect errors and continue processing other files."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "good.jpg", "2024:03:15 14:30:00")
        # Create a file that will cause an error (unreadable)
        bad_file = input_dir / "bad.jpg"
        bad_file.write_bytes(b"not a jpeg")

        config = SorterConfig(input_path=input_dir, no_exif_strategy="skip")
        files = [bad_file, input_dir / "good.jpg"]
        result = organize_files(files, config)

        # bad.jpg should be skipped (no EXIF date, strategy is skip)
        # good.jpg should be moved
        assert len(result.moved) == 1

    def test_output_path_none_uses_input_path(self, tmp_path: Path) -> None:
        """When output_path is None, files should be sorted into the input directory."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        config = SorterConfig(input_path=input_dir, output_path=None)
        files = [input_dir / "photo.jpg"]
        result = organize_files(files, config)

        assert len(result.moved) == 1
        # Date directory should be inside input_dir
        assert result.moved[0][1].parent.parent == input_dir

    def test_explicit_output_path(self, tmp_path: Path) -> None:
        """When output_path is set, files should be sorted into that directory."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        config = SorterConfig(input_path=input_dir, output_path=output_dir)
        files = [input_dir / "photo.jpg"]
        result = organize_files(files, config)

        assert len(result.moved) == 1
        # Date directory should be inside output_dir
        assert result.moved[0][1].parent.parent == output_dir

    def test_multiple_files_different_dates(self, tmp_path: Path) -> None:
        """Should sort files into different date directories."""
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo1.jpg", "2024:03:15 14:30:00")
        _create_jpeg_with_exif(input_dir / "photo2.jpg", "2024:06:20 09:00:00")

        config = SorterConfig(input_path=input_dir)
        files = [input_dir / "photo1.jpg", input_dir / "photo2.jpg"]
        result = organize_files(files, config)

        assert len(result.moved) == 2
        dates = {r[1].parent.name for r in result.moved}
        assert dates == {"2024-03-15", "2024-06-20"}
