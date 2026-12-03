"""Tests for instapaper_scraper.constants."""

from pathlib import Path

from instapaper_scraper import constants


class TestConstants:
    """Tests for module-level constants."""

    def test_app_name_is_non_empty_string(self):
        """APP_NAME must be a non-empty string."""
        assert isinstance(constants.APP_NAME, str)
        assert constants.APP_NAME

    def test_config_dir_is_home_config_app_name(self):
        """CONFIG_DIR must be ~/.config/<app_name>."""
        assert constants.CONFIG_DIR == Path.home() / ".config" / constants.APP_NAME

    def test_url_constants_derive_from_base_url(self):
        """All Instapaper URL constants must derive from INSTAPAPER_BASE_URL."""
        assert constants.INSTAPAPER_USER_SESSION_URL == (
            f"{constants.INSTAPAPER_BASE_URL}/data/user_session"
        )
        assert constants.INSTAPAPER_BOOKMARKS_URL == (
            f"{constants.INSTAPAPER_BASE_URL}/data/bookmarks"
        )
        assert constants.INSTAPAPER_READ_URL == (
            f"{constants.INSTAPAPER_BASE_URL}/read/"
        )

    def test_article_data_keys_are_non_empty_strings(self):
        """All article data key constants must be non-empty strings."""
        for key in (
            constants.KEY_ID,
            constants.KEY_TITLE,
            constants.KEY_URL,
            constants.KEY_ARTICLE_PREVIEW,
            constants.KEY_AUTHOR,
            constants.KEY_DESCRIPTION,
            constants.KEY_TIME,
            constants.KEY_SITE_NAME,
            constants.KEY_TAGS,
            constants.KEY_NOTES,
            constants.KEY_LIKED,
            constants.KEY_IS_ARCHIVED,
        ):
            assert isinstance(key, str)
            assert key

    def test_section_constants(self):
        """Section type constants must have expected values."""
        assert constants.SECTION_HOME == "home"
        assert constants.SECTION_LIKED == "liked"
        assert constants.SECTION_ARCHIVE == "archive"
        assert constants.SECTION_FOLDER == "folder"
        assert constants.SPECIAL_SECTIONS == {"liked": "liked", "archive": "archive"}

    def test_sort_constants(self):
        """Sort option constants must have expected values."""
        assert constants.SORT_NEWEST == "newest"
        assert constants.SORT_OLDEST == "oldest"

    def test_supported_formats(self):
        """SUPPORTED_FORMATS must list all supported output formats."""
        assert constants.SUPPORTED_FORMATS == ["csv", "json", "sqlite"]

    def test_xhr_headers(self):
        """XHR_HEADERS must mirror browser XHR headers."""
        assert constants.XHR_HEADERS["accept"] == "application/json"
        assert constants.XHR_HEADERS["x-requested-with"] == "XMLHttpRequest"
        assert len(constants.XHR_HEADERS) == 2

    def test_required_cookies(self):
        """REQUIRED_COOKIES must contain the three auth cookies."""
        assert constants.REQUIRED_COOKIES == {"pfus", "pfps", "pfhs"}

    def test_xsrf_cookie_name(self):
        """XSRF_COOKIE_NAME must be _xsrf."""
        assert constants.XSRF_COOKIE_NAME == "_xsrf"

    def test_env_var_names(self):
        """Environment variable names must match expected values."""
        assert constants.INSTAPAPER_USERNAME_ENV == "INSTAPAPER_USERNAME"
        assert constants.INSTAPAPER_PASSWORD_ENV == "INSTAPAPER_PASSWORD"
