"""InstapaperAuthenticator facade — orchestrates session storage, login,
and verification components.

Public API is backward-compatible with the original monolithic auth.py:
InstapaperAuthenticator(session, session_file, key_file, username, password)
with login(), logout(), force_login(), dump_session(), and form_key.

Credentials may be provided via constructor arguments, the INSTAPAPER_USERNAME
and INSTAPAPER_PASSWORD environment variables, or interactive prompting.
CLI flags take precedence over environment variables.
"""

import logging
from http.cookiejar import Cookie
from pathlib import Path
from typing import Any, cast

import requests

from ..exceptions import SessionLogoutError
from .login_client import LoginClient
from .session_store import SessionStore
from .session_verifier import SessionVerifier

# --- Log messages ---

LOG_FORCE_LOGIN = "Discarding stored session and forcing a fresh credential login."
LOG_LOGOUT_REMOVED_SESSION = "Removed stored session file {session_file}."
LOG_LOGOUT_REMOVED_KEY = "Removed session key file {key_file}."
LOG_LOGOUT_NO_SESSION = "No stored session found at {session_file}; nothing to remove."


class InstapaperAuthenticator:
    """Orchestrates session storage, credential login, and verification.

    Delegates to collaborating components:
    - SessionStore: encrypted session file persistence
    - LoginClient: credential-based login (CSRF + POST)
    - SessionVerifier: /data/user_session verification
    """

    def __init__(
        self,
        session: requests.Session,
        session_file: str | Path,
        key_file: str | Path,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        self.session = session
        self.session_file = Path(session_file)
        self.key_file = Path(key_file)
        self.session_store = SessionStore(session_file, key_file)
        self.login_client = LoginClient(session, username, password)
        self.session_verifier = SessionVerifier(session)
        # Captured from /data/user_session during verification; handed to
        # the API client so it does not need to re-fetch it.
        self.form_key: str | None = None
        # Credentials — kept as authenticator attributes so tests and
        # callers can read/set them before login.
        self.username = username
        self.password = password

    # -- public API --

    def login(self) -> bool:
        """Handle the complete login process.

        1. Tries to load an existing session.
        2. If that fails, prompts for credentials and logs in.
        3. Saves the new session.
        """
        if self._load_session():
            return True

        if self._login_with_credentials():
            self._save_session()
            # Clear sensitive credential material from memory after use.
            self.password = None
            return True

        return False

    def logout(self, purge_key: bool = False) -> bool:
        """Delete the stored session file, and optionally the key file.

        Idempotent: calling with no stored session is a no-op.
        """
        self.session.cookies.clear()
        removed = False
        if self.session_file.exists():
            try:
                self.session_file.unlink()
            except OSError as exc:
                logging.error(
                    "Failed to remove stored session file %s: %s",
                    self.session_file,
                    exc,
                )
                raise SessionLogoutError(
                    f"Failed to remove stored session file {self.session_file}: {exc}"
                ) from exc
            logging.info(
                LOG_LOGOUT_REMOVED_SESSION.format(session_file=self.session_file)
            )
            removed = True
        else:
            logging.info(LOG_LOGOUT_NO_SESSION.format(session_file=self.session_file))

        if purge_key and self.key_file.exists():
            try:
                self.key_file.unlink()
            except OSError as exc:
                logging.error(
                    "Failed to remove session key file %s: %s",
                    self.key_file,
                    exc,
                )
                raise SessionLogoutError(
                    f"Failed to remove session key file {self.key_file}: {exc}"
                ) from exc
            logging.info(LOG_LOGOUT_REMOVED_KEY.format(key_file=self.key_file))
        return removed

    def force_login(self) -> bool:
        """Discard any stored session and perform a fresh credential login."""
        logging.info(LOG_FORCE_LOGIN)
        self.logout()
        return self.login()

    def dump_session(self) -> list[str]:
        """Return masked one-line summaries of stored session cookies."""
        return self.session_store.dump()

    # -- internal --

    def _load_session(self) -> bool:
        """Try to load and verify a session from the session file."""
        if not self.session_file.exists():
            return False

        logging.info("Loading encrypted session from %s...", self.session_file)
        try:
            cookies = self.session_store.load_cookies()

            for cookie in cookies:
                self.session.cookies.set(
                    cookie["name"],
                    cookie["value"],
                    domain=cookie["domain"],
                    path=cookie.get("path", "/"),
                    secure=cookie.get("secure", False),
                )

            if self.session.cookies and self.session_verifier.verify():
                self.form_key = self.session_verifier.form_key
                logging.info("Successfully logged in using the loaded session data.")
                return True
            else:
                logging.warning("Session loaded but verification failed.")
                self.session.cookies.clear()
                return False

        except Exception as e:
            logging.warning("Could not load session from %s: %s.", self.session_file, e)
            self.session_file.unlink(missing_ok=True)
            return False

    def _save_session(self) -> None:
        """Save the current session cookies to the encrypted file."""
        jar_cookies = cast("list[Cookie]", list(self.session.cookies))
        self.session_store.save_cookies(
            jar_cookies, parse_func=self._parse_session_payload
        )

    # -- backward-compatible delegations (tests access these internals) --

    @property
    def fernet(self) -> Any:
        """Delegated to SessionStore for backward compatibility."""
        return self.session_store.fernet

    @property
    def key(self) -> bytes:
        """Delegated to SessionStore for backward compatibility."""
        return self.session_store.key

    def _login_with_credentials(self) -> bool:
        """Delegated to LoginClient for backward compatibility."""
        return self.login_client.login(self.username, self.password)

    def _parse_session_payload(self, decrypted_data: str) -> list[dict[str, Any]]:
        """Delegated to SessionStore for backward compatibility."""
        return self.session_store._parse_payload(decrypted_data)

    # -- verification delegations --

    def _verify_session(self) -> bool:
        """Delegated to SessionVerifier for backward compatibility."""
        result = self.session_verifier.verify()
        self.form_key = self.session_verifier.form_key
        return result

    def _user_session_request(self) -> requests.Response | None:
        """Delegated to SessionVerifier for backward compatibility."""
        return self.session_verifier._user_session_request()

    def _minimal_user_session_request(self) -> requests.Response | None:
        """Delegated to SessionVerifier for backward compatibility."""
        return self.session_verifier._minimal_user_session_request()

    def _minimal_cookie_header(self) -> str | None:
        """Delegated to SessionVerifier for backward compatibility."""
        return self.session_verifier._minimal_cookie_header()

    def _log_verification_attempt(self, response: requests.Response) -> None:
        """Delegated to SessionVerifier for backward compatibility."""
        self.session_verifier._log_verification_attempt(response)

    def _parse_verification(self, response: requests.Response) -> bool:
        """Delegated to SessionVerifier for backward compatibility."""
        return self.session_verifier._parse_verification(response)

    def _verify_saved_session(self, cookies_payload: list[dict[str, Any]]) -> None:
        """Delegated to SessionStore for backward compatibility."""
        self.session_store.verify_saved(cookies_payload)

    # -- login delegations --

    def _fetch_csrf_token(self) -> tuple[bool, str | None]:
        """Delegated to LoginClient for backward compatibility."""
        return self.login_client._fetch_csrf_token()
