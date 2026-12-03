"""CSV output formatting."""

import csv
import logging
from typing import Any

from ..constants import (
    INSTAPAPER_READ_URL,
    KEY_ARTICLE_PREVIEW,
    KEY_ID,
    KEY_TITLE,
    KEY_URL,
)
from .sqlite import SQLITE_INSTAPAPER_URL_COL
from .validators import ensure_parent_dir, validate_output_path

# --- Log messages ---

LOG_SAVED_ARTICLES = "Saved {count} articles to {filename}"


def save_to_csv(
    data: list[dict[str, Any]],
    filename: str,
    add_instapaper_url: bool = False,
    add_article_preview: bool = False,
) -> None:
    """Saves a list of articles to a CSV file."""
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

    fieldnames = [KEY_ID, KEY_TITLE, KEY_URL]
    if add_instapaper_url:
        # Insert instapaper_url after the id column
        fieldnames.insert(1, "instapaper_url")
    if add_article_preview:
        fieldnames.append(KEY_ARTICLE_PREVIEW)

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(
            {k: v for k, v in row.items() if k in fieldnames} for row in data
        )

    logging.info(LOG_SAVED_ARTICLES.format(count=len(data), filename=filename))
