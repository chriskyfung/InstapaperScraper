"""HTTP transport for the Instapaper JSON API.

Handles header construction (including x-form-key and User-Agent) and
form-key fetching from /data/user_session.

Also defines the :class:`HttpClient` protocol and the
:class:`RequestsHttpClient` adapter so that the API layer does not
depend on :class:`requests.Session` directly.
"""

import logging
from typing import Any, Protocol, cast, runtime_checkable

import requests

from ..constants import INSTAPAPER_USER_SESSION_URL, XHR_HEADERS

# --- Constants ---

# Headers mirroring the browser's XHR when calling /data/* endpoints.
API_HEADERS = {
    "accept": "*/*",
    "content-type": "application/json",
    "x-requested-with": "XMLHttpRequest",
}

DEFAULT_REQUEST_TIMEOUT = 30

ENV_USER_AGENT = "INSTAPAPER_USER_AGENT"

# A browser-like User-Agent; the default python-requests UA can be
# rejected by anti-bot layers on the /data/* endpoints. Chrome on
# Windows is used as a neutral, statistically common fingerprint.
# Override via the INSTAPAPER_USER_AGENT env var or the user_agent
# constructor argument.
#
# MAINTENANCE: Chrome/152 was current stable as of 2026-08 (verified
# via https://endoflife.date/api/chrome.json). Chrome ships a new
# major version roughly every 4 weeks. If this string becomes more
# than ~6 months old, check the latest stable major at that URL and
# bump the version here. A stale-but-plausible (older) version is
# acceptable; a *future*-dated one is a strong bot signal and must
# never be used.
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36"
)


# --- HTTP client abstraction ---


@runtime_checkable
class HttpResponse(Protocol):
    """Protocol for HTTP responses used by the API layer.

    :class:`requests.Response` satisfies this protocol structurally.
    """

    status_code: int

    @property
    def ok(self) -> bool: ...

    headers: Any

    def json(self) -> Any: ...

    @property
    def content(self) -> bytes: ...

    @property
    def text(self) -> str: ...

    @property
    def url(self) -> str: ...

    def raise_for_status(self) -> None: ...


@runtime_checkable
class HttpClient(Protocol):
    """Protocol for HTTP clients used by the API layer.

    Implementations wrap a concrete HTTP library (requests, httpx, ...)
    so that :class:`~instapaper_scraper.api.client.InstapaperClient`
    and transport code do not depend on :class:`requests.Session`
    directly.  This makes unit tests use fakes instead of
    ``requests_mock`` for transport.
    """

    def get(
        self,
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpResponse: ...

    def post(
        self,
        url: str,
        *,
        data: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpResponse: ...


class RequestsHttpClient:
    """:class:`requests`-based implementation of :class:`HttpClient`.

    Wraps a :class:`requests.Session` and exposes its cookie jar so that
    components that need cookie access (e.g. auth) can still reach it.
    """

    def __init__(self, session: requests.Session) -> None:
        self._session = session
        # Expose the underlying cookie jar for components that need it.
        self.cookies = session.cookies

    def get(
        self,
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpResponse:
        return self._session.get(url, params=params, headers=headers, timeout=timeout)

    def post(
        self,
        url: str,
        *,
        data: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpResponse:
        return self._session.post(url, data=data, headers=headers, timeout=timeout)


# --- Header construction ---


def build_headers(user_agent: str, form_key: str | None = None) -> dict[str, str]:
    """Builds the headers dict for API requests, including x-form-key."""
    headers = dict(API_HEADERS)
    headers["User-Agent"] = user_agent
    if form_key:
        headers["x-form-key"] = form_key
    return headers


# --- Form key fetching ---


def fetch_form_key(client: HttpClient, user_agent: str) -> str | None:
    """Fetches the form_key from /data/user_session if not already cached.

    Returns the form_key string, or None if it could not be fetched.
    """
    headers = dict(XHR_HEADERS)
    headers["User-Agent"] = user_agent

    try:
        response = client.get(
            INSTAPAPER_USER_SESSION_URL,
            headers=headers,
            timeout=DEFAULT_REQUEST_TIMEOUT,
        )
        if response.ok:
            try:
                data = response.json()
                form_key = data.get("user", {}).get("form_key")
                if form_key:
                    return cast("str", form_key)
            except ValueError:
                logging.warning("Invalid JSON response from Instapaper API.")
        else:
            logging.warning(
                "User session request failed with status %s.",
                response.status_code,
            )
    except requests.RequestException as e:
        logging.warning("Failed to fetch user session: %s", e)
    return None
