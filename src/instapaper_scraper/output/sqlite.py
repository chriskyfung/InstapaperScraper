"""SQLite output formatting and SQL generation."""

import logging
from typing import Any

from ..constants import (
    INSTAPAPER_READ_URL,
    KEY_ARTICLE_PREVIEW,
    KEY_ID,
    KEY_TITLE,
    KEY_URL,
)
from ._shared import INSTAPAPER_URL_COL, LOG_SAVED_ARTICLES, add_instapaper_url_column
from .validators import prepare_output_path

# --- Constants ---

SQLITE_TABLE_NAME = "articles"


def get_sqlite_create_table_sql(
    add_instapaper_url: bool = False, add_article_preview: bool = False
) -> str:
    """Returns the SQL statement to create the articles table."""
    import sqlite3

    columns = [
        f"{KEY_ID} TEXT PRIMARY KEY",
        f"{KEY_TITLE} TEXT NOT NULL",
        f"{KEY_URL} TEXT NOT NULL",
    ]
    if add_instapaper_url:
        # The GENERATED ALWAYS AS syntax was added in SQLite 3.31.0
        if sqlite3.sqlite_version_info >= (3, 31, 0):
            columns.append(
                f"{INSTAPAPER_URL_COL} TEXT GENERATED ALWAYS AS "
                f"('{INSTAPAPER_READ_URL}' || {KEY_ID}) VIRTUAL"
            )
        else:
            columns.append(f"{INSTAPAPER_URL_COL} TEXT")

    if add_article_preview:
        columns.append(f"{KEY_ARTICLE_PREVIEW} TEXT")

    return f"CREATE TABLE IF NOT EXISTS {SQLITE_TABLE_NAME} ({', '.join(columns)})"


def get_sqlite_insert_sql(
    add_instapaper_url_manually: bool = False,
    add_article_preview: bool = False,
) -> str:
    """Returns the SQL statement to insert an article."""
    cols = [KEY_ID, KEY_TITLE, KEY_URL]
    placeholders = [f":{KEY_ID}", f":{KEY_TITLE}", f":{KEY_URL}"]

    if add_instapaper_url_manually:
        cols.append(INSTAPAPER_URL_COL)
        placeholders.append(f":{INSTAPAPER_URL_COL}")

    if add_article_preview:
        cols.append(KEY_ARTICLE_PREVIEW)
        placeholders.append(f":{KEY_ARTICLE_PREVIEW}")

    return f"INSERT OR REPLACE INTO {SQLITE_TABLE_NAME} ({', '.join(cols)}) VALUES ({', '.join(placeholders)})"


def save_to_sqlite(
    data: list[dict[str, Any]],
    db_name: str,
    add_instapaper_url: bool = False,
    add_article_preview: bool = False,
) -> None:
    """Saves a list of articles to a SQLite database."""
    import sqlite3

    prepare_output_path(db_name)
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute(get_sqlite_create_table_sql(add_instapaper_url, add_article_preview))

    # For older SQLite versions, we need to manually add the URL
    if add_instapaper_url and sqlite3.sqlite_version_info < (3, 31, 0):
        data_to_insert = add_instapaper_url_column(data)
    else:
        data_to_insert = data

    insert_sql = get_sqlite_insert_sql(
        add_instapaper_url_manually=add_instapaper_url
        and sqlite3.sqlite_version_info < (3, 31, 0),
        add_article_preview=add_article_preview,
    )
    cursor.executemany(insert_sql, data_to_insert)

    conn.commit()
    conn.close()
    logging.info(LOG_SAVED_ARTICLES.format(count=len(data), filename=db_name))
