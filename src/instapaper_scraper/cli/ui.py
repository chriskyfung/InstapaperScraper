"""Presentation-layer UI helpers: interactive folder selection and session dump."""

from typing import Any, cast

import requests

from ..auth import InstapaperAuthenticator
from ..constants import CONFIG_DIR
from .config import DEFAULT_KEY_FILENAME, DEFAULT_SESSION_FILENAME, _resolve_path


def _dump_stored_session(
    session_file_arg: str | None,
    key_file_arg: str | None,
    user_agent: str,
) -> None:
    """Prints a masked summary of the stored session cookies and exits."""
    session = requests.Session()
    session_file = _resolve_path(
        session_file_arg or "",
        DEFAULT_SESSION_FILENAME,
        CONFIG_DIR / DEFAULT_SESSION_FILENAME,
    )
    key_file = _resolve_path(
        key_file_arg or "", DEFAULT_KEY_FILENAME, CONFIG_DIR / DEFAULT_KEY_FILENAME
    )
    authenticator = InstapaperAuthenticator(
        session,
        session_file=session_file,
        key_file=key_file,
    )
    print(f"Session file: {session_file}")
    print(f"User-Agent: {user_agent}")
    for line in authenticator.dump_session():
        print(f"  {line}")


def select_folder_interactively(
    folders: list[dict[str, Any]],
) -> dict[str, str] | None:
    """Interactive folder selection via stdin.

    Displays available folders and reads a number from stdin.
    Returns the selected folder info, or None for no folder / invalid input.
    """
    if not folders:
        return None

    print("Available folders:")
    folder_choices: list[dict[str, Any]] = [
        {"display": "__Home__ (scrape unfiled articles)", "info": None},
        {"display": "__Liked__ (scrape liked articles)", "info": {"id": "liked"}},
        {
            "display": "__Archive__ (scrape archived articles)",
            "info": {"id": "archive"},
        },
    ]
    for folder in folders:
        display_name = folder.get("key") or folder.get("slug") or folder.get("id")
        folder_choices.append({"display": display_name, "info": folder})

    for i, choice in enumerate(folder_choices):
        print(f"  {i}: {choice['display']}")

    try:
        choice_str = input(
            f"Select a folder (enter a number 0-{len(folder_choices) - 1})[default: 0]: "
        )
        choice_idx = int(choice_str) if choice_str else 0
        if 0 <= choice_idx < len(folder_choices):
            return cast("dict[str, str] | None", folder_choices[choice_idx]["info"])
        print("Invalid selection. Continuing with no folder selected.")
    except (ValueError, IndexError):
        print("Invalid input. Continuing with no folder selected.")

    return None


def resolve_output_filename_from_config(
    selected_folder: dict[str, str] | None,
    fmt: str,
    config: dict[str, Any] | None,
) -> str | None:
    """Resolves output filename from config presets.

    Returns the configured filename, or None if no preset applies.
    """
    if not config:
        return None

    folder_id = selected_folder.get("id") if selected_folder else None
    if folder_id == "liked":
        return config.get("liked_output_filename")
    elif folder_id == "archive":
        return config.get("archive_output_filename")
    elif selected_folder:
        return selected_folder.get("output_filename")
    else:
        return config.get("output_filename")
