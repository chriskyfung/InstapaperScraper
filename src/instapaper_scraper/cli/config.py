"""Configuration loading and path resolution for the CLI."""

import logging
import sys
from pathlib import Path
from typing import Any, cast

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from ..constants import CONFIG_DIR

CONFIG_FILENAME = "config.toml"
DEFAULT_SESSION_FILENAME = ".instapaper_session"
DEFAULT_KEY_FILENAME = ".session_key"
DEFAULT_OUTPUT_FILENAME = "output/bookmarks.{ext}"

__all__ = [
    "CONFIG_DIR",
    "CONFIG_FILENAME",
    "DEFAULT_KEY_FILENAME",
    "DEFAULT_OUTPUT_FILENAME",
    "DEFAULT_SESSION_FILENAME",
    "_resolve_path",
    "load_config",
]


def load_config(config_path_str: str | None = None) -> dict[str, Any] | None:
    """
    Loads configuration from a TOML file.
    It checks the provided path, then config.toml in the project root,
    and finally ~/.config/instapaper-scraper/config.toml.
    """
    default_paths = [
        Path(CONFIG_FILENAME),
        CONFIG_DIR / CONFIG_FILENAME,
    ]

    paths_to_check: list[Path] = []
    if config_path_str:
        paths_to_check.insert(0, Path(config_path_str).expanduser())
    paths_to_check.extend(default_paths)

    for path in paths_to_check:
        if path.is_file():
            try:
                with open(path, "rb") as f:
                    logging.info(f"Loading configuration from {path}")
                    return cast(dict[str, Any], tomllib.load(f))
            except tomllib.TOMLDecodeError as e:
                logging.error(f"Error decoding TOML file at {path}: {e}")
                return None
    logging.info("No configuration file found at any default location.")
    return None


def _resolve_path(
    arg_path: str, working_dir_filename: str, user_dir_filename: Path
) -> Path:
    """Resolves a path based on CLI arg, working dir, and user config dir."""
    if arg_path:
        return Path(arg_path).expanduser()

    working_dir_path = Path(working_dir_filename)
    if working_dir_path.exists():
        logging.info(f"Found {working_dir_filename} in working directory.")
        return working_dir_path

    return user_dir_filename
