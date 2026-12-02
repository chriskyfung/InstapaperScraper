"""Tests for instapaper_scraper.service.ScrapeService."""

from unittest.mock import MagicMock

import pytest

from instapaper_scraper.exceptions import (
    AuthenticationError,
    FolderResolutionError,
    OutputError,
    ScrapeError,
)
from instapaper_scraper.models import AppConfig
from instapaper_scraper.service import ScrapeService


@pytest.fixture
def session():
    """Pytest fixture for a requests session."""
    return MagicMock()


@pytest.fixture
def authenticator():
    """Fixture for a mocked InstapaperAuthenticator."""
    return MagicMock()


@pytest.fixture
def client():
    """Fixture for a mocked InstapaperClient."""
    return MagicMock()


@pytest.fixture
def save_fn():
    """Fixture for a mocked save function."""
    return MagicMock()


@pytest.fixture
def service(session, authenticator, client, save_fn):
    """Fixture for a ScrapeService with mocked dependencies."""
    return ScrapeService(
        session=session,
        authenticator=authenticator,
        client=client,
        save_fn=save_fn,
    )


# -- authenticate --


def test_authenticate_success(service, authenticator):
    """authenticate() succeeds when authenticator.login() returns True."""
    authenticator.login.return_value = True
    service.authenticate()
    authenticator.login.assert_called_once()


def test_authenticate_raises_authentication_error(service, authenticator):
    """authenticate() raises AuthenticationError when login fails."""
    authenticator.login.return_value = False
    with pytest.raises(AuthenticationError, match="Authentication failed"):
        service.authenticate()


# -- resolve_folder --


@pytest.mark.parametrize(
    "folder_arg,expected",
    [
        (None, None),
        ("none", None),
        ("liked", {"id": "liked"}),
        ("archive", {"id": "archive"}),
    ],
)
def test_resolve_folder_no_config(service, folder_arg, expected):
    """resolve_folder works without a config (liked/archive/none)."""
    result = service.resolve_folder(folder_arg, config=None)
    assert result == expected


def test_resolve_folder_custom_without_config_raises(service):
    """resolve_folder raises FolderResolutionError for custom folder without config."""
    with pytest.raises(FolderResolutionError):
        service.resolve_folder("custom-key", config=None)


def test_resolve_folder_custom_with_empty_config_raises(service):
    """resolve_folder raises FolderResolutionError for custom folder with empty config."""
    with pytest.raises(FolderResolutionError):
        service.resolve_folder("custom-key", config=AppConfig())


def test_resolve_folder_from_config_by_key(service):
    """resolve_folder matches a folder by its config key."""
    config = AppConfig.from_dict(
        {"folders": [{"key": "ml", "id": "12345", "slug": "machine-learning"}]}
    )
    result = service.resolve_folder("ml", config=config)
    assert result == {"key": "ml", "id": "12345", "slug": "machine-learning"}


def test_resolve_folder_from_config_by_id(service):
    """resolve_folder matches a folder by its config id."""
    config = AppConfig.from_dict({"folders": [{"key": "ml", "id": "12345"}]})
    result = service.resolve_folder("12345", config=config)
    assert result == {"key": "ml", "id": "12345"}


def test_resolve_folder_from_config_by_slug(service):
    """resolve_folder matches a folder by its config slug."""
    config = AppConfig.from_dict(
        {"folders": [{"key": "ml", "slug": "machine-learning"}]}
    )
    result = service.resolve_folder("machine-learning", config=config)
    assert result == {"key": "ml", "slug": "machine-learning"}


def test_resolve_folder_unknown_treated_as_id(service):
    """resolve_folder treats an unknown folder arg as a folder ID."""
    config = AppConfig.from_dict({"folders": [{"key": "ml", "id": "12345"}]})
    result = service.resolve_folder("99999", config=config)
    assert result == {"id": "99999"}


# -- resolve_output_filename --


@pytest.mark.parametrize(
    "output,fmt,expected",
    [
        ("custom.csv", "json", "custom.csv"),
        (None, "csv", "output/bookmarks.csv"),
        (None, "json", "output/bookmarks.json"),
        (None, "sqlite", "output/bookmarks.db"),
    ],
)
def test_resolve_output_filename(service, output, fmt, expected):
    """resolve_output_filename applies CLI override and default pattern."""
    result = service.resolve_output_filename(None, fmt, output, config=AppConfig())
    assert result == expected


def test_resolve_output_filename_liked_preset(service):
    """resolve_output_filename uses liked_output_filename preset."""
    config = AppConfig.from_dict({"liked_output_filename": "liked.csv"})
    result = service.resolve_output_filename(
        {"id": "liked"}, "csv", None, config=config
    )
    assert result == "liked.csv"


def test_resolve_output_filename_archive_preset(service):
    """resolve_output_filename uses archive_output_filename preset."""
    config = AppConfig.from_dict({"archive_output_filename": "archive.db"})
    result = service.resolve_output_filename(
        {"id": "archive"}, "sqlite", None, config=config
    )
    assert result == "archive.db"


def test_resolve_output_filename_folder_preset(service):
    """resolve_output_filename uses a custom folder's output_filename."""
    config = AppConfig.from_dict(
        {"folders": [{"key": "ml", "output_filename": "ml.json"}]}
    )
    result = service.resolve_output_filename(
        {"key": "ml", "output_filename": "ml.json"}, "json", None, config=config
    )
    assert result == "ml.json"


def test_resolve_output_filename_top_level_preset(service):
    """resolve_output_filename uses top-level output_filename preset."""
    config = AppConfig.from_dict({"output_filename": "home.csv"})
    result = service.resolve_output_filename(None, "csv", None, config=config)
    assert result == "home.csv"


# -- scrape --


def test_scrape_success(service, client):
    """scrape() returns articles from the client."""
    client.get_all_articles.return_value = [{"id": "1"}]
    articles = service.scrape(None, None, False)
    assert articles == [{"id": "1"}]


def test_scrape_raises_scrape_error(service, client):
    """scrape() wraps client errors in ScrapeError."""
    client.get_all_articles.side_effect = RuntimeError("boom")
    with pytest.raises(ScrapeError, match="boom"):
        service.scrape(None, None, False)


# -- save --


def test_save_success(service, save_fn):
    """save() calls the save function and logs success."""
    articles = [{"id": "1"}]
    service.save(articles, "csv", "out.csv")
    save_fn.assert_called_once_with(
        articles,
        "csv",
        "out.csv",
        add_instapaper_url=False,
        add_article_preview=False,
    )


def test_save_raises_output_error(service, save_fn):
    """save() wraps save function errors in OutputError."""
    save_fn.side_effect = OSError("disk full")
    with pytest.raises(OutputError, match="disk full"):
        service.save([], "csv", "out.csv")
