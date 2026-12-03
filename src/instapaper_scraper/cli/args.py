"""Command-line argument definitions."""

import argparse

from .. import __version__
from ..constants import SUPPORTED_FORMATS


def build_parser() -> argparse.ArgumentParser:
    """Builds the argparse ArgumentParser for the Instapaper scraper CLI."""
    parser = argparse.ArgumentParser(description="Scrape Instapaper articles.")
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Show program's version number and exit.",
    )
    parser.add_argument(
        "--config-path",
        help="Path to the configuration file.",
    )
    parser.add_argument(
        "--format",
        choices=SUPPORTED_FORMATS,
        help="Output format (default: csv, configurable)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output filename. If not provided, defaults to output/bookmarks.{format}",
    )
    parser.add_argument("--session-file", help="Path to the encrypted session file.")
    parser.add_argument("--key-file", help="Path to the session key file.")
    parser.add_argument(
        "--logout",
        action="store_true",
        help="Delete the stored session file and exit. Combine with --purge-key "
        "to also delete the session key file.",
    )
    parser.add_argument(
        "--reauth",
        action="store_true",
        help="Discard the stored session and force a fresh credential login, "
        "then exit. Credentials come from --username/--password or a prompt.",
    )
    parser.add_argument(
        "--purge-key",
        action="store_true",
        help="With --logout, also delete the session key file.",
    )
    parser.add_argument(
        "--dump-session",
        action="store_true",
        help="Print a masked summary of the stored session cookies and exit "
        "(for comparing against browser DevTools).",
    )
    parser.add_argument("--username", help="Instapaper username.")
    parser.add_argument(
        "--password",
        help="Instapaper password. Deprecated: use the INSTAPAPER_PASSWORD "
        "environment variable instead.",
    )
    parser.add_argument(
        "--read-url",
        "--add-instapaper-url",
        dest="add_instapaper_url",
        action=argparse.BooleanOptionalAction,
        help="Include the Instapaper read URL. Overrides config.",
    )
    parser.add_argument(
        "--article-preview",
        "--add-article-preview",
        dest="add_article_preview",
        action=argparse.BooleanOptionalAction,
        help="Include the article preview text. Overrides config.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of pages to scrape (default: unlimited)",
    )
    parser.add_argument(
        "--folder",
        help="Folder key, ID, or slug to scrape. Use 'none' to disable folder mode.",
    )
    return parser
