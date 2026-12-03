"""Output path validation and filename extension correction."""

import os
import tempfile

# --- Constants ---

EXTENSION_MAP = {
    "csv": ".csv",
    "json": ".json",
    "sqlite": ".db",
}

# --- Path validation ---


def validate_output_path(filename: str) -> None:
    """
    Validates that the output path is within a set of safe base directories
    to prevent path traversal attacks.

    Safe directories: current working directory, user's home directory,
    and the system's temporary directory.
    """
    file_path = os.path.realpath(filename)

    safe_dirs = [
        os.path.realpath(os.getcwd()),
        os.path.realpath(os.path.expanduser("~")),
        os.path.realpath(tempfile.gettempdir()),
    ]

    for base in safe_dirs:
        try:
            if os.path.commonpath([base, file_path]) == base:
                return
        except ValueError:
            # On Windows, commonpath raises ValueError if paths are on different drives.
            continue

    raise ValueError(
        f"Path traversal attempt detected. Output path '{filename}' is outside "
        "allowed directories (current working directory, home, or temp)."
    )


def ensure_parent_dir(path: str) -> None:
    """Ensure the parent directory of ``path`` exists, creating it if needed."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def prepare_output_path(filename: str) -> None:
    """Validate ``filename`` and ensure its parent directory exists.

    Combines :func:`validate_output_path` and :func:`ensure_parent_dir` into
    a single call so formatters don't repeat the two-step preamble.
    """
    validate_output_path(filename)
    ensure_parent_dir(filename)


def correct_ext(filename: str, format: str) -> str:
    """Corrects the filename extension based on the specified format."""
    if format in EXTENSION_MAP:
        name, _ = os.path.splitext(filename)
        return name + EXTENSION_MAP[format]
    return filename
