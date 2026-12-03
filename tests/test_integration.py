"""Integration tests wiring SessionStore -> Authenticator -> Client -> Output.

These tests exercise the real components end-to-end, faking only the HTTP
transport with requests_mock. They prove that the P0-P5 wiring works together:
authentication persists a session, a second run reuses it without re-login, and
scraped articles are written to disk.
"""

import pytest
import requests
import requests_mock

from instapaper_scraper.api.client import InstapaperClient
from instapaper_scraper.api.transport import RequestsHttpClient
from instapaper_scraper.auth import InstapaperAuthenticator
from instapaper_scraper.constants import (
    INSTAPAPER_BOOKMARKS_URL,
    INSTAPAPER_USER_SESSION_URL,
)
from instapaper_scraper.models import AppConfig
from instapaper_scraper.output import save_articles
from instapaper_scraper.service import ScrapeService

LOGIN_URL = "https://www.instapaper.com/user/login"


@pytest.fixture
def session():
    """Pytest fixture for a requests session."""
    return requests.Session()


@pytest.fixture
def session_files(tmp_path):
    """Fixture for temporary session and key file paths."""
    return tmp_path / "session.json", tmp_path / "key.key"


def test_end_to_end_scrape_with_fresh_login(session, session_files, tmp_path):
    """Full flow: authenticate -> scrape -> save, faking only HTTP."""
    session_file, key_file = session_files
    output_file = tmp_path / "bookmarks.csv"

    authenticator = InstapaperAuthenticator(
        session, session_file, key_file, username="user", password="pass"
    )
    client = InstapaperClient(RequestsHttpClient(session))
    service = ScrapeService(
        session, authenticator, client, save_articles, config=AppConfig()
    )

    with requests_mock.Mocker() as m:
        session.cookies.set("_xsrf", "test_xsrf")
        session.cookies.set("pfus", "test_pfus")
        session.cookies.set("pfps", "test_pfps")
        session.cookies.set("pfhs", "test_pfhs")
        m.get(LOGIN_URL, text="<form id='login_form'></form>")
        m.post(
            LOGIN_URL,
            text="login success",
            status_code=302,
            headers={"Location": "/home"},
        )
        m.get("https://www.instapaper.com/home", text="logged in page")
        m.get(INSTAPAPER_USER_SESSION_URL, json={"user": {"form_key": "test_form_key"}})
        m.get(
            INSTAPAPER_BOOKMARKS_URL,
            json={
                "bookmarks": [
                    {"id": "1", "title": "Article One", "url": "http://example.com/1"}
                ],
                "page": 1,
                "has_more": False,
            },
        )

        assert authenticator.login() is True
        assert session_file.exists()

        # service.authenticate() calls authenticator.login() internally
        # (raises AuthenticationError on failure).
        service.authenticate()

        articles = service.scrape(None, limit=1, add_article_preview=False)
        assert len(articles) == 1
        assert articles[0]["id"] == "1"
        assert articles[0]["title"] == "Article One"

        service.save(articles, "csv", str(output_file), add_instapaper_url=False)

    assert output_file.exists()
    content = output_file.read_text()
    assert "Article One" in content

    # Exactly one login POST should have been made
    login_posts = [
        r for r in m.request_history if r.method == "POST" and r.url == LOGIN_URL
    ]
    assert len(login_posts) == 1


def test_session_reuse_without_relogin(session, session_files, tmp_path):
    """Second run loads saved session and skips credential login."""
    session_file, key_file = session_files
    output_file = tmp_path / "bookmarks2.csv"

    # --- First run: fresh login ---
    authenticator1 = InstapaperAuthenticator(
        session, session_file, key_file, username="user", password="pass"
    )
    client1 = InstapaperClient(RequestsHttpClient(session))
    service1 = ScrapeService(
        session, authenticator1, client1, save_articles, config=AppConfig()
    )

    with requests_mock.Mocker() as m:
        session.cookies.set("_xsrf", "test_xsrf")
        session.cookies.set("pfus", "test_pfus")
        session.cookies.set("pfps", "test_pfps")
        session.cookies.set("pfhs", "test_pfhs")
        m.get(LOGIN_URL, text="<form></form>")
        m.post(
            LOGIN_URL,
            text="login success",
            status_code=302,
            headers={"Location": "/home"},
        )
        m.get("https://www.instapaper.com/home", text="logged in page")
        m.get(INSTAPAPER_USER_SESSION_URL, json={"user": {"form_key": "fk1"}})
        m.get(
            INSTAPAPER_BOOKMARKS_URL,
            json={
                "bookmarks": [
                    {"id": "1", "title": "Article One", "url": "http://example.com/1"}
                ],
                "page": 1,
                "has_more": False,
            },
        )

        service1.authenticate()
        articles1 = service1.scrape(None, limit=1, add_article_preview=False)
        service1.save(articles1, "csv", str(output_file), add_instapaper_url=False)

    login_posts_run1 = [
        r for r in m.request_history if r.method == "POST" and r.url == LOGIN_URL
    ]
    assert len(login_posts_run1) == 1

    # --- Second run: session reuse, no login POST ---
    # Use a fresh session to simulate a separate process.
    session2 = requests.Session()
    authenticator2 = InstapaperAuthenticator(session2, session_file, key_file)
    client2 = InstapaperClient(RequestsHttpClient(session2))
    service2 = ScrapeService(
        session2, authenticator2, client2, save_articles, config=AppConfig()
    )

    with requests_mock.Mocker() as m:
        m.get(INSTAPAPER_USER_SESSION_URL, json={"user": {"form_key": "fk2"}})
        m.get(
            INSTAPAPER_BOOKMARKS_URL,
            json={
                "bookmarks": [
                    {"id": "2", "title": "Article Two", "url": "http://example.com/2"}
                ],
                "page": 1,
                "has_more": False,
            },
        )

        service2.authenticate()
        articles2 = service2.scrape(None, limit=1, add_article_preview=False)
        service2.save(articles2, "csv", str(output_file), add_instapaper_url=False)

    login_posts_run2 = [
        r for r in m.request_history if r.method == "POST" and r.url == LOGIN_URL
    ]
    assert len(login_posts_run2) == 0

    assert output_file.exists()
    content = output_file.read_text()
    assert "Article Two" in content
