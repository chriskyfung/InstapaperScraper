"""CLI entry point — thin presentation layer over ScrapeService."""

import logging
import os
import sys

from ..api.client import InstapaperClient
from .args import build_parser
from .commands.auth_commands import handle_auth_command
from .commands.scrape_command import run_scrape
from .ui import _dump_stored_session


def main() -> None:
    """Main entry point for the Instapaper scraper CLI."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = build_parser()
    args = parser.parse_args()

    if args.dump_session:
        user_agent = os.getenv(
            "INSTAPAPER_USER_AGENT", InstapaperClient.DEFAULT_USER_AGENT
        )
        _dump_stored_session(args.session_file, args.key_file, user_agent)
        sys.exit(0)

    if args.logout or args.reauth:
        handle_auth_command(args)

    run_scrape(args)


if __name__ == "__main__":
    main()
