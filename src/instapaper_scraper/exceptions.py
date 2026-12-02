class InstapaperAPIError(Exception):
    """Raised when the Instapaper JSON API returns an error response."""


class SessionLogoutError(OSError):
    """Raised when a stored session file (or key file) cannot be deleted.

    Distinct from the idempotent no-op case where no session exists, so
    callers can tell a genuine filesystem failure apart from a harmless
    "nothing to remove" outcome.
    """


class ApiResponseError(InstapaperAPIError):
    """Raised when the Instapaper JSON API returns an unexpected response."""


class ApiParseError(ApiResponseError):
    """Raised when the Instapaper JSON API response cannot be parsed."""


class ApiNetworkError(ApiResponseError):
    """Raised when a network error occurs while contacting the Instapaper API."""


class ServiceError(Exception):
    """Base class for all errors raised by the ScrapeService application layer.

    Distinct from the infrastructure exceptions in this module
    (InstapaperAPIError, SessionLogoutError, etc.) so the CLI layer can
    catch service-layer failures separately from transport or session errors.
    """


class AuthenticationError(ServiceError):
    """Raised when authentication (session load or credential login) fails."""


class FolderResolutionError(ServiceError):
    """Raised when a folder cannot be resolved from CLI args or config."""


class ScrapeError(ServiceError):
    """Raised when article scraping fails after retries are exhausted."""


class OutputError(ServiceError):
    """Raised when saving scraped articles to disk fails."""
