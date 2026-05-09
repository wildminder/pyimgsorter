# PyImgSorter

Sort images and videos into date-based folders using EXIF/metadata dates.

## Installation

```bash
pip install .
```

For development:

```bash
pip install -e ".[dev]"
```

## Usage

### Basic — sort images in-place

```bash
pyimgsorter ./photos
```

This scans `./photos` for image files and moves them into date-based subdirectories (e.g. `./photos/2024-03-15/photo.jpg`).

### Sort to a different output directory

```bash
pyimgsorter ./photos -o ./sorted
```

### Preview without moving files

```bash
pyimgsorter ./photos --dry-run
```

### Handle files without EXIF data

```bash
# Skip files without EXIF (default)
pyimgsorter ./photos --no-exif skip

# Try to parse date from filename (e.g. 20240315_143000.jpg)
pyimgsorter ./photos --no-exif filename

# Use current date for files without EXIF
pyimgsorter ./photos --no-exif now
```

### Custom date format for directories

```bash
# Year/Month structure: ./photos/2024/03/photo.jpg
pyimgsorter ./photos --date-format "%Y/%m"

# Year-Month structure: ./photos/2024-03/photo.jpg
pyimgsorter ./photos --date-format "%Y-%m"
```

### Scan subdirectories recursively

```bash
pyimgsorter ./photos --recursive
```

### Custom file extensions

```bash
pyimgsorter ./photos --extensions ".jpg,.png,.heic"
```

### Verbose output

```bash
pyimgsorter ./photos -v
```

## CLI Reference

| Flag | Description | Default |
|------|-------------|---------|
| `INPUT` | Input directory (optional, defaults to cwd) | Current directory |
| `-o`, `--output` | Output directory | Same as input |
| `--dry-run` | Preview without moving files | `False` |
| `-v`, `--verbose` | Debug-level output | `False` |
| `-q`, `--quiet` | Suppress info output | `False` |
| `--extensions` | Comma-separated file extensions | `.jpg,.jpeg,.png,.heic,.webp,.tiff,.mp4,.mov,.avi,.mkv,.3gp` |
| `--date-format` | strftime format for directory names | `%Y-%m-%d` |
| `--no-exif` | Strategy for no-EXIF files: `skip`, `filename`, `now` | `skip` |
| `-r`, `--recursive` | Scan subdirectories recursively | `False` (top-level only) |
| `--version` | Print version | — |

## Running Tests

```bash
pytest
```

## License

MIT
