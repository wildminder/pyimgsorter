"""Tests for pyimgsorter.cli module."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from pyimgsorter.cli import build_parser, confirm_input_directory, main, parse_extensions


class TestBuildParser:
    """Tests for the build_parser function."""

    def test_input_argument_is_optional(self) -> None:
        """Parser should not require an INPUT argument (defaults to cwd)."""
        parser = build_parser()
        args = parser.parse_args([])
        assert args.input is None

    def test_parses_input_argument(self) -> None:
        """Should parse the INPUT positional argument."""
        parser = build_parser()
        args = parser.parse_args(["./photos"])
        assert args.input == Path("./photos")

    def test_parses_output_flag(self) -> None:
        """Should parse -o/--output flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "-o", "./sorted"])
        assert args.output == Path("./sorted")

    def test_output_defaults_to_none(self) -> None:
        """Output should default to None when not provided."""
        parser = build_parser()
        args = parser.parse_args(["./photos"])
        assert args.output is None

    def test_parses_dry_run_flag(self) -> None:
        """Should parse --dry-run flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "--dry-run"])
        assert args.dry_run is True

    def test_dry_run_defaults_to_false(self) -> None:
        """Dry-run should default to False."""
        parser = build_parser()
        args = parser.parse_args(["./photos"])
        assert args.dry_run is False

    def test_parses_verbose_flag(self) -> None:
        """Should parse -v/--verbose flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "-v"])
        assert args.verbose is True

    def test_parses_quiet_flag(self) -> None:
        """Should parse -q/--quiet flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "-q"])
        assert args.quiet is True

    def test_parses_extensions_flag(self) -> None:
        """Should parse --extensions flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "--extensions", ".jpg,.png"])
        assert args.extensions == ".jpg,.png"

    def test_parses_date_format_flag(self) -> None:
        """Should parse --date-format flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "--date-format", "%Y/%m"])
        assert args.date_format == "%Y/%m"

    def test_date_format_defaults_to_yyyy_mm_dd(self) -> None:
        """Date format should default to %Y-%m-%d."""
        parser = build_parser()
        args = parser.parse_args(["./photos"])
        assert args.date_format == "%Y-%m-%d"

    def test_parses_no_exif_flag(self) -> None:
        """Should parse --no-exif flag with valid choices."""
        parser = build_parser()
        for strategy in ("skip", "filename", "now"):
            args = parser.parse_args(["./photos", "--no-exif", strategy])
            assert args.no_exif == strategy

    def test_no_exif_defaults_to_skip(self) -> None:
        """--no-exif should default to 'skip'."""
        parser = build_parser()
        args = parser.parse_args(["./photos"])
        assert args.no_exif == "skip"

    def test_invalid_no_exif_exits(self) -> None:
        """Invalid --no-exif value should cause SystemExit."""
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["./photos", "--no-exif", "invalid"])

    def test_parses_recursive_flag(self) -> None:
        """Should parse --recursive / -r flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "--recursive"])
        assert args.recursive is True

    def test_recursive_short_flag(self) -> None:
        """Should parse -r short flag."""
        parser = build_parser()
        args = parser.parse_args(["./photos", "-r"])
        assert args.recursive is True

    def test_recursive_defaults_to_false(self) -> None:
        """--recursive should default to False (non-recursive by default)."""
        parser = build_parser()
        args = parser.parse_args(["./photos"])
        assert args.recursive is False


class TestParseExtensions:
    """Tests for the parse_extensions function."""

    def test_none_returns_none(self) -> None:
        """None input should return None."""
        assert parse_extensions(None) is None

    def test_single_extension(self) -> None:
        """Should parse a single extension."""
        assert parse_extensions(".jpg") == (".jpg",)

    def test_comma_separated_extensions(self) -> None:
        """Should parse comma-separated extensions."""
        result = parse_extensions(".jpg,.png,.heic")
        assert result == (".jpg", ".png", ".heic")

    def test_adds_dot_if_missing(self) -> None:
        """Should add a leading dot if missing."""
        result = parse_extensions("jpg,png")
        assert result == (".jpg", ".png")

    def test_normalizes_to_lowercase(self) -> None:
        """Should normalize extensions to lowercase."""
        result = parse_extensions(".JPG,.PNG")
        assert result == (".jpg", ".png")

    def test_strips_whitespace(self) -> None:
        """Should strip whitespace around extensions."""
        result = parse_extensions(" .jpg , .png ")
        assert result == (".jpg", ".png")

    def test_empty_string_returns_none(self) -> None:
        """Empty string should return None."""
        assert parse_extensions("") is None

    def test_only_whitespace_returns_none(self) -> None:
        """Whitespace-only string should return None."""
        assert parse_extensions("  ,  ") is None


class TestConfirmInputDirectory:
    """Tests for the confirm_input_directory function."""

    def test_user_confirms_with_y(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return True when user types 'y'."""
        monkeypatch.setattr("builtins.input", lambda _: "y")
        assert confirm_input_directory(tmp_path) is True

    def test_user_confirms_with_yes(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return True when user types 'yes'."""
        monkeypatch.setattr("builtins.input", lambda _: "yes")
        assert confirm_input_directory(tmp_path) is True

    def test_user_denies_with_n(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return False when user types 'n'."""
        monkeypatch.setattr("builtins.input", lambda _: "n")
        assert confirm_input_directory(tmp_path) is False

    def test_user_denies_with_empty(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return False when user presses Enter (empty)."""
        monkeypatch.setattr("builtins.input", lambda _: "")
        assert confirm_input_directory(tmp_path) is False

    def test_user_denies_with_random_text(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return False for any input other than y/yes."""
        monkeypatch.setattr("builtins.input", lambda _: "maybe")
        assert confirm_input_directory(tmp_path) is False

    def test_eof_returns_false(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return False on EOFError (piped input with no data)."""
        monkeypatch.setattr("builtins.input", lambda _: (_ for _ in ()).throw(EOFError))
        assert confirm_input_directory(tmp_path) is False

    def test_keyboard_interrupt_returns_false(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should return False on KeyboardInterrupt."""
        monkeypatch.setattr("builtins.input", lambda _: (_ for _ in ()).throw(KeyboardInterrupt))
        assert confirm_input_directory(tmp_path) is False


class TestMain:
    """Tests for the main function."""

    def test_nonexistent_directory_returns_1(self, tmp_path: Path) -> None:
        """Should return exit code 1 for non-existent input directory."""
        fake_dir = tmp_path / "nonexistent"
        exit_code = main([str(fake_dir)])
        assert exit_code == 1

    def test_empty_directory_returns_0(self, tmp_path: Path) -> None:
        """Should return 0 for an empty directory (no images found)."""
        exit_code = main([str(tmp_path)])
        assert exit_code == 0

    def test_dry_run_does_not_modify_filesystem(self, tmp_path: Path) -> None:
        """Dry run should not create any directories or move files."""
        from tests.conftest import _create_jpeg_with_exif

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        exit_code = main([str(input_dir), "--dry-run"])
        assert exit_code == 0
        # Original file should still exist
        assert (input_dir / "photo.jpg").exists()
        # No date directory should have been created
        assert not (input_dir / "2024-03-15").exists()

    def test_successful_run_returns_0(self, tmp_path: Path) -> None:
        """Should return 0 on successful run."""
        from tests.conftest import _create_jpeg_with_exif

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        exit_code = main([str(input_dir)])
        assert exit_code == 0

    def test_verbose_and_quiet_returns_1(self, tmp_path: Path) -> None:
        """Should return 1 when both --verbose and --quiet are used."""
        exit_code = main([str(tmp_path), "-v", "-q"])
        assert exit_code == 1

    def test_with_output_flag(self, tmp_path: Path) -> None:
        """Should sort files to the specified output directory."""
        from tests.conftest import _create_jpeg_with_exif

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        exit_code = main([str(input_dir), "-o", str(output_dir)])
        assert exit_code == 0
        # Date directory should be in output_dir
        assert (output_dir / "2024-03-15").is_dir()

    def test_no_input_uses_cwd_with_confirmation(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When no input given, should use cwd after user confirms."""
        from tests.conftest import _create_jpeg_with_exif

        input_dir = tmp_path / "cwd_sim"
        input_dir.mkdir()
        _create_jpeg_with_exif(input_dir / "photo.jpg", "2024:03:15 14:30:00")

        # Simulate user confirming
        monkeypatch.setattr("builtins.input", lambda _: "y")
        monkeypatch.chdir(input_dir)

        exit_code = main([])
        assert exit_code == 0

    def test_no_input_user_denies_returns_1(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When no input given and user denies, should return 1."""
        monkeypatch.setattr("builtins.input", lambda _: "n")
        monkeypatch.chdir(tmp_path)

        exit_code = main([])
        assert exit_code == 1

    def test_recursive_flag_scans_subdirectories(self, tmp_path: Path) -> None:
        """--recursive flag should enable scanning subdirectories."""
        from tests.conftest import _create_jpeg_with_exif

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        subdir = input_dir / "subdir"
        subdir.mkdir()
        _create_jpeg_with_exif(subdir / "nested.jpg", "2024:03:15 14:30:00")

        # Without --recursive: nested file not found
        exit_code = main([str(input_dir)])
        assert exit_code == 0  # No files found at top level

        # With --recursive: nested file is found and moved
        # Re-create the file since it wasn't moved before
        _create_jpeg_with_exif(subdir / "nested.jpg", "2024:03:15 14:30:00")
        exit_code = main([str(input_dir), "--recursive"])
        assert exit_code == 0
