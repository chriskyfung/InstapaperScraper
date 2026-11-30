"""Application layer — ScrapeService orchestrates the scraping workflow.

The :class:`ScrapeService` is the boundary between the CLI presentation
layer and the domain (auth, api, output).  It contains **no** presentation
concerns: no ``sys.exit()``, ``input()``, ``print()``, ``argparse``, or
``logging.basicConfig``.  It returns values and raises domain exceptions;
the CLI layer decides how to present them.
"""

import logging
from collections.abc import Callable
from typing import Any, cast

import requests

from .api import InstapaperClient
from .auth import InstapaperAuthenticator
from .exceptions import (
    AuthenticationError,
    FolderResolutionError,
    OutputError,
    ScrapeError,
)

# --- Constants ---

DEFAULT_OUTPUT_FILENAME = "output/bookmarks.{ext}"
SUPPORTED_FORMATS = ("csv", "json", "sqlite")

# --- Log messages ---

LOG_AUTHENTICATION_FAILED = "Authentication failed."
LOG_FOLDER_CONFIG_MISSING = (
    "Configuration file not found or failed to load. The --folder option "
    "requires a configuration file for custom folders."
)
LOG_SCRAPING_FAILED = "Stopping scraper due to an unrecoverable error: {e}"
LOG_SAVED_SUCCESSFULLY = "Articles scraped and saved successfully."


class ScrapeService:
    """Orchestrates the scrape workflow: authenticate → folder → scrape → save.

    Dependencies are injected so the service can be unit-tested without
    mocking builtins, ``sys.exit``, or module-level imports.
    """

    def __init__(
        self,
        session: requests.Session,
        authenticator: InstapaperAuthenticator,
        client: InstapaperClient | None,
        save_fn: Callable[..., None],
        config: dict[str, Any] | None = None,
    ) -> None:
        self.session = session
        self.authenticator = authenticator
        self.client = client
        self.save_fn = save_fn
        self.config = config or {}

    # -- authenticate --

    def authenticate(self) -> None:
        """Authenticate via the authenticator.

        Raises:
            AuthenticationError: If login fails.
        """
        logging.info("Authenticating...")
        if not self.authenticator.login():
            raise AuthenticationError(LOG_AUTHENTICATION_FAILED)

    # -- folder resolution --

    def resolve_folder(
        self, folder_arg: str | None, config: dict[str, Any] | None = None
    ) -> dict[str, str] | None:
        """Resolve a folder from CLI args and config.

        Non-interactive only — the interactive menu stays in the CLI layer.

        Args:
            folder_arg: The raw ``--folder`` argument value.
            config: Raw config dict (defaults to ``self.config``).

        Returns:
            A folder info dict, or ``None`` for no folder.

        Raises:
            FolderResolutionError: If ``--folder`` is used with a custom
                folder but no config file is loaded.
        """
        cfg = config if config is not None else self.config
        folders = cast("list[dict[str, Any]]", cfg.get("folders", []) if cfg else [])

        if folder_arg is None:
            return None

        folder_lower = folder_arg.lower()
        if folder_lower == "none":
            return None

        if folder_lower in ("liked", "archive"):
            return {"id": folder_lower}

        # Custom folder: look up in config, fall back to treating the arg
        # as a folder ID.
        if not cfg:
            raise FolderResolutionError(LOG_FOLDER_CONFIG_MISSING)

        for f in folders:
            if folder_arg in (f.get("key"), str(f.get("id")), f.get("slug")):
                return cast("dict[str, str]", f)

        # Not in config — treat as a folder ID.
        return {"id": folder_arg}

    # -- output filename resolution --

    def resolve_output_filename(
        self,
        folder_info: dict[str, str] | None,
        fmt: str,
        output: str | None,
        config: dict[str, Any] | None = None,
    ) -> str:
        """Resolve the output filename.

        Precedence: CLI ``--output`` → config folder preset → config
        top-level ``output_filename`` → default pattern.

        Args:
            folder_info: The resolved folder info (or None).
            fmt: The output format.
            output: CLI ``--output`` value (or None).
            config: Raw config dict (defaults to ``self.config``).

        Returns:
            The resolved output filename.
        """
        cfg = config if config is not None else self.config

        if output:
            return output

        if cfg:
            folder_id = folder_info.get("id") if folder_info else None
            if folder_id == "liked":
                preset = cast("str | None", cfg.get("liked_output_filename"))
                if preset:
                    return preset
            elif folder_id == "archive":
                preset = cast("str | None", cfg.get("archive_output_filename"))
                if preset:
                    return preset
            elif folder_info:
                preset = folder_info.get("output_filename")
                if preset:
                    return preset
            else:
                top_level = cast("str | None", cfg.get("output_filename"))
                if top_level:
                    return top_level

        ext = "db" if fmt == "sqlite" else fmt
        return DEFAULT_OUTPUT_FILENAME.format(ext=ext)

    # -- scrape --

    def scrape(
        self,
        folder_info: dict[str, str] | None,
        limit: int | None,
        add_article_preview: bool,
    ) -> list[dict[str, Any]]:
        """Scrape articles via the API client.

        Raises:
            ScrapeError: If scraping fails after retries.
        """
        try:
            if self.client is None:
                raise ScrapeError("API client not initialized")
            return self.client.get_all_articles(
                limit=limit,
                folder_info=folder_info,
                add_article_preview=add_article_preview,
            )
        except Exception as e:  # wrap all infrastructure errors
            logging.error(LOG_SCRAPING_FAILED.format(e=e))
            raise ScrapeError(str(e)) from e

    # -- save --

    def save(
        self,
        articles: list[dict[str, Any]],
        fmt: str,
        filename: str,
        add_instapaper_url: bool = False,
        add_article_preview: bool = False,
    ) -> None:
        """Save scraped articles via the configured save function.

        Raises:
            OutputError: If saving fails.
        """
        try:
            self.save_fn(
                articles,
                fmt,
                filename,
                add_instapaper_url=add_instapaper_url,
                add_article_preview=add_article_preview,
            )
            logging.info(LOG_SAVED_SUCCESSFULLY)
        except Exception as e:  # wrap all infrastructure errors
            logging.error("An unexpected error occurred during saving: %s", e)
            raise OutputError(str(e)) from e
