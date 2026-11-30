"""Session verification via /data/user_session.

Provides two verification strategies: a normal request using the session's
cookie jar, and a fallback minimal-cookie request that replicates the
known-good browser request (pfus/pfps/pfhs only).
"""

import logging
from http.cookiejar import Cookie
from typing import Any, cast

import requests

from ..constants import INSTAPAPER_USER_SESSION_URL, XHR_HEADERS
from .session_store import _mask_cookie_header

# --- Constants ---

REQUEST_TIMEOUT = 10

# --- Log messages ---

LOG_SESSION_VERIFY_NON_OK = (
    "Session verification failed: /data/user_session returned status {status_code}."
)
LOG_SESSION_VERIFY_NOT_JSON = (
    "Session verification failed: /data/user_session did not return JSON."
)
LOG_SESSION_VERIFY_NO_USER = (
    "Session verification failed: no user object in /data/user_session response."
)
LOG_SESSION_RETRY_MINIMAL = (
    "Retrying session verification with minimal cookie set "
    "(pfus/pfps/pfhs only), mirroring the browser request."
)
LOG_SESSION_MINIMAL_OK = (
    "Session verified with minimal cookie set; the full cookie jar "
    "(e.g. a stale _xsrf) may be interfering with /data endpoints."
)
LOG_SESSION_MINIMAL_NO_COOKIES = (
    "Cannot retry verification: none of the required auth cookies "
    "(pfus/pfps/pfhs) are present."
)
LOG_VERIFY_DEBUG = (
    "Verification attempt: url=%s status=%s content_type=%s "
    "body_bytes=%s cookies_sent=%s"
)
LOG_SESSION_NO_FORM_KEY = (
    "form_key not present in user_session payload; client will fetch it on first use."
)
LOG_SESSION_VERIFY_FAILED = "Session verification request failed: {e}"

REQUIRED_COOKIES = {"pfus", "pfps", "pfhs"}


# --- Session verifier ---


class SessionVerifier:
    """Verifies session validity via /data/user_session.

    Two attempts are made:
    1. Normal session request (full cookie jar, XHR headers).
    2. Fallback retry with only pfus/pfps/pfhs cookies via an explicit
       Cookie header, bypassing cookie-jar interference.

    On success, captures the form_key from the payload.
    """

    def __init__(self, session: Any) -> None:
        self.session = session
        self.form_key: str | None = None

    def verify(self) -> bool:
        """Check if the current session is valid via /data/user_session.

        Returns True if either the normal or minimal-cookie request
        yields a valid user object.
        """
        self.form_key = None

        response = self._user_session_request()
        if response is not None and self._parse_verification(response):
            return True

        if response is not None:
            logging.warning(LOG_SESSION_RETRY_MINIMAL)
            minimal_response = self._minimal_user_session_request()
            if minimal_response is not None:
                if self._parse_verification(minimal_response):
                    logging.info(LOG_SESSION_MINIMAL_OK)
                    return True
        return False

    def _user_session_request(self) -> requests.Response | None:
        """Normal verification request using the session's cookie jar."""
        try:
            response = self.session.get(
                INSTAPAPER_USER_SESSION_URL,
                headers=XHR_HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as e:
            logging.error(LOG_SESSION_VERIFY_FAILED.format(e=e))
            return None
        self._log_verification_attempt(response)
        return cast("requests.Response", response)

    def _minimal_user_session_request(self) -> requests.Response | None:
        """Fallback verification request with only the pf* auth cookies.

        Replicates the known-good curl exactly: an explicit Cookie header
        (which requests preserves as-is) with just pfus/pfps/pfhs. A bare
        PreparedRequest is sent via the session's adapter so the cookie jar
        cannot merge any other cookies into the header.
        """
        cookie_header = self._minimal_cookie_header()
        if not cookie_header:
            logging.error(LOG_SESSION_MINIMAL_NO_COOKIES)
            return None

        headers = dict(XHR_HEADERS)
        headers["Cookie"] = cookie_header
        try:
            request = requests.Request(
                "GET", INSTAPAPER_USER_SESSION_URL, headers=headers
            ).prepare()
            response = self.session.send(request, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as e:
            logging.error(LOG_SESSION_VERIFY_FAILED.format(e=e))
            return None
        self._log_verification_attempt(response)
        return cast("requests.Response", response)

    def _minimal_cookie_header(self) -> str | None:
        """Build a Cookie header from only the required auth cookies."""
        values: dict[str, str] = {}
        jar = cast("list[Cookie]", list(self.session.cookies))
        for cookie in jar:
            if cookie.name in REQUIRED_COOKIES:
                values[cookie.name] = cookie.value if cookie.value is not None else ""
        if not values:
            return None
        return "; ".join(f"{name}={values[name]}" for name in sorted(values))

    def _log_verification_attempt(self, response: requests.Response) -> None:
        """Log request/response details of a verification attempt.

        Cookie values are masked and the response body is never logged.
        """
        cookie_header = response.request.headers.get("Cookie")
        masked_cookies = (
            _mask_cookie_header(cookie_header) if cookie_header else "<none>"
        )
        logging.debug(
            LOG_VERIFY_DEBUG,
            response.request.url,
            response.status_code,
            response.headers.get("content-type"),
            len(response.content),
            masked_cookies,
        )

    def _parse_verification(self, response: requests.Response) -> bool:
        """Interpret a /data/user_session response for session validity."""
        if not response.ok:
            logging.error(
                LOG_SESSION_VERIFY_NON_OK.format(status_code=response.status_code)
            )
            return False

        try:
            data = response.json()
        except ValueError:
            logging.error(LOG_SESSION_VERIFY_NOT_JSON)
            return False

        user = data.get("user") if isinstance(data, dict) else None
        if not isinstance(user, dict):
            logging.error(LOG_SESSION_VERIFY_NO_USER)
            return False

        self.form_key = user.get("form_key")
        if not self.form_key:
            logging.debug(LOG_SESSION_NO_FORM_KEY)
        return True
