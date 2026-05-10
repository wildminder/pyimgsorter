"""Command-line interface for PyImgSorter."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from pyimgsorter import __version__
from pyimgsorter.config import ConfigurationError, SorterConfig, validate_config
from pyimgsorter.logger import setup_logger
from pyimgsorter.organizer import organize_files
from pyimgsorter.progress import ProgressBar, set_active_progress
from pyimgsorter.scanner import scan_images


def build_parser() -> argparse.ArgumentParser:
    """Build and return the argument parser.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="pyimgsorter",
        description="Sort images into date-based folders using EXIF metadata.",
        epilog="Examples:\n"
        "  pyimgsorter                  # Sort images in current directory\n"
        "  pyimgsorter ./photos         # Sort images in ./photos\n"
        "  pyimgsorter ./photos -o ./sorted\n"
        "  pyimgsorter ./photos --dry-run\n"
        "  pyimgsorter ./photos --recursive --no-exif filename\n"
        "  pyimgsorter ./photos --date-format %%Y/%%m\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=None,
        help="Path to the directory containing images to sort. "
        "Defaults to the current working directory (with confirmation prompt).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Path to the output directory for sorted images. "
        "Defaults to the input directory (sorts in-place).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Preview actions without moving any files.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        default=False,
        help="Enable verbose (debug-level) output.",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        default=False,
        help="Suppress all output except warnings and errors.",
    )
    parser.add_argument(
        "--extensions",
        type=str,
        default=None,
        help="Comma-separated list of file extensions to process "
        '(e.g. ".jpg,.png"). Defaults to common image formats.',
    )
    parser.add_argument(
        "--date-format",
        type=str,
        default="%Y-%m-%d",
        help="strftime format for date-based directory names (default: %%Y-%%m-%%d).",
    )
    parser.add_argument(
        "--no-exif",
        type=str,
        choices=["skip", "filename", "now"],
        default="skip",
        help="Strategy for files without EXIF date data "
        "(default: skip). 'filename' tries to parse date from "
        "the filename. 'now' uses the current date.",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        default=False,
        help="Scan subdirectories recursively. Default is top-level only.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    return parser


def parse_extensions(ext_string: str | None) -> tuple[str, ...] | None:
    """Parse a comma-separated extensions string into a tuple.

    Args:
        ext_string: Comma-separated extensions (e.g. ".jpg,.png") or None.

    Returns:
        Tuple of normalized extensions, or None if input is None.
    """
    if ext_string is None:
        return None

    extensions = []
    for ext in ext_string.split(","):
        ext = ext.strip()
        if ext:
            if not ext.startswith("."):
                ext = "." + ext
            extensions.append(ext.lower())

    return tuple(extensions) if extensions else None


def confirm_input_directory(input_path: Path) -> bool:
    """Ask the user to confirm when using the current working directory.

    Args:
        input_path: The resolved input directory path.

    Returns:
        True if the user confirms, False otherwise.
    """
    print(f"No input directory specified. Using current directory:\n  {input_path}")
    try:
        response = input("Continue? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False

    return response in ("y", "yes")


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the CLI.

    Args:
        argv: Command-line arguments. Defaults to sys.argv[1:].

    Returns:
        Exit code: 0 for success, 1 for configuration error, 2 for runtime error.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    # Resolve input path: default to cwd if not provided
    input_path = args.input
    if input_path is None:
        input_path = Path.cwd()
        if not confirm_input_directory(input_path):
            print("Aborted.", file=sys.stderr)
            return 1

    # Parse extensions
    extensions = parse_extensions(args.extensions)

    # Build configuration
    try:
        config = SorterConfig(
            input_path=input_path,
            output_path=args.output,
            dry_run=args.dry_run,
            verbose=args.verbose,
            quiet=args.quiet,
            extensions=extensions if extensions is not None else SorterConfig.__dataclass_fields__["extensions"].default,
            date_format=args.date_format,
            no_exif_strategy=args.no_exif,
            recursive=args.recursive,
        )
        validate_config(config)
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    # Setup logger
    log = setup_logger(verbose=config.verbose, quiet=config.quiet)

    #log.info("PyImgSorter v%s", __version__)
    log.info("Input:  %s", config.input_path)
    log.info("Output: %s", config.effective_output_path)
    log.info("Scan:   %s", "recursive" if config.recursive else "top-level only")
    if config.dry_run:
        log.info("Mode:   DRY RUN (no files will be moved)")

    # Scan for images
    time_start = time.time()
    files = scan_images(
        directory=config.input_path,
        extensions=config.extensions,
        recursive=config.recursive,
    )

    if not files:
        log.info("No image files found in %s", config.input_path)
        return 0

    log.info("Found %d image file(s)", len(files))

    # Create progress bar (disabled in quiet mode)
    progress = None
    if not config.quiet:
        progress = ProgressBar(
            total=len(files),
            color=sys.stderr.isatty(),
            stream=sys.stderr,
        )
        set_active_progress(progress)

    # Organize files
    result = organize_files(files, config, progress=progress)

    # Unregister progress bar so subsequent log messages are clean
    set_active_progress(None)

    time_end = time.time()
    elapsed = time_end - time_start

    # Print summary
    print(f"\nSummary:")
    print(f"  Moved:   {len(result.moved)}")
    print(f"  Skipped: {len(result.skipped)}")
    print(f"  Errors:  {len(result.errors)}")
    print(f"  Time:    {elapsed:.2f}s")

    if result.errors:
        print("\nErrors:", file=sys.stderr)
        for filepath, error_msg in result.errors:
            print(f"  {filepath}: {error_msg}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
