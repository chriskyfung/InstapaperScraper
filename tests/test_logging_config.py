"""Tests for cli.logging_config."""

import logging
import sys

import pytest

from instapaper_scraper.cli.logging_config import ColorFormatter, setup_logging


def _make_record(levelname: str = "WARNING", message: str = "test message"):
    """Build a LogRecord with the given level and message."""
    return logging.LogRecord(
        name="test.logger",
        level=getattr(logging, levelname),
        pathname=__file__,
        lineno=1,
        msg=message,
        args=None,
        exc_info=None,
    )


@pytest.mark.parametrize(
    "levelname, expected_color",
    [
        ("DEBUG", "\033[90m"),
        ("INFO", "\033[32m"),
        ("WARNING", "\033[33m"),
        ("ERROR", "\033[31m"),
        ("CRITICAL", "\033[1;31m"),
    ],
)
def test_color_formatter_applies_level_color(levelname, expected_color):
    """Each log level maps to its ANSI color when color is enabled."""
    formatter = ColorFormatter("%(levelname)s: %(message)s", use_color=True)
    record = _make_record(levelname, "hello")
    formatted = formatter.format(record)
    assert formatted.startswith(expected_color)
    assert formatted.endswith("\033[0m: hello")
    assert levelname in formatted


def test_color_formatter_levelname_restored_between_records():
    """Colorizing one record must not leak into the next record."""
    formatter = ColorFormatter("%(levelname)s: %(message)s", use_color=True)
    warn_record = _make_record("WARNING", "warn")
    info_record = _make_record("INFO", "info")
    # Format INFO first, then WARNING.
    info_formatted = formatter.format(info_record)
    warn_formatted = formatter.format(warn_record)
    assert "\033[32m" in info_formatted  # INFO is green
    assert "\033[33m" in warn_formatted  # WARNING is yellow
    assert "\033[32m" not in warn_formatted  # INFO color must not bleed


def test_color_formatter_no_color_when_disabled():
    """With use_color=False, level names are emitted unchanged."""
    formatter = ColorFormatter("%(levelname)s: %(message)s", use_color=False)
    record = _make_record("WARNING", "hello")
    formatted = formatter.format(record)
    assert formatted == "WARNING: hello"
    assert "\033[" not in formatted


def _color_formatter() -> ColorFormatter | None:
    """Find the ColorFormatter attached to any root handler, if present."""
    for handler in logging.getLogger().handlers:
        if isinstance(getattr(handler, "formatter", None), ColorFormatter):
            return handler.formatter
    return None


def test_color_formatter_no_color_when_not_tty(monkeypatch):
    """setup_logging disables color when stderr is not a TTY."""
    monkeypatch.setattr(sys.stderr, "isatty", lambda: False)
    setup_logging()
    formatter = _color_formatter()
    assert isinstance(formatter, ColorFormatter)
    assert formatter.use_color is False


def test_color_formatter_color_when_tty(monkeypatch):
    """setup_logging enables color when stderr is a TTY and NO_COLOR unset."""
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)
    monkeypatch.delenv("NO_COLOR", raising=False)
    setup_logging()
    formatter = _color_formatter()
    assert isinstance(formatter, ColorFormatter)
    assert formatter.use_color is True


def test_color_formatter_no_color_env_disables(monkeypatch):
    """NO_COLOR disables color even on a TTY."""
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)
    monkeypatch.setenv("NO_COLOR", "1")
    setup_logging()
    formatter = _color_formatter()
    assert isinstance(formatter, ColorFormatter)
    assert formatter.use_color is False
