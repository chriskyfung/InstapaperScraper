"""Verify the git tag matches the project version and expose the release channel.

Compares the git tag (``GITHUB_REF_NAME`` with a leading ``v`` stripped) against
``[project].version`` in ``pyproject.toml`` using :mod:`packaging.version`, so
PEP 440 normalisation handles forms like ``1.1.0rc1`` correctly (a plain string
compare would treat ``v1.1.0rc1`` as a stable release).

When ``version`` is declared ``dynamic`` (e.g. setuptools_scm / hatch-vcs), the
tag is treated as the source of truth and the parity check is skipped.

Outputs (written to ``$GITHUB_OUTPUT``):
    prerelease      "true" | "false" — PEP 440 prerelease status of the tag
    package_version the normalised project version string

This script is CI-only and is deliberately excluded from sdist/wheel via
MANIFEST.in.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    tomllib = None  # type: ignore[assignment]

from packaging.version import InvalidVersion, Version


def main() -> int:
    ref_name = os.environ.get("GITHUB_REF_NAME", "")
    # GITHUB_REF_NAME is "v1.5.0" in Actions; be defensive for local testing.
    ref_name = ref_name.removeprefix("refs/tags/")
    tag = ref_name.removeprefix("v")

    pyproject = Path("pyproject.toml")
    try:
        if tomllib is None:
            import tomli  # type: ignore[import-not-found,unused-ignore]

            loader = tomli
        else:
            loader = tomllib
        data = loader.loads(pyproject.read_text(encoding="utf-8"))
        project = data.get("project", {})
    except Exception as exc:  # pragma: no cover - defensive
        print(f"::error::failed to read pyproject.toml: {exc}")
        return 1

    version = project.get("version")
    dynamic = project.get("dynamic", [])

    if version is None and "version" in dynamic:
        # Dynamic versioning (setuptools_scm, hatch-vcs, ...): the tag is the
        # source of truth, so there is nothing to compare against.
        print(f"::warning::dynamic version → treating tag {tag!r} as source of truth")
        version = tag
    elif version is None:
        print("::error::no static or dynamic version found in pyproject.toml")
        return 1

    try:
        tag_version = Version(tag)
        proj_version = Version(version)
    except InvalidVersion as exc:
        print(f"::error::invalid version: {exc}")
        return 1

    if tag_version != proj_version:
        print(f"::error::tag {tag} != project {version}")
        return 1

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as fh:
            fh.write(f"prerelease={'true' if tag_version.is_prerelease else 'false'}\n")
            fh.write(f"package_version={proj_version}\n")

    print(f"tag {tag} matches project version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
