"""CLI entry point — thin presentation layer over ScrapeService."""

import os
import sys

from ..api.client import InstapaperClient
from .args import build_parser
from .commands.auth_commands import handle_auth_command
from .commands.scrape_command import run_scrape
from .logging_config import setup_logging
from .ui import _dump_stored_session

# Exit code for a process terminated by the user via Ctrl+C (SIGINT).
# Follows the shell convention 128 + signal_number, where SIGINT == 2.
EXIT_KEYBOARD_INTERRUPTED = 130

MSG_KEYBOARD_INTERRUPTED = "\n\nInterrupted by user (Ctrl+C). Exiting gracefully."


def main() -> None:
    """Main entry point for the Instapaper scraper CLI."""
    setup_logging()

    try:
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
    except KeyboardInterrupt:
        print(MSG_KEYBOARD_INTERRUPTED, file=sys.stderr)
        sys.exit(EXIT_KEYBOARD_INTERRUPTED)


if __name__ == "__main__":
    main()
