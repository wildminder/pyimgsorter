"""Configuration dataclass and validation for PyImgSorter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal


class ConfigurationError(Exception):
    """Raised when the configuration is invalid."""


DEFAULT_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".heic", ".webp", ".tiff",
    ".mp4", ".mov", ".avi", ".mkv", ".3gp",
)

NO_EXIF_STRATEGIES = ("skip", "filename", "now")

DEFAULT_DATE_FORMAT = "%Y-%m-%d"


@dataclass
class SorterConfig:
    """Configuration for the image sorter.

    Attributes:
        input_path: Directory containing images to sort.
        output_path: Directory for sorted images. None means same as input_path.
        dry_run: If True, preview actions without moving files.
        verbose: Enable debug-level logging.
        quiet: Suppress all output except warnings and errors.
        extensions: Tuple of file extensions to process (lowercase, with dot).
        date_format: strftime format for date-based directory names.
        no_exif_strategy: How to handle files without EXIF date data.
        recursive: Scan subdirectories recursively.
    """

    input_path: Path
    output_path: Path | None = None
    dry_run: bool = False
    verbose: bool = False
    quiet: bool = False
    extensions: tuple[str, ...] = DEFAULT_EXTENSIONS
    date_format: str = DEFAULT_DATE_FORMAT
    no_exif_strategy: Literal["skip", "filename", "now"] = "skip"
    recursive: bool = False

    @property
    def effective_output_path(self) -> Path:
        """Return the output path, falling back to input_path if not set."""
        return self.output_path if self.output_path is not None else self.input_path


def validate_config(config: SorterConfig) -> None:
    """Validate a SorterConfig instance.

    Args:
        config: Configuration to validate.

    Raises:
        ConfigurationError: If any validation rule is violated.
    """
    # Input path must exist and be a directory
    if not config.input_path.exists():
        raise ConfigurationError(f"Input path does not exist: {config.input_path}")
    if not config.input_path.is_dir():
        raise ConfigurationError(f"Input path is not a directory: {config.input_path}")

    # Output path validation (if provided)
    if config.output_path is not None:
        parent = config.output_path.parent
        if not parent.exists() and parent != Path(""):
            raise ConfigurationError(
                f"Output path parent directory does not exist: {parent}"
            )

    # no_exif_strategy must be valid
    if config.no_exif_strategy not in NO_EXIF_STRATEGIES:
        raise ConfigurationError(
            f"Invalid no-exif strategy '{config.no_exif_strategy}'. "
            f"Must be one of: {', '.join(NO_EXIF_STRATEGIES)}"
        )

    # date_format must be a valid strftime format
    try:
        datetime.now().strftime(config.date_format)
    except (ValueError, TypeError) as exc:
        raise ConfigurationError(
            f"Invalid date format '{config.date_format}': {exc}"
        ) from exc

    # Extensions must be non-empty and start with dot
    if not config.extensions:
        raise ConfigurationError("At least one file extension must be specified")
    for ext in config.extensions:
        if not ext.startswith("."):
            raise ConfigurationError(
                f"Extension '{ext}' must start with a dot (e.g. '.jpg')"
            )

    # verbose and quiet are mutually exclusive
    if config.verbose and config.quiet:
        raise ConfigurationError("Cannot use both --verbose and --quiet")
