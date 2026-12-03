"""Colorized logging configuration for the CLI.

Colorizes the log level name (WARNING yellow, ERROR red, CRITICAL bold red)
when the output stream is a terminal. Colors are disabled when stdout/stderr
is not a TTY or when the ``NO_COLOR`` environment variable is set
(https://no-color.org/).

This module uses only the standard library so that no new runtime dependency
is introduced.
"""

import logging
import os
import sys

RESET = "\033[0m"

LEVEL_COLORS = {
    "DEBUG": "\033[90m",  # grey
    "INFO": "\033[32m",  # green
    "WARNING": "\033[33m",  # yellow
    "ERROR": "\033[31m",  # red
    "CRITICAL": "\033[1;31m",  # bold red
}


class ColorFormatter(logging.Formatter):
    """Formats log records with a colorized level name.

    The level name is wrapped in ANSI color codes only when
    :attr:`use_color` is true (the default when the stream is a TTY and
    ``NO_COLOR`` is unset). The message itself is always emitted without
    color so that colorized output remains easy to parse.
    """

    def __init__(
        self,
        fmt: str | None = None,
        datefmt: str | None = None,
        use_color: bool | None = None,
    ) -> None:
        super().__init__(fmt, datefmt)
        if use_color is None:
            use_color = sys.stderr.isatty() and not os.getenv("NO_COLOR")
        self.use_color = use_color

    def format(self, record: logging.LogRecord) -> str:
        if self.use_color:
            color = LEVEL_COLORS.get(record.levelname)
            if color:
                original_levelname = record.levelname
                record.levelname = f"{color}{original_levelname}{RESET}"
                try:
                    return super().format(record)
                finally:
                    record.levelname = original_levelname
        return super().format(record)


def setup_logging(level: int = logging.INFO) -> None:
    """Configure the root logger with a colorized formatter.

    Any previously attached handlers are left in place; only a new handler
    is added if none already uses a ColorFormatter. This keeps the call safe
    to repeat and compatible with test fixtures such as pytest's ``caplog``
    that attach their own handler to the root logger.
    """
    root = logging.getLogger()
    root.setLevel(level)

    # Remove any existing ColorFormatter handler so re-configuration picks up
    # the current TTY/NO_COLOR state and we never accumulate duplicates.
    root.handlers = [
        h
        for h in root.handlers
        if not isinstance(getattr(h, "formatter", None), ColorFormatter)
    ]
    handler = logging.StreamHandler()
    handler.setFormatter(ColorFormatter("%(levelname)s: %(message)s"))
    root.addHandler(handler)
