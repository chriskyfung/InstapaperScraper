"""Output dispatcher — routes articles to the correct formatter."""

import logging
from typing import Any

from ..constants import INSTAPAPER_READ_URL, KEY_ID
from .csv import save_to_csv
from .json import save_to_json
from .sqlite import SQLITE_INSTAPAPER_URL_COL, save_to_sqlite
from .validators import correct_ext

# --- Constants ---

LOG_NO_ARTICLES = "No articles found to save."
LOG_UNKNOWN_FORMAT = "Unknown output format: {format}"


def save_articles(
    data: list[dict[str, Any]],
    format: str,
    filename: str,
    add_instapaper_url: bool = False,
    add_article_preview: bool = False,
) -> None:
    """
    Dispatches to the correct save function based on the format.
    """
    if not data:
        logging.info(LOG_NO_ARTICLES)
        return

    filename = correct_ext(filename, format)

    # Add the instapaper_url to the data for formats that don't auto-generate it
    if add_instapaper_url and format in ("csv", "json"):
        data = [
            {
                **article,
                SQLITE_INSTAPAPER_URL_COL: f"{INSTAPAPER_READ_URL}{article[KEY_ID]}",
            }
            for article in data
        ]

    if format == "csv":
        save_to_csv(
            data,
            filename=filename,
            add_instapaper_url=add_instapaper_url,
            add_article_preview=add_article_preview,
        )
    elif format == "json":
        save_to_json(data, filename=filename)
    elif format == "sqlite":
        save_to_sqlite(
            data,
            db_name=filename,
            add_instapaper_url=add_instapaper_url,
            add_article_preview=add_article_preview,
        )
    else:
        logging.error(LOG_UNKNOWN_FORMAT.format(format=format))
