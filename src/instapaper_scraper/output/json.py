"""JSON output formatting."""

import json
import logging
from typing import Any

from ..constants import INSTAPAPER_READ_URL, KEY_ID
from .sqlite import SQLITE_INSTAPAPER_URL_COL
from .validators import ensure_parent_dir, validate_output_path

# --- Constants ---

JSON_INDENT = 4

# --- Log messages ---

LOG_SAVED_ARTICLES = "Saved {count} articles to {filename}"


def save_to_json(
    data: list[dict[str, Any]],
    filename: str,
    add_instapaper_url: bool = False,
) -> None:
    """Saves a list of articles to a JSON file."""
    validate_output_path(filename)
    ensure_parent_dir(filename)

    # Add the Instapaper URL column for rows that don't already carry it.
    if add_instapaper_url:
        data = [
            {**row, SQLITE_INSTAPAPER_URL_COL: f"{INSTAPAPER_READ_URL}{row[KEY_ID]}"}
            if SQLITE_INSTAPAPER_URL_COL not in row
            else row
            for row in data
        ]

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=JSON_INDENT, ensure_ascii=False)

    logging.info(LOG_SAVED_ARTICLES.format(count=len(data), filename=filename))
