"""Shared test fixtures for PyImgSorter."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from pyimgsorter.config import SorterConfig


def _create_jpeg(path: Path, size: tuple[int, int] = (10, 10)) -> Path:
    """Create a minimal JPEG file at the given path."""
    img = Image.new("RGB", size, color="red")
    img.save(str(path), "JPEG")
    return path


def _create_jpeg_with_exif(
    path: Path,
    date_original: str = "2024:03:15 14:30:00",
    size: tuple[int, int] = (10, 10),
) -> Path:
    """Create a JPEG file with EXIF DateTimeOriginal tag.

    Requires piexif (dev dependency) to inject EXIF data.

    Args:
        path: Destination file path.
        date_original: EXIF-format date string (YYYY:MM:DD HH:MM:SS).
        size: Image dimensions.

    Returns:
        Path to the created JPEG file.
    """
    import piexif

    img = Image.new("RGB", size, color="blue")
    exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}
    exif_dict["Exif"][piexif.ExifIFD.DateTimeOriginal] = date_original
    exif_bytes = piexif.dump(exif_dict)
    img.save(str(path), "JPEG", exif=exif_bytes)
    return path


def _create_jpeg_with_exif_datetime(
    path: Path,
    date_time: str = "2024:06:20 09:00:00",
    size: tuple[int, int] = (10, 10),
) -> Path:
    """Create a JPEG file with EXIF DateTime tag (but not DateTimeOriginal).

    Args:
        path: Destination file path.
        date_time: EXIF-format date string (YYYY:MM:DD HH:MM:SS).
        size: Image dimensions.

    Returns:
        Path to the created JPEG file.
    """
    import piexif

    img = Image.new("RGB", size, color="green")
    exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}
    exif_dict["0th"][piexif.ImageIFD.DateTime] = date_time
    exif_bytes = piexif.dump(exif_dict)
    img.save(str(path), "JPEG", exif=exif_bytes)
    return path


@pytest.fixture
def tmp_image_dir(tmp_path: Path) -> Path:
    """Create a temporary directory with various test image files.

    Structure:
        tmp_path/
        ├── photo1.jpg          (with EXIF DateTimeOriginal: 2024:03:15)
        ├── photo2.jpg          (with EXIF DateTimeOriginal: 2024:06:20)
        ├── no_exif.jpg         (no EXIF data)
        ├── 20240101_120000.jpg (no EXIF, date in filename)
        ├── document.txt        (not an image)
        └── subdir/
            └── nested.jpg      (with EXIF DateTimeOriginal: 2024:09:01)
    """
    _create_jpeg_with_exif(tmp_path / "photo1.jpg", "2024:03:15 14:30:00")
    _create_jpeg_with_exif(tmp_path / "photo2.jpg", "2024:06:20 09:00:00")
    _create_jpeg(tmp_path / "no_exif.jpg")
    _create_jpeg(tmp_path / "20240101_120000.jpg")

    # Non-image file
    (tmp_path / "document.txt").write_text("not an image")

    # Subdirectory with nested image
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    _create_jpeg_with_exif(subdir / "nested.jpg", "2024:09:01 08:00:00")

    return tmp_path


@pytest.fixture
def jpg_with_exif(tmp_path: Path) -> Path:
    """Create a single JPEG with EXIF DateTimeOriginal."""
    return _create_jpeg_with_exif(tmp_path / "with_exif.jpg", "2024:03:15 14:30:00")


@pytest.fixture
def jpg_without_exif(tmp_path: Path) -> Path:
    """Create a single JPEG without EXIF data."""
    return _create_jpeg(tmp_path / "no_exif.jpg")


@pytest.fixture
def jpg_with_filename_date(tmp_path: Path) -> Path:
    """Create a JPEG named with a date pattern but no EXIF data.

    Re-creates the image from pixel data to strip any EXIF metadata.
    """
    path = tmp_path / "20240101_120000.jpg"
    _create_jpeg(path)
    # Strip any EXIF by re-saving without exif
    from PIL import Image as PILImage

    img = PILImage.open(str(path))
    img_no_exif = PILImage.new(img.mode, img.size)
    img_no_exif.save(str(path), "JPEG")
    return path


@pytest.fixture
def jpg_with_exif_datetime_only(tmp_path: Path) -> Path:
    """Create a JPEG with EXIF DateTime but not DateTimeOriginal."""
    return _create_jpeg_with_exif_datetime(tmp_path / "datetime_only.jpg", "2024:06:20 09:00:00")


@pytest.fixture
def corrupted_jpg(tmp_path: Path) -> Path:
    """Create a file with .jpg extension but invalid content."""
    path = tmp_path / "corrupted.jpg"
    path.write_bytes(b"this is not a jpeg")
    return path


@pytest.fixture
def sample_config(tmp_image_dir: Path) -> SorterConfig:
    """Create a SorterConfig pointing to the tmp_image_dir."""
    return SorterConfig(input_path=tmp_image_dir)
