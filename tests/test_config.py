"""Tests for pyimgsorter.config module."""

from __future__ import annotations

from pathlib import Path

import pytest

from pyimgsorter.config import (
    ConfigurationError,
    DEFAULT_DATE_FORMAT,
    DEFAULT_EXTENSIONS,
    NO_EXIF_STRATEGIES,
    SorterConfig,
    validate_config,
)


class TestSorterConfig:
    """Tests for the SorterConfig dataclass."""

    def test_valid_config_with_defaults(self, tmp_path: Path) -> None:
        """Config with only input_path should use all defaults."""
        config = SorterConfig(input_path=tmp_path)
        assert config.input_path == tmp_path
        assert config.output_path is None
        assert config.dry_run is False
        assert config.verbose is False
        assert config.quiet is False
        assert config.extensions == DEFAULT_EXTENSIONS
        assert config.date_format == DEFAULT_DATE_FORMAT
        assert config.no_exif_strategy == "skip"
        assert config.recursive is False

    def test_config_with_explicit_output_path(self, tmp_path: Path) -> None:
        """Config with explicit output path."""
        output = tmp_path / "output"
        output.mkdir()
        config = SorterConfig(input_path=tmp_path, output_path=output)
        assert config.output_path == output

    def test_effective_output_path_falls_back_to_input(self, tmp_path: Path) -> None:
        """effective_output_path should return input_path when output_path is None."""
        config = SorterConfig(input_path=tmp_path)
        assert config.effective_output_path == tmp_path

    def test_effective_output_path_returns_output_when_set(self, tmp_path: Path) -> None:
        """effective_output_path should return output_path when set."""
        output = tmp_path / "output"
        output.mkdir()
        config = SorterConfig(input_path=tmp_path, output_path=output)
        assert config.effective_output_path == output

    def test_default_extensions_include_common_formats(self) -> None:
        """Default extensions should include common image and video formats."""
        # Image formats
        assert ".jpg" in DEFAULT_EXTENSIONS
        assert ".jpeg" in DEFAULT_EXTENSIONS
        assert ".png" in DEFAULT_EXTENSIONS
        assert ".heic" in DEFAULT_EXTENSIONS
        assert ".webp" in DEFAULT_EXTENSIONS
        assert ".tiff" in DEFAULT_EXTENSIONS
        # Video formats
        assert ".mp4" in DEFAULT_EXTENSIONS
        assert ".mov" in DEFAULT_EXTENSIONS
        assert ".avi" in DEFAULT_EXTENSIONS
        assert ".mkv" in DEFAULT_EXTENSIONS
        assert ".3gp" in DEFAULT_EXTENSIONS

    def test_custom_extensions_override_defaults(self, tmp_path: Path) -> None:
        """Custom extensions should replace the defaults."""
        config = SorterConfig(input_path=tmp_path, extensions=(".jpg", ".png"))
        assert config.extensions == (".jpg", ".png")


class TestValidateConfig:
    """Tests for the validate_config function."""

    def test_valid_config_passes(self, tmp_path: Path) -> None:
        """Valid config should not raise."""
        config = SorterConfig(input_path=tmp_path)
        validate_config(config)  # Should not raise

    def test_rejects_nonexistent_input_path(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError for non-existent input path."""
        fake_path = tmp_path / "nonexistent"
        config = SorterConfig(input_path=fake_path)
        with pytest.raises(ConfigurationError, match="does not exist"):
            validate_config(config)

    def test_rejects_file_as_input_path(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError when input is a file, not a directory."""
        file_path = tmp_path / "file.txt"
        file_path.write_text("hello")
        config = SorterConfig(input_path=file_path)
        with pytest.raises(ConfigurationError, match="not a directory"):
            validate_config(config)

    def test_rejects_invalid_no_exif_strategy(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError for invalid no_exif_strategy."""
        config = SorterConfig(input_path=tmp_path, no_exif_strategy="invalid")
        with pytest.raises(ConfigurationError, match="Invalid no-exif strategy"):
            validate_config(config)

    def test_rejects_invalid_date_format(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError for invalid date_format."""
        config = SorterConfig(input_path=tmp_path, date_format="%Q")
        with pytest.raises(ConfigurationError, match="Invalid date format"):
            validate_config(config)

    def test_rejects_empty_extensions(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError for empty extensions tuple."""
        config = SorterConfig(input_path=tmp_path, extensions=())
        with pytest.raises(ConfigurationError, match="At least one file extension"):
            validate_config(config)

    def test_rejects_extension_without_dot(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError for extension without leading dot."""
        config = SorterConfig(input_path=tmp_path, extensions=("jpg",))
        with pytest.raises(ConfigurationError, match="must start with a dot"):
            validate_config(config)

    def test_rejects_verbose_and_quiet_together(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError when both verbose and quiet are True."""
        config = SorterConfig(input_path=tmp_path, verbose=True, quiet=True)
        with pytest.raises(ConfigurationError, match="Cannot use both"):
            validate_config(config)

    def test_valid_no_exif_strategies(self, tmp_path: Path) -> None:
        """All valid no_exif strategies should pass validation."""
        for strategy in NO_EXIF_STRATEGIES:
            config = SorterConfig(input_path=tmp_path, no_exif_strategy=strategy)
            validate_config(config)  # Should not raise

    def test_output_path_with_nonexistent_parent(self, tmp_path: Path) -> None:
        """Should raise ConfigurationError when output path parent doesn't exist."""
        output = tmp_path / "nonexistent" / "sub" / "output"
        config = SorterConfig(input_path=tmp_path, output_path=output)
        with pytest.raises(ConfigurationError, match="parent directory"):
            validate_config(config)
