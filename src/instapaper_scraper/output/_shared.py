"""Shared constants and helpers for output formatters."""

from typing import Any

from ..constants import INSTAPAPER_READ_URL, KEY_ID

# Column/field name for the Instapaper read URL (shared by csv/json/sqlite).
INSTAPAPER_URL_COL = "instapaper_url"

# Log message emitted after a successful save.
LOG_SAVED_ARTICLES = "Saved {count} articles to {filename}"


def add_instapaper_url_column(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return a copy of ``data`` with ``instapaper_url`` added to rows lacking it."""
    return [
        {**row, INSTAPAPER_URL_COL: f"{INSTAPAPER_READ_URL}{row[KEY_ID]}"}
        if INSTAPAPER_URL_COL not in row
        else row
        for row in data
    ]
