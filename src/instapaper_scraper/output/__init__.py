"""Output package — serialization to CSV, JSON, and SQLite."""

from .csv import save_to_csv
from .dispatcher import save_articles
from .json import save_to_json
from .sqlite import (
    get_sqlite_create_table_sql,
    get_sqlite_insert_sql,
    save_to_sqlite,
)
from .validators import correct_ext as _correct_ext
from .validators import validate_output_path as _validate_output_path

__all__ = [
    "_correct_ext",
    "_validate_output_path",
    "get_sqlite_create_table_sql",
    "get_sqlite_insert_sql",
    "save_articles",
    "save_to_csv",
    "save_to_json",
    "save_to_sqlite",
]
