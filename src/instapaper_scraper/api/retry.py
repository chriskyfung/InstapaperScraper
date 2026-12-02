"""Retry and backoff policy for Instapaper API requests.

Handles HTTP error classification, exponential backoff, and Retry-After
processing for 429 responses.
"""

import logging
import time
from collections.abc import Callable

# --- HTTP status constants ---

HTTP_TOO_MANY_REQUESTS = 429
HTTP_SERVER_ERROR_START = 500
HTTP_SERVER_ERROR_END = 600

# --- Environment variable names ---

ENV_MAX_RETRIES = "MAX_RETRIES"
ENV_BACKOFF_FACTOR = "BACKOFF_FACTOR"

# --- Default values ---

DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_FACTOR = 1.0


# --- Log messages ---

MSG_RATE_LIMITED_RETRY = (
    "Rate limited ({status_code}). Retrying after {wait_time} seconds."
)
MSG_RATE_LIMITED_REASON = "Rate limited ({status_code})"
MSG_REQUEST_FAILED_STATUS_REASON = "Request failed with status {status_code}"
MSG_REQUEST_FAILED_UNRECOVERABLE = (
    "Request failed with unrecoverable status code {status_code}."
)
MSG_RETRY_ATTEMPT = (
    "{reason} (attempt {attempt_num}/{max_retries}). "
    "Retrying in {sleep_time:.2f} seconds."
)
MSG_ALL_RETRIES_FAILED = "All {max_retries} retries failed."
MSG_SCRAPING_FAILED_UNKNOWN = (
    "Scraping failed after multiple retries for an unknown reason."
)


def load_max_retries() -> int:
    """Read MAX_RETRIES from env, falling back to the default."""
    import os

    try:
        return int(os.getenv(ENV_MAX_RETRIES, str(DEFAULT_MAX_RETRIES)))
    except ValueError:
        logging.warning(
            "Invalid value for %s, using default %d",
            ENV_MAX_RETRIES,
            DEFAULT_MAX_RETRIES,
        )
        return DEFAULT_MAX_RETRIES


def load_backoff_factor() -> float:
    """Read BACKOFF_FACTOR from env, falling back to the default."""
    import os

    try:
        return float(os.getenv(ENV_BACKOFF_FACTOR, str(DEFAULT_BACKOFF_FACTOR)))
    except ValueError:
        logging.warning(
            "Invalid value for %s, using default %s",
            ENV_BACKOFF_FACTOR,
            DEFAULT_BACKOFF_FACTOR,
        )
        return DEFAULT_BACKOFF_FACTOR


# --- Retry policy ---


class RetryPolicy:
    DEFAULT_MAX_RETRIES = DEFAULT_MAX_RETRIES
    DEFAULT_BACKOFF_FACTOR = DEFAULT_BACKOFF_FACTOR

    """Encapsulates retry/backoff behavior for API requests."""

    def __init__(
        self,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.sleeper = sleeper

    @classmethod
    def from_env(cls, sleeper: Callable[[float], None] = time.sleep) -> "RetryPolicy":
        """Build a RetryPolicy from environment variables."""
        return cls(
            max_retries=load_max_retries(),
            backoff_factor=load_backoff_factor(),
            sleeper=sleeper,
        )

    def wait_for_retry(self, attempt: int, reason: str) -> None:
        """Calculate and wait for an exponential backoff period."""
        sleep_time = self.backoff_factor * (2**attempt)
        logging.warning(
            MSG_RETRY_ATTEMPT.format(
                reason=reason,
                attempt_num=attempt + 1,
                max_retries=self.max_retries,
                sleep_time=sleep_time,
            )
        )
        self.sleeper(sleep_time)

    def handle_http_error(
        self, attempt: int, status_code: int, headers: dict[str, str] | None = None
    ) -> bool:
        """Handle an HTTP error and decide whether to retry.

        Returns True if a retry should be attempted, False if unrecoverable.
        """
        headers = headers or {}

        if status_code == HTTP_TOO_MANY_REQUESTS:
            wait_time_str = headers.get("Retry-After")
            try:
                wait_time = int(wait_time_str) if wait_time_str else 0
                if wait_time > 0:
                    logging.warning(
                        MSG_RATE_LIMITED_RETRY.format(
                            status_code=status_code, wait_time=wait_time
                        )
                    )
                    self.sleeper(wait_time)
                    return True
            except (ValueError, TypeError):
                pass

            self.wait_for_retry(
                attempt, MSG_RATE_LIMITED_REASON.format(status_code=status_code)
            )
            return True

        if HTTP_SERVER_ERROR_START <= status_code < HTTP_SERVER_ERROR_END:
            self.wait_for_retry(
                attempt,
                MSG_REQUEST_FAILED_STATUS_REASON.format(status_code=status_code),
            )
            return True

        if status_code == 404:
            logging.error(
                "Error 404: Not Found. This might indicate an invalid "
                "folder ID or slug."
            )
            return False

        logging.error(MSG_REQUEST_FAILED_UNRECOVERABLE.format(status_code=status_code))
        return False
