"""InstapaperClient — high-level client for the Instapaper JSON API.

Orchestrates transport, retry policy, and bookmark parsing to fetch
articles page by page.
"""

import logging
import os
import re
from typing import Any, cast

from requests.exceptions import ConnectionError, HTTPError, Timeout

from ..constants import (
    INSTAPAPER_BOOKMARKS_URL,
    SECTION_FOLDER,
    SECTION_HOME,
    SORT_NEWEST,
    SPECIAL_SECTIONS,
)
from ..exceptions import ApiParseError, InstapaperAPIError
from . import parser
from .retry import RetryPolicy
from .transport import (
    DEFAULT_REQUEST_TIMEOUT,
    DEFAULT_USER_AGENT,
    ENV_USER_AGENT,
    HttpClient,
    build_headers,
    fetch_form_key,
)


class InstapaperClient:
    """A client for interacting with the Instapaper JSON API to fetch articles."""

    # Environment variable names
    ENV_MAX_RETRIES = "MAX_RETRIES"
    ENV_BACKOFF_FACTOR = "BACKOFF_FACTOR"
    ENV_USER_AGENT = ENV_USER_AGENT  # re-exported from transport for convenience

    # Default values
    DEFAULT_MAX_RETRIES = RetryPolicy.DEFAULT_MAX_RETRIES
    DEFAULT_BACKOFF_FACTOR = RetryPolicy.DEFAULT_BACKOFF_FACTOR
    DEFAULT_REQUEST_TIMEOUT = DEFAULT_REQUEST_TIMEOUT
    DEFAULT_PAGE_START = 1

    # URL validation
    URL_SAFE_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")

    # Default User-Agent (see transport.DEFAULT_USER_AGENT for maintenance notes)
    DEFAULT_USER_AGENT = DEFAULT_USER_AGENT

    # Maps folder ids to special section types (liked, archive, etc.)
    SPECIAL_SECTIONS = SPECIAL_SECTIONS

    def __init__(
        self,
        http_client: HttpClient,
        form_key: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """Initializes the client with an HTTP client."""
        self.http_client = http_client
        self._form_key: str | None = form_key
        self.user_agent = self._resolve_user_agent(user_agent)
        self.retry_policy = RetryPolicy.from_env()

        logging.debug("Using Instapaper API User-Agent: %s", self.user_agent)

    def _resolve_user_agent(self, user_agent: str | None) -> str:
        """Resolve the User-Agent, falling back to env or default."""
        if user_agent is None:
            return os.getenv(self.ENV_USER_AGENT) or DEFAULT_USER_AGENT
        if not user_agent.strip():
            logging.warning(
                "Empty user_agent provided; using the default User-Agent instead."
            )
            return DEFAULT_USER_AGENT
        return user_agent

    @property
    def form_key(self) -> str | None:
        """The cached x-form-key, or None if not yet fetched."""
        return self._form_key

    # -- max_retries / backoff_factor delegating properties --

    @property
    def max_retries(self) -> int:
        return self.retry_policy.max_retries

    @max_retries.setter
    def max_retries(self, value: int) -> None:
        self.retry_policy.max_retries = value

    @property
    def backoff_factor(self) -> float:
        return self.retry_policy.backoff_factor

    @backoff_factor.setter
    def backoff_factor(self, value: float) -> None:
        self.retry_policy.backoff_factor = value

    def _fetch_form_key(self) -> None:
        """Fetches the form_key from /data/user_session if not already cached."""
        if self._form_key:
            return
        fetched = fetch_form_key(self.http_client, self.user_agent)
        if fetched:
            self._form_key = fetched

    def _get_headers(self) -> dict[str, str]:
        """Builds the headers dict for API requests, including x-form-key."""
        return build_headers(self.user_agent, self._form_key)

    def _build_request_params(
        self, page: int, folder_info: dict[str, str] | None
    ) -> dict[str, Any]:
        """Builds query parameters for the bookmarks API request."""
        folder_id = (folder_info or {}).get("id")
        section_type = (
            self.SPECIAL_SECTIONS.get(folder_id)
            if folder_id in self.SPECIAL_SECTIONS
            else (SECTION_FOLDER if folder_id else SECTION_HOME)
        )

        params: dict[str, Any] = {
            "section_type": section_type,
            "page": page,
            "sort": SORT_NEWEST,
        }
        if section_type == SECTION_FOLDER and folder_id:
            params["folder_id"] = folder_id
        return params

    def _parse_bookmarks(
        self, bookmarks: list[dict[str, Any]], add_article_preview: bool
    ) -> list[dict[str, Any]]:
        """Delegated to parser.parse_bookmarks for backward compatibility."""
        return parser.parse_bookmarks(bookmarks, add_article_preview)

    def get_articles(
        self,
        page: int = DEFAULT_PAGE_START,
        folder_info: dict[str, str] | None = None,
        add_article_preview: bool = False,
    ) -> tuple[list[dict[str, str]], bool]:
        """Fetches a single page of articles via the JSON API.

        Args:
            page: The page number to fetch.
            folder_info: A dictionary containing 'id' and 'slug' of the folder to fetch articles from.
            add_article_preview: Whether to include the article preview (maps to JSON 'description').

        Returns:
            A tuple containing:
            - A list of article data (dictionaries with id, title, url, and optional fields).
            - A boolean indicating if there is a next page.
        """
        params = self._build_request_params(page, folder_info)
        last_exception: Exception | None = None

        for attempt in range(self.retry_policy.max_retries):
            try:
                if not self._form_key:
                    self._fetch_form_key()

                headers = self._get_headers()
                response = self.http_client.get(
                    INSTAPAPER_BOOKMARKS_URL,
                    params=params,
                    headers=headers,
                    timeout=DEFAULT_REQUEST_TIMEOUT,
                )
                response.raise_for_status()

                data = response.json()
                if "bookmarks" not in data:
                    raise InstapaperAPIError(
                        "Invalid JSON response from Instapaper API."
                    )

                bookmarks = data.get("bookmarks", [])
                has_more = data.get("has_more", False)

                articles = self._parse_bookmarks(bookmarks, add_article_preview)
                return articles, has_more

            except HTTPError as e:
                last_exception = e
                headers = cast("dict[str, str]", e.response.headers)
                if self.retry_policy.handle_http_error(
                    attempt, e.response.status_code, headers
                ):
                    continue  # Retry if the handler decided to wait
                else:
                    raise e  # Re-raise if the error is unrecoverable

            except (
                ConnectionError,
                Timeout,
            ) as e:
                last_exception = e
                self.retry_policy.wait_for_retry(
                    attempt,
                    f"Network error ({type(e).__name__})",
                )

            except InstapaperAPIError as e:
                logging.error("API response error: %s", e)
                raise
            except ValueError as e:
                logging.error("API response error: %s", e)
                raise ApiParseError(f"API response error: {e}")
            except Exception as e:
                last_exception = e
                self.retry_policy.wait_for_retry(
                    attempt,
                    "Scraping failed after multiple retries for an unknown reason.",
                )

        logging.error("All %d retries failed.", self.retry_policy.max_retries)
        if last_exception:
            raise last_exception
        raise Exception("Scraping failed after multiple retries for an unknown reason.")

    def get_all_articles(
        self,
        limit: int | None = None,
        folder_info: dict[str, str] | None = None,
        add_article_preview: bool = False,
    ) -> list[dict[str, str]]:
        """Iterates through pages and fetches articles up to a specified limit.

        Args:
            limit: The maximum number of pages to scrape. If None, scrapes all pages.
            folder_info: A dictionary containing 'id' and 'slug' of the folder to fetch articles from.
            add_article_preview: Whether to include the article preview.
        """
        all_articles: list[dict[str, str]] = []
        page = self.DEFAULT_PAGE_START
        has_more = True
        while has_more:
            if limit is not None and page > limit:
                logging.info("Reached page limit of %d.", limit)
                break

            logging.info("Scraping page %d...", page)
            data, has_more = self.get_articles(
                page=page,
                folder_info=folder_info,
                add_article_preview=add_article_preview,
            )
            if data:
                all_articles.extend(data)
            page += 1
        return all_articles
