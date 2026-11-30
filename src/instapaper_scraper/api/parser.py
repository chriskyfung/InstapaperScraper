"""Bookmark JSON parsing for the Instapaper API.

Parses raw bookmark objects into the standard article dict format.
"""

import logging
from typing import Any

from ..constants import (
    KEY_ARTICLE_PREVIEW,
    KEY_AUTHOR,
    KEY_DESCRIPTION,
    KEY_ID,
    KEY_IS_ARCHIVED,
    KEY_LIKED,
    KEY_NOTES,
    KEY_SITE_NAME,
    KEY_TAGS,
    KEY_TIME,
    KEY_TITLE,
    KEY_URL,
)

# --- Log messages ---

MSG_BOOKMARK_ID_NOT_FOUND = "Bookmark {bookmark_id} missing {field}."
MSG_BOOKMARK_MISSING_ID = "Bookmark missing id, skipping."
MSG_INVALID_JSON = "Invalid JSON response from Instapaper API."
MSG_PARSE_FAILED = "Could not parse bookmark {id}: {e}"

# Fields passed through from the JSON API when present.
# Each tuple is (article_dict_key, json_api_key).
RICH_METADATA_FIELDS = [
    (KEY_AUTHOR, "author"),
    (KEY_TIME, "time"),
    (KEY_SITE_NAME, "site_name"),
    (KEY_LIKED, "liked"),
    (KEY_IS_ARCHIVED, "is_archived"),
    (KEY_TAGS, "tags"),
    (KEY_NOTES, "notes"),
]


def parse_bookmarks(
    bookmarks: list[dict[str, Any]], add_article_preview: bool
) -> list[dict[str, Any]]:
    """Parses JSON bookmark objects into the standard article dict format.

    Each bookmark must have an "id"; missing id results in the bookmark
    being skipped with a warning.  Missing title or url are replaced with
    an empty string (with a warning).
    """
    articles: list[dict[str, Any]] = []
    for bm in bookmarks:
        bookmark_id = bm.get("id")
        if not bookmark_id:
            logging.warning(MSG_BOOKMARK_MISSING_ID)
            continue

        try:
            article: dict[str, Any] = {KEY_ID: str(bookmark_id)}

            title = bm.get("title")
            if not title:
                logging.warning(
                    MSG_BOOKMARK_ID_NOT_FOUND.format(
                        bookmark_id=article[KEY_ID], field="title"
                    )
                )
                article[KEY_TITLE] = ""
            else:
                article[KEY_TITLE] = title

            url = bm.get("url")
            if not url:
                logging.warning(
                    MSG_BOOKMARK_ID_NOT_FOUND.format(
                        bookmark_id=article[KEY_ID], field="url"
                    )
                )
                article[KEY_URL] = ""
            else:
                article[KEY_URL] = url

            if add_article_preview:
                article[KEY_ARTICLE_PREVIEW] = bm.get(KEY_DESCRIPTION, "")

            for key, json_key in RICH_METADATA_FIELDS:
                if json_key in bm:
                    article[key] = bm[json_key]

            articles.append(article)
        except (KeyError, TypeError, ValueError) as e:
            logging.warning(MSG_PARSE_FAILED.format(id=article[KEY_ID], e=e))
            continue
    return articles
