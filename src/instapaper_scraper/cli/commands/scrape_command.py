"""Scrape command flow: authenticate → folder → scrape → save."""

import argparse
import logging
import sys

import requests

from ...api import InstapaperClient
from ...auth import InstapaperAuthenticator
from ...constants import SUPPORTED_FORMATS
from ...exceptions import (
    AuthenticationError,
    FolderResolutionError,
    OutputError,
    ScrapeError,
)
from ...output import save_articles
from ...service import ScrapeService
from ..config import (
    CONFIG_DIR,
    DEFAULT_KEY_FILENAME,
    DEFAULT_OUTPUT_FILENAME,
    DEFAULT_SESSION_FILENAME,
    _resolve_path,
    load_config,
)
from ..ui import resolve_output_filename_from_config, select_folder_interactively


def run_scrape(args: argparse.Namespace) -> None:
    """Executes the full scrape workflow.

    This is the presentation-layer orchestration that wires CLI arguments
    and config into ScrapeService, handling all sys.exit() and logging.
    """
    # --- Config ---
    config = load_config(args.config_path) or {}

    # --- Resolve format ---
    final_format = args.format or config.get("output", {}).get("format", "csv")
    if final_format not in SUPPORTED_FORMATS:
        logging.warning(
            f"Invalid format '{final_format}' in config. Falling back to 'csv'."
        )
        final_format = "csv"

    # --- Resolve boolean flags ---
    fields_config = config.get("fields", {})
    final_add_instapaper_url = (
        args.add_instapaper_url
        if args.add_instapaper_url is not None
        else fields_config.get("read_url", False)
    )
    final_add_article_preview = (
        args.add_article_preview
        if args.add_article_preview is not None
        else fields_config.get("article_preview", False)
    )

    # --- Auth ---
    session = requests.Session()
    session_file = _resolve_path(
        args.session_file,
        DEFAULT_SESSION_FILENAME,
        CONFIG_DIR / DEFAULT_SESSION_FILENAME,
    )
    key_file = _resolve_path(
        args.key_file,
        DEFAULT_KEY_FILENAME,
        CONFIG_DIR / DEFAULT_KEY_FILENAME,
    )
    authenticator = InstapaperAuthenticator(
        session,
        session_file=session_file,
        key_file=key_file,
        username=args.username,
        password=args.password,
    )

    service = ScrapeService(
        session=session,
        authenticator=authenticator,
        client=None,  # set after authentication populates form_key
        save_fn=save_articles,
        config=config,
    )

    try:
        service.authenticate()
    except AuthenticationError:
        logging.error("Authentication failed. Check your credentials or session file.")
        sys.exit(1)

    # --- Folder ---
    try:
        folders = config.get("folders", [])
        selected_folder = None

        if args.folder:
            folder_info = service.resolve_folder(args.folder, config)
            if folder_info is None:
                selected_folder = None
            else:
                selected_folder = folder_info
        elif folders:
            selected_folder = select_folder_interactively(folders)
    except FolderResolutionError as e:
        logging.error(str(e))
        sys.exit(1)

    # Client is created after authentication so form_key is available,
    # and after folder resolution so we don't waste work on invalid folders.
    service.client = InstapaperClient(session, form_key=authenticator.form_key)

    # --- Output filename ---
    output_filename = args.output
    if not output_filename:
        preset = resolve_output_filename_from_config(
            selected_folder, final_format, config
        )
        if preset:
            output_filename = preset
    if not output_filename:
        ext = "db" if final_format == "sqlite" else final_format
        output_filename = DEFAULT_OUTPUT_FILENAME.format(ext=ext)

    # --- Scrape ---
    folder_info = selected_folder if selected_folder else None
    try:
        articles = service.scrape(
            folder_info,
            args.limit,
            final_add_article_preview,
        )
    except ScrapeError as e:
        logging.error(f"Stopping scraper due to an unrecoverable error: {e}")
        sys.exit(1)

    # --- Save ---
    try:
        service.save(
            articles,
            final_format,
            output_filename,
            add_instapaper_url=final_add_instapaper_url,
            add_article_preview=final_add_article_preview,
        )
        logging.info("Articles scraped and saved successfully.")
    except OutputError as e:
        logging.error(f"An unexpected error occurred during saving: {e}")
        sys.exit(1)
