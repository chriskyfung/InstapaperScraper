"""JSON output formatting."""

import json
import logging
from typing import Any

from ._shared import LOG_SAVED_ARTICLES, add_instapaper_url_column
from .validators import prepare_output_path

# --- Constants ---

JSON_INDENT = 4


def save_to_json(
    data: list[dict[str, Any]],
    filename: str,
    add_instapaper_url: bool = False,
) -> None:
    """Saves a list of articles to a JSON file."""
    prepare_output_path(filename)

    if add_instapaper_url:
        data = add_instapaper_url_column(data)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=JSON_INDENT, ensure_ascii=False)

    logging.info(LOG_SAVED_ARTICLES.format(count=len(data), filename=filename))
