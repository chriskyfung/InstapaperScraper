"""Tests for instapaper_scraper.models."""

from instapaper_scraper.models import (
    AppConfig,
    Article,
    FieldsConfig,
    FolderConfig,
    OutputConfig,
)


def test_article_typed_dict_is_dict():
    """Article is a TypedDict and behaves like a dict at runtime."""
    article: Article = {"id": "1", "title": "T", "url": "http://example.com/1"}
    assert article["id"] == "1"
    assert article["title"] == "T"
    assert article["url"] == "http://example.com/1"
    assert isinstance(article, dict)


def test_article_optional_fields_absent():
    """Optional fields may be absent (total=False)."""
    article: Article = {"id": "1", "title": "T", "url": "http://example.com/1"}
    assert "article_preview" not in article
    assert "author" not in article


def test_article_with_all_fields():
    """Article can carry all optional metadata fields."""
    article: Article = {
        "id": "1",
        "title": "Title",
        "url": "http://example.com/1",
        "article_preview": "Preview text",
        "author": "Author",
        "time": 1785482560,
        "site_name": "Example",
        "liked": False,
        "is_archived": True,
        "tags": ["tag1"],
        "notes": [],
    }
    assert article["author"] == "Author"
    assert article["tags"] == ["tag1"]


def test_folder_config_typed_dict():
    """FolderConfig is a TypedDict with key/id/slug/output_filename."""
    folder: FolderConfig = {
        "key": "ml",
        "id": "12345",
        "slug": "machine-learning",
        "output_filename": "ml-articles.json",
    }
    assert folder["key"] == "ml"
    assert folder["id"] == "12345"
    assert folder["slug"] == "machine-learning"
    assert folder["output_filename"] == "ml-articles.json"


def test_fields_config_defaults_false():
    """FieldsConfig fields default to falsy when absent."""
    fields: FieldsConfig = {}
    assert fields.get("read_url", False) is False
    assert fields.get("article_preview", False) is False


def test_output_config_default_format():
    """OutputConfig defaults format to 'csv' when absent."""
    output: OutputConfig = {}
    assert output.get("format", "csv") == "csv"


def test_app_config_from_none():
    """AppConfig.from_dict(None) returns defaults."""
    config = AppConfig.from_dict(None)
    assert config.output_filename == "output/bookmarks.{ext}"
    assert config.liked_output_filename is None
    assert config.archive_output_filename is None
    assert config.fields == {}
    assert config.output == {}
    assert config.folders == []
    assert config.format == "csv"
    assert config.add_instapaper_url is False
    assert config.add_article_preview is False


def test_app_config_from_empty_dict():
    """AppConfig.from_dict({}) returns defaults."""
    config = AppConfig.from_dict({})
    assert config.format == "csv"
    assert config.folders == []


def test_app_config_from_full_dict():
    """AppConfig.from_dict parses a complete config dict."""
    raw = {
        "output_filename": "home.csv",
        "liked_output_filename": "liked.csv",
        "archive_output_filename": "archive.db",
        "fields": {"read_url": True, "article_preview": False},
        "output": {"format": "json"},
        "folders": [
            {"key": "ml", "id": "12345", "slug": "ml", "output_filename": "ml.json"},
        ],
    }
    config = AppConfig.from_dict(raw)
    assert config.output_filename == "home.csv"
    assert config.liked_output_filename == "liked.csv"
    assert config.archive_output_filename == "archive.db"
    assert config.fields == {"read_url": True, "article_preview": False}
    assert config.output == {"format": "json"}
    assert config.format == "json"
    assert config.add_instapaper_url is True
    assert config.add_article_preview is False
    assert len(config.folders) == 1


def test_app_config_folder_by_key_matches_key():
    """folder_by_key matches by folder 'key'."""
    raw = {"folders": [{"key": "ml", "id": "12345"}]}
    config = AppConfig.from_dict(raw)
    assert config.folder_by_key("ml") == {"key": "ml", "id": "12345"}


def test_app_config_folder_by_key_matches_id():
    """folder_by_key matches by folder 'id'."""
    raw = {"folders": [{"key": "ml", "id": "12345"}]}
    config = AppConfig.from_dict(raw)
    assert config.folder_by_key("12345") == {"key": "ml", "id": "12345"}


def test_app_config_folder_by_key_matches_slug():
    """folder_by_key matches by folder 'slug'."""
    raw = {"folders": [{"key": "ml", "slug": "machine-learning"}]}
    config = AppConfig.from_dict(raw)
    assert config.folder_by_key("machine-learning") == {
        "key": "ml",
        "slug": "machine-learning",
    }


def test_app_config_folder_by_key_not_found():
    """folder_by_key returns None when no folder matches."""
    config = AppConfig.from_dict({"folders": [{"key": "ml"}]})
    assert config.folder_by_key("nonexistent") is None


def test_app_config_folder_by_key_empty_folders():
    """folder_by_key returns None when folders list is empty."""
    config = AppConfig.from_dict({})
    assert config.folder_by_key("anything") is None


def test_app_config_handles_non_dict_output_section():
    """Malformed 'output' section falls back to defaults."""
    config = AppConfig.from_dict({"output": "not-a-dict"})
    assert config.output == {}
    assert config.format == "csv"


def test_app_config_handles_non_list_folders():
    """Malformed 'folders' section falls back to empty list."""
    config = AppConfig.from_dict({"folders": "not-a-list"})
    assert config.folders == []
