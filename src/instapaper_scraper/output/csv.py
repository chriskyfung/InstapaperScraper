"""CSV output formatting."""

import csv
import logging
from typing import Any

from ..constants import (
    KEY_ARTICLE_PREVIEW,
    KEY_ID,
    KEY_TITLE,
    KEY_URL,
)
from ._shared import INSTAPAPER_URL_COL, LOG_SAVED_ARTICLES, add_instapaper_url_column
from .validators import prepare_output_path


def save_to_csv(
    data: list[dict[str, Any]],
    filename: str,
    add_instapaper_url: bool = False,
    add_article_preview: bool = False,
) -> None:
    """Saves a list of articles to a CSV file."""
    prepare_output_path(filename)

    if add_instapaper_url:
        data = add_instapaper_url_column(data)

    fieldnames = [KEY_ID, KEY_TITLE, KEY_URL]
    if add_instapaper_url:
        fieldnames.insert(1, INSTAPAPER_URL_COL)
    if add_article_preview:
        fieldnames.append(KEY_ARTICLE_PREVIEW)

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(
            {k: v for k, v in row.items() if k in fieldnames} for row in data
        )

    logging.info(LOG_SAVED_ARTICLES.format(count=len(data), filename=filename))
