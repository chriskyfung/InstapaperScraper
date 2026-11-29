# Release Process

This document describes how releases are cut for **instapaper-scraper** and how the
`.github/workflows/release.yml` pipeline works. It is aimed at maintainers and
contributors who need to cut a release or troubleshoot a failed publish.

## TL;DR

1. Bump `[project].version` in `pyproject.toml` (e.g. `1.5.0` → `1.6.0`).
2. Add a changelog entry under a new `## [X.Y.Z]` section in `CHANGELOG.md`.
3. Commit, push, then create and push a tag: `git tag vX.Y.Z && git push origin vX.Y.Z`.
4. The release workflow runs automatically: build → TestPyPI → PyPI → GitHub Release.

## Tag conventions

Tags must start with `v` (e.g. `v1.5.0`, `v1.6.0-rc1`). The workflow is triggered on
`push: tags: ["v*"]`.

| Tag form | Meaning | Publishes to |
|----------|---------|--------------|
| `v1.6.0` | Stable release | TestPyPI, PyPI, GitHub Release (not prerelease) |
| `v1.6.0-rc1` | Release candidate | **None** — not PEP 440-valid; blocked at `build` |
| `v1.6.0-beta.2` | Beta | **None** — not PEP 440-valid; blocked at `build` |
| `v1.6.0a1` | Alpha | TestPyPI, PyPI, GitHub Release (marked prerelease) |
| `1.2.0.post1` | Post-release | TestPyPI, PyPI, GitHub Release (not prerelease) |

The pipeline uses :mod:`packaging.version.Version` for PEP 440-aware comparison.
Tags that are not PEP 440-valid (for example `v1.6.0-rc1`, `v1.6.0-beta.2`) fail
the tag↔version check in the `build` job and publish nowhere. PEP 440-valid tags
(all stable releases and prereleases such as `v1.6.0a1`) publish to TestPyPI and
PyPI; the prerelease flag is applied only to the GitHub Release (based on
`is_prerelease`).

## How the workflow works

| Job | Purpose | Runs on |
|-----|---------|---------|
| `build` | Resolve Python, verify tag↔version, build sdist+wheel | Every tag push |
| `publish-testpypi` | Upload to TestPyPI (trusted publishing) | After build |
| `publish-pypi` | Upload to PyPI (trusted publishing) | After testpypi, for all PEP 440-valid tags |
| `github-release` | Create GitHub Release | After pypi + build |

### Build Python selection

The build interpreter is derived from `requires-python` in `pyproject.toml` via
`scripts/release/resolve_python.py`, not hard-coded. If `requires-python` is
`>=3.10`, the build runs on Python 3.10. Falls back to `3.14` when the field is
absent or unparseable. The project is pure-Python, so a single interpreter build is
sufficient — no `cibuildwheel` is needed.

### Tag ↔ version parity

`scripts/release/check_tag_version.py` compares the git tag against
`[project].version` in `pyproject.toml` using :mod:`packaging.version`. It:

* Normalises both sides (`v1.5.0` → `1.5.0`) before comparing.
* Skips the check when `version` is declared `dynamic` (e.g. setuptools_scm).
* Exposes `prerelease` (`true`/`false`) and `package_version` as job outputs.

## One-time setup (repository admin only)

These steps cannot be committed; they must be done once in the GitHub UI and on PyPI.

### 1. GitHub environments (protection rules)

Create two environments under **Settings → Environments**:

| Environment | Required reviewers | Prevent self-review | Deployment branches/tags |
|-------------|-------------------|---------------------|--------------------------|
| `testpypi` | 1 (recommended) | On | `v*` |
| `pypi` | 1–2 (recommended) | On | `v*` (selected tag pattern) |

**Steps:**

1. Go to **Settings → Environments → New environment**.
2. Name it `testpypi`, add at least one required reviewer, turn on **Prevent self-review**.
3. Repeat for `pypi`.
4. On `pypi`, add a deployment branch rule: **Selected** → add the `v*` tag pattern.

These environments are referenced by `environment: testpypi` and `environment: pypi` in the
workflow. Until a protection rule is configured, a job referencing the environment will
run immediately — there is **no manual gate** on the first run.

### 2. PyPI / TestPyPI trusted publishers

For each registry (TestPyPI and PyPI):

1. Open the project page → **Publishing** → **Add publisher**.
2. Choose **GitHub Actions**.
3. Enter:
   * Owner: `chriskyfung`
   * Repository: `InstapaperScraper`
   * Workflow filename: `release.yml`
   * Environment: `testpypi` (for TestPyPI) or `pypi` (for PyPI)
4. Click **Add**.

Trusted publishing uses OIDC — no API tokens are stored in GitHub secrets.

## Rolling back

If a tag was pushed in error:

1. Delete the tag: `git tag -d vX.Y.Z && git push origin :vX.Y.Z`.
2. On PyPI, yank the offending files if they were already uploaded.
3. Re-create the tag with the corrected version.

## Local verification

Before pushing a tag, you can validate the build locally:

```bash
python -m build
python -m twine check dist/*
```

The helper scripts under `scripts/release/` are CI-only and excluded from the sdist via
`MANIFEST.in`.
