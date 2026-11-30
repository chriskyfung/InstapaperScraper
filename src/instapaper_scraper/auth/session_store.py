"""Encrypted session persistence: key management, file I/O, v1/v2 parsing.

Handles reading/writing the encrypted session file, cookie payload
parsing (v2 JSON and v1 legacy line format), atomic writes with fsync,
disk round-trip verification, and masked session dumps.
"""

import json
import logging
import os
import stat
from http.cookiejar import Cookie
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet

# --- Constants ---

# Storage format v2: a JSON payload (robust against special characters
# in cookie values). v1 was the legacy "name:value:domain" line format.
SESSION_FORMAT_VERSION = 2
COOKIE_PART_COUNT = 3
# Cookies required for a valid Instapaper session.
REQUIRED_COOKIES = {"pfus", "pfps", "pfhs"}
# XSRF cookie name (shared with the login client).
XSRF_COOKIE_NAME = "_xsrf"

# --- Log messages ---

LOG_LEGACY_SESSION_FORMAT = (
    "Session file uses the legacy line format; it will be upgraded "
    "to JSON on the next save."
)
LOG_MALFORMED_COOKIE_LINE = (
    "Skipping malformed cookie line in session file (expected name:value:domain)."
)
LOG_MALFORMED_COOKIE_ENTRY = "Skipping malformed cookie entry in v2 session payload."
LOG_SAVE_VERIFY_FAILED = (
    "Post-save self-check failed: the session file does not read back "
    "identically. The stored session may be corrupted."
)
LOG_SESSION_LOAD_ERROR = "Could not load session from {session_file}: {e}."
LOG_SESSION_LOAD_SUCCESS = "Successfully logged in using the loaded session data."
LOG_SESSION_LOAD_FAILED = "Session loaded but verification failed."
LOG_NO_KNOWN_COOKIE_TO_SAVE = "Could not find a known session cookie to save."
LOG_SAVED_SESSION = "Saved encrypted session to {session_file}."


# --- Log redaction helper ---


def _mask_cookie_header(header: str) -> str:
    """Mask cookie values in a Cookie header for safe logging.

    Values longer than 8 characters become name=abcd...wxyz; shorter ones
    are fully redacted. Tokens without an '=' separator are kept as-is.
    """
    parts = []
    for pair in header.split("; "):
        name, separator, value = pair.partition("=")
        if not separator:
            parts.append(name)
        elif len(value) <= 8:
            parts.append(f"{name}=<redacted>")
        else:
            parts.append(f"{name}={value[:4]}...{value[-4:]}")
    return "; ".join(parts)


# --- Encryption helper ---


def get_encryption_key(key_file: str | Path) -> bytes:
    """Load the encryption key from a file or generate a new one.

    Sets strict file permissions (owner read/write only) for the key file.
    """
    key_path = Path(key_file)
    key_path.parent.mkdir(parents=True, exist_ok=True)

    if key_path.exists():
        with open(key_path, "rb") as f:
            key = f.read()
    else:
        key = Fernet.generate_key()
        with open(key_path, "wb") as f:
            f.write(key)
        os.chmod(key_path, stat.S_IRUSR | stat.S_IWUSR)
        logging.info("Generated new encryption key at %s.", key_path)
    return key


# --- Session store ---


class SessionStore:
    """Encrypted session persistence on disk.

    Responsible only for encrypting/decrypting cookie payloads, atomic
    file writes, v1/v2 format parsing, and masked dumps.  It does not
    perform network requests or cookie-jar manipulation.
    """

    def __init__(self, session_file: str | Path, key_file: str | Path) -> None:
        self.session_file = Path(session_file)
        self.key_file = Path(key_file)
        self.key = get_encryption_key(key_file)
        self.fernet = Fernet(self.key)

    # -- loading --

    def load_cookies(self) -> list[dict[str, Any]]:
        """Decrypt and parse the session file into a list of cookie dicts.

        Returns an empty list if the file does not exist.  Raises if the
        file cannot be decrypted or parsed.  Callers are responsible for
        setting cookies on the session jar.
        """
        if not self.session_file.exists():
            return []

        with open(self.session_file, "rb") as f:
            encrypted_data = f.read()

        decrypted_data = self.fernet.decrypt(encrypted_data).decode("utf-8")
        return self._parse_payload(decrypted_data)

    def _parse_payload(self, decrypted_data: str) -> list[dict[str, Any]]:
        """Parse a decrypted session payload into cookie dicts.

        Supports the v2 JSON format and falls back to the v1 legacy
        "name:value:domain" line format for backward compatibility.
        """
        try:
            payload = json.loads(decrypted_data)
        except ValueError:
            payload = None

        if isinstance(payload, dict) and isinstance(payload.get("cookies"), list):
            cookies_v2: list[dict[str, Any]] = []
            for cookie in payload["cookies"]:
                if not isinstance(cookie, dict):
                    logging.warning(LOG_MALFORMED_COOKIE_ENTRY)
                    continue

                name = cookie.get("name")
                value = cookie.get("value")
                domain = cookie.get("domain")
                if not all(isinstance(field, str) for field in (name, value, domain)):
                    # Skip the entry, not the file: one malformed
                    # non-auth cookie must not destroy a valid session.
                    logging.warning(LOG_MALFORMED_COOKIE_ENTRY)
                    continue

                cookies_v2.append(
                    {
                        "name": name,
                        "value": value,
                        "domain": domain,
                        "path": cookie.get("path", "/"),
                        "secure": bool(cookie.get("secure", False)),
                    }
                )
            return cookies_v2

        # Legacy v1 line format.
        logging.info(LOG_LEGACY_SESSION_FORMAT)
        cookies: list[dict[str, Any]] = []
        for line in decrypted_data.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(":", 2)
            if len(parts) == COOKIE_PART_COUNT:
                name, value, domain = parts
                cookies.append({"name": name, "value": value, "domain": domain})
            else:
                logging.warning(LOG_MALFORMED_COOKIE_LINE)
        return cookies

    # -- saving --

    def save_cookies(self, jar_cookies: list[Cookie], parse_func: Any = None) -> None:
        """Persist cookie jar to the encrypted session file.

        Writes atomically (temp file, fsync, chmod, os.replace), then
        performs a disk round-trip self-check.
        """
        if not jar_cookies:
            logging.warning(LOG_NO_KNOWN_COOKIE_TO_SAVE)
            return

        cookies_payload = [
            {
                "name": cookie.name,
                "value": cookie.value,
                "domain": cookie.domain,
                "path": cookie.path,
                "secure": bool(cookie.secure),
            }
            for cookie in jar_cookies
        ]
        payload = json.dumps(
            {"version": SESSION_FORMAT_VERSION, "cookies": cookies_payload}
        )
        encrypted_data = self.fernet.encrypt(payload.encode("utf-8"))

        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = self.session_file.with_suffix(self.session_file.suffix + ".tmp")
        try:
            with open(tmp_file, "wb") as f:
                f.write(encrypted_data)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp_file, stat.S_IRUSR | stat.S_IWUSR)
            os.replace(tmp_file, self.session_file)
        finally:
            tmp_file.unlink(missing_ok=True)

        logging.info(LOG_SAVED_SESSION.format(session_file=self.session_file))
        self.verify_saved(cookies_payload, parse_func=parse_func)

    def verify_saved(
        self,
        cookies_payload: list[dict[str, Any]],
        parse_func: Any = None,
    ) -> None:
        """Disk round-trip self-check: re-read from disk and compare."""
        parse_func = parse_func or self._parse_payload
        try:
            encrypted_on_disk = self.session_file.read_bytes()
            decrypted = self.fernet.decrypt(encrypted_on_disk).decode("utf-8")
            read_back = parse_func(decrypted)

            def key(cookie: dict[str, Any]) -> tuple[str, str, str]:
                return (
                    cookie["name"],
                    cookie.get("domain", ""),
                    cookie.get("path", "/"),
                )

            if sorted(cookies_payload, key=key) != sorted(read_back, key=key):
                logging.warning(LOG_SAVE_VERIFY_FAILED)
        except Exception as e:
            logging.warning(
                "Post-save self-check could not run: %s. The stored session "
                "may be corrupted.",
                e,
            )

    # -- dump --

    def dump(self) -> list[str]:
        """Return masked one-line summaries of stored session cookies."""
        if not self.session_file.exists():
            return [f"<no session file at {self.session_file}>"]
        try:
            with open(self.session_file, "rb") as f:
                encrypted_data = f.read()
            decrypted = self.fernet.decrypt(encrypted_data).decode("utf-8")
            cookies = self._parse_payload(decrypted)
        except Exception as e:
            return [f"<could not read session file ({type(e).__name__}): {e}>"]
        if not cookies:
            return ["<session file contains no cookies>"]
        return [
            f"{cookie['name']}={self._mask(cookie['value'])} ({cookie['domain']})"
            for cookie in cookies
        ]

    @staticmethod
    def _mask(value: str) -> str:
        if not value:
            return "<empty>"
        if len(value) <= 8:
            return "*" * len(value)
        return f"{value[:4]}...{value[-4:]}"
