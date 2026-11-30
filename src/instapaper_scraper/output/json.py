"""JSON output formatting."""

import json
import logging
import os
from typing import Any

from .validators import validate_output_path

# --- Constants ---

JSON_INDENT = 4

# --- Log messages ---

LOG_SAVED_ARTICLES = "Saved {count} articles to {filename}"


def save_to_json(data: list[dict[str, Any]], filename: str) -> None:
    """Saves a list of articles to a JSON file."""
    validate_output_path(filename)

    os.makedirs(os.path.dirname(filename), exist_ok=True)
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=JSON_INDENT, ensure_ascii=False)

    logging.info(LOG_SAVED_ARTICLES.format(count=len(data), filename=filename))
