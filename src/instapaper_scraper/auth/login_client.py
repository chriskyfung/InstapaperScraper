"""Credential-based login: CSRF preflight + login POST.

Handles the Instapaper login flow: fetching the CSRF token via a preflight
GET to the login page, then submitting username/password credentials.
"""

import getpass
import logging
import os
from typing import Any

from ..constants import (
    INSTAPAPER_BASE_URL,
    INSTAPAPER_PASSWORD_ENV,
    INSTAPAPER_USERNAME_ENV,
    REQUIRED_COOKIES,
    XSRF_COOKIE_NAME,
)

# --- Constants ---

INSTAPAPER_LOGIN_URL = f"{INSTAPAPER_BASE_URL}/user/login"
REQUEST_TIMEOUT = 10

PROMPT_USERNAME = "Enter your Instapaper username: "
PROMPT_PASSWORD = "Enter your Instapaper password:"

LOGIN_SUCCESS_PATH = "/home"

# --- Log messages ---

LOG_NO_VALID_SESSION = "No valid session found. Please log in."
LOG_LOGIN_SUCCESS = "Login successful."
LOG_LOGIN_FAILED = "Login failed. Please check your credentials."
LOG_CSRF_FETCH_NETWORK_FAILED = (
    "Could not fetch login page for CSRF token (network error): {e}"
)
LOG_CSRF_FETCH_FORBIDDEN = (
    "Could not fetch login page for CSRF token: server returned 403 Forbidden."
)


# --- Login client ---


class LoginClient:
    """Handles credential-based authentication against Instapaper."""

    def __init__(
        self,
        session: Any,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        self.session = session
        self.username = username
        self.password = password

    def login(
        self,
        username: str | None = None,
        password: str | None = None,
    ) -> bool:
        """Log in with credentials, returning True on success.

        Prompts interactively if username/password were not provided.
        Accepts optional overrides so callers can pass current values
        (e.g. authenticator.username/password set after construction).
        """
        logging.info(LOG_NO_VALID_SESSION)
        username = username or self.username or os.getenv(INSTAPAPER_USERNAME_ENV)
        password = password or self.password or os.getenv(INSTAPAPER_PASSWORD_ENV)

        if not username or not password:
            username = input(PROMPT_USERNAME)
            password = getpass.getpass(PROMPT_PASSWORD)

        # Preflight GET to obtain the _xsrf cookie Instapaper now requires
        # on the login POST body; without it the server returns 403.
        ok, xsrf = self._fetch_csrf_token()
        if not ok:
            return False

        login_payload: dict[str, str] = {
            "username": username,
            "password": password,
            "keep_logged_in": "yes",
        }
        if xsrf:
            login_payload[XSRF_COOKIE_NAME] = xsrf

        login_response = self.session.post(
            INSTAPAPER_LOGIN_URL,
            data=login_payload,
            timeout=REQUEST_TIMEOUT,
        )
        # Clear sensitive credential material from memory after the POST.
        login_payload.clear()

        required_cookies = REQUIRED_COOKIES
        found_cookies = {c.name for c in self.session.cookies}

        if LOGIN_SUCCESS_PATH in login_response.url and required_cookies.issubset(
            found_cookies
        ):
            logging.info(LOG_LOGIN_SUCCESS)
            # Clear sensitive credential material from memory after use.
            self.password = None
            return True
        else:
            logging.error(LOG_LOGIN_FAILED)
            return False

    def _fetch_csrf_token(self) -> tuple[bool, str | None]:
        """Fetch the CSRF token via a preflight GET to the login page.

        Returns:
            A tuple of (success, token). On success the token may still be
            None if the server did not set the cookie.
        """
        try:
            response = self.session.get(INSTAPAPER_LOGIN_URL, timeout=REQUEST_TIMEOUT)
        except Exception as e:
            logging.error(LOG_CSRF_FETCH_NETWORK_FAILED.format(e=e))
            return False, None

        if response.status_code == 403:
            logging.error(LOG_CSRF_FETCH_FORBIDDEN)
            return False, None

        token = self.session.cookies.get(XSRF_COOKIE_NAME)
        return True, token
