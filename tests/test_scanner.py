"""Tests for pyimgsorter.scanner module."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from pyimgsorter.scanner import is_image_file, scan_images


def _create_jpeg(path: Path) -> Path:
    """Create a minimal JPEG file."""
    img = Image.new("RGB", (10, 10), color="red")
    img.save(str(path), "JPEG")
    return path


class TestIsImageFile:
    """Tests for the is_image_file function."""

    def test_jpg_extension_matches(self, tmp_path: Path) -> None:
        """Lowercase .jpg should match."""
        filepath = tmp_path / "photo.jpg"
        filepath.write_bytes(b"fake")
        assert is_image_file(filepath, (".jpg",)) is True

    def test_uppercase_jpg_extension_matches(self, tmp_path: Path) -> None:
        """Uppercase .JPG should match (case-insensitive)."""
        filepath = tmp_path / "photo.JPG"
        filepath.write_bytes(b"fake")
        assert is_image_file(filepath, (".jpg",)) is True

    def test_mixed_case_extension_matches(self, tmp_path: Path) -> None:
        """Mixed case .JpG should match (case-insensitive)."""
        filepath = tmp_path / "photo.JpG"
        filepath.write_bytes(b"fake")
        assert is_image_file(filepath, (".jpg",)) is True

    def test_non_matching_extension(self, tmp_path: Path) -> None:
        """Non-matching extension should not match."""
        filepath = tmp_path / "document.txt"
        filepath.write_bytes(b"fake")
        assert is_image_file(filepath, (".jpg",)) is False

    def test_no_extension(self, tmp_path: Path) -> None:
        """File without extension should not match."""
        filepath = tmp_path / "README"
        filepath.write_bytes(b"fake")
        assert is_image_file(filepath, (".jpg",)) is False

    def test_multiple_extensions(self, tmp_path: Path) -> None:
        """Should match any extension in the tuple."""
        for ext, expected in [(".jpg", True), (".png", True), (".txt", False)]:
            filepath = tmp_path / f"file{ext}"
            filepath.write_bytes(b"fake")
            assert is_image_file(filepath, (".jpg", ".png")) is expected


class TestScanImages:
    """Tests for the scan_images function."""

    def test_finds_jpg_files_in_flat_directory(self, tmp_path: Path) -> None:
        """Should find .jpg files in a flat directory."""
        _create_jpeg(tmp_path / "photo1.jpg")
        _create_jpeg(tmp_path / "photo2.jpg")
        (tmp_path / "notes.txt").write_text("not an image")

        result = scan_images(tmp_path, (".jpg",))
        assert len(result) == 2
        assert all(p.suffix.lower() == ".jpg" for p in result)

    def test_finds_uppercase_extension_files(self, tmp_path: Path) -> None:
        """Should find files with uppercase .JPG extension."""
        _create_jpeg(tmp_path / "photo.JPG")
        result = scan_images(tmp_path, (".jpg",))
        assert len(result) == 1

    def test_excludes_non_image_files(self, tmp_path: Path) -> None:
        """Should not include .txt, .pdf, etc."""
        (tmp_path / "document.txt").write_text("text")
        (tmp_path / "report.pdf").write_bytes(b"fake pdf")
        result = scan_images(tmp_path, (".jpg",))
        assert len(result) == 0

    def test_recursive_scan_finds_nested_files(self, tmp_path: Path) -> None:
        """Recursive scan should find files in subdirectories."""
        _create_jpeg(tmp_path / "photo.jpg")
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        _create_jpeg(subdir / "nested.jpg")

        result = scan_images(tmp_path, (".jpg",), recursive=True)
        assert len(result) == 2

    def test_non_recursive_scan_skips_subdirectories(self, tmp_path: Path) -> None:
        """Non-recursive scan should only find files in the top-level directory."""
        _create_jpeg(tmp_path / "photo.jpg")
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        _create_jpeg(subdir / "nested.jpg")

        result = scan_images(tmp_path, (".jpg",), recursive=False)
        assert len(result) == 1
        assert result[0].name == "photo.jpg"

    def test_empty_directory_returns_empty_list(self, tmp_path: Path) -> None:
        """Empty directory should return an empty list."""
        result = scan_images(tmp_path, (".jpg",))
        assert result == []

    def test_directory_with_only_subdirs_returns_empty(self, tmp_path: Path) -> None:
        """Directory with only subdirectories (no image files) should return empty."""
        (tmp_path / "subdir").mkdir()
        result = scan_images(tmp_path, (".jpg",), recursive=False)
        assert result == []

    def test_nonexistent_directory_returns_empty(self, tmp_path: Path) -> None:
        """Non-existent directory should return empty list."""
        fake = tmp_path / "nonexistent"
        result = scan_images(fake, (".jpg",))
        assert result == []

    def test_results_are_sorted(self, tmp_path: Path) -> None:
        """Results should be sorted by path."""
        _create_jpeg(tmp_path / "c_photo.jpg")
        _create_jpeg(tmp_path / "a_photo.jpg")
        _create_jpeg(tmp_path / "b_photo.jpg")

        result = scan_images(tmp_path, (".jpg",))
        names = [p.name for p in result]
        assert names == sorted(names)

    def test_multiple_extensions(self, tmp_path: Path) -> None:
        """Should find files matching any of the specified extensions."""
        _create_jpeg(tmp_path / "photo.jpg")
        # Create a fake .png (just an empty file with .png extension)
        (tmp_path / "image.png").write_bytes(b"fake png")

        result = scan_images(tmp_path, (".jpg", ".png"))
        assert len(result) == 2
