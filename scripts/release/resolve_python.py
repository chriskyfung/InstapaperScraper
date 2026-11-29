"""Resolve the build Python interpreter version from pyproject.toml.

Prints the minimum Python version declared in ``requires-python`` (e.g. ``3.10``).
Falls back to ``3.14`` when the field is missing or unparseable, so CI never
builds with an interpreter older than the project's stated floor.

This script is CI-only and is deliberately excluded from sdist/wheel via
MANIFEST.in.
"""

from __future__ import annotations

import re
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - self-hosted runners with old Python
    tomllib = None  # type: ignore[assignment]

FALLBACK = "3.14"


def main() -> None:
    pyproject = Path("pyproject.toml")
    if not pyproject.exists():
        print(FALLBACK)
        return
    try:
        if tomllib is None:
            raise ModuleNotFoundError("tomllib unavailable")
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        requires_python = data.get("project", {}).get("requires-python", "")
    except Exception:
        print(FALLBACK)
        return
    match = re.search(r">=\s*(\d+\.\d+)", requires_python)
    print(match.group(1) if match else FALLBACK)


if __name__ == "__main__":
    main()
