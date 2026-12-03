"""Output dispatcher — routes articles to the correct formatter."""

import logging
from typing import Any

from ..exceptions import OutputError
from .csv import save_to_csv
from .json import save_to_json
from .sqlite import save_to_sqlite
from .validators import correct_ext, ensure_parent_dir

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
    ensure_parent_dir(filename)

    if format == "csv":
        save_to_csv(
            data,
            filename=filename,
            add_instapaper_url=add_instapaper_url,
            add_article_preview=add_article_preview,
        )
    elif format == "json":
        save_to_json(
            data,
            filename=filename,
            add_instapaper_url=add_instapaper_url,
        )
    elif format == "sqlite":
        save_to_sqlite(
            data,
            db_name=filename,
            add_instapaper_url=add_instapaper_url,
            add_article_preview=add_article_preview,
        )
    else:
        raise OutputError(LOG_UNKNOWN_FORMAT.format(format=format))
