"""Standalone auth commands: --logout and --reauth."""

import argparse
import logging
import os
import sys

import requests

from ...auth import InstapaperAuthenticator
from ...constants import (
    CONFIG_DIR,
    INSTAPAPER_PASSWORD_ENV,
    INSTAPAPER_USERNAME_ENV,
)
from ...exceptions import SessionLogoutError
from ..config import (
    DEFAULT_KEY_FILENAME,
    DEFAULT_SESSION_FILENAME,
    _resolve_path,
)


def handle_auth_command(args: argparse.Namespace) -> None:
    """Handles the standalone --logout and --reauth commands.

    Each command builds its own authenticator (mirroring --dump-session) so it
    can run without loading the config or triggering a scrape. This function
    always terminates the process via ``sys.exit()`` on every code path
    (mutual-exclusivity error, logout, and both reauth outcomes) and never
    returns.
    """
    if args.logout and args.reauth:
        logging.error("--logout and --reauth are mutually exclusive.")
        sys.exit(1)

    if args.reauth and args.purge_key:
        logging.warning(
            "--purge-key has no effect with --reauth. Use `--logout --purge-key` "
            "followed by `--reauth` for a full credential rotation."
        )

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
        requests.Session(),
        session_file=session_file,
        key_file=key_file,
        username=args.username,
        password=args.password,
    )

    if args.logout:
        try:
            authenticator.logout(purge_key=args.purge_key)
        except SessionLogoutError as exc:
            logging.error("%s", exc)
            sys.exit(1)
        sys.exit(0)

    # --reauth
    if (
        args.reauth
        and not args.username
        and not args.password
        and not os.getenv(INSTAPAPER_USERNAME_ENV)
        and not os.getenv(INSTAPAPER_PASSWORD_ENV)
        and not sys.stdin.isatty()
    ):
        logging.error(
            "Re-authentication requires credentials; pass --username/--password, "
            "set INSTAPAPER_USERNAME/INSTAPAPER_PASSWORD, or run in an "
            "interactive terminal."
        )
        sys.exit(1)

    if args.password:
        logging.warning(
            "--password is deprecated; use the INSTAPAPER_PASSWORD "
            "environment variable instead."
        )

    try:
        reauthed = authenticator.force_login()
    except SessionLogoutError as exc:
        logging.error("%s", exc)
        sys.exit(1)
    if not reauthed:
        logging.error("Re-authentication failed. Check your credentials.")
        sys.exit(1)
    sys.exit(0)
