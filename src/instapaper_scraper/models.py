"""Typed data models for the instapaper-scraper domain.

These models replace magic-string ``dict`` access with typed structures,
making the data flow self-documenting and IDE-friendly.

All models are compatible with Python 3.10+ without new dependencies.
"""

from dataclasses import dataclass, field
from typing import Any, TypedDict


class Article(TypedDict, total=False):
    """A single scraped article.

    ``id``, ``title`` and ``url`` are required for a valid article; all other
    fields are optional and populated from the Instapaper JSON API when
    available.
    """

    id: str
    title: str
    url: str
    article_preview: str
    instapaper_url: str
    author: str
    time: int
    site_name: str
    liked: bool
    is_archived: bool
    tags: list[str]
    notes: list[str]


class FolderConfig(TypedDict, total=False):
    """A user-defined folder from ``config.toml``.

    Matched against the CLI ``--folder`` argument by ``key``, ``id``, or
    ``slug``.
    """

    key: str
    id: str
    slug: str
    output_filename: str


class FieldsConfig(TypedDict, total=False):
    """Optional output fields from the ``[fields]`` config section."""

    read_url: bool
    article_preview: bool


class OutputConfig(TypedDict, total=False):
    """Output settings from the ``[output]`` config section."""

    format: str


@dataclass(frozen=True)
class AppConfig:
    """Parsed and validated application configuration.

    Constructed from a raw TOML dict via :meth:`from_dict`.  All fields are
    optional with sensible defaults so a missing config file still yields a
    usable config.
    """

    output_filename: str = "output/bookmarks.{ext}"
    liked_output_filename: str | None = None
    archive_output_filename: str | None = None
    fields: dict[str, Any] = field(default_factory=dict)
    output: dict[str, Any] = field(default_factory=dict)
    folders: list[FolderConfig] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> "AppConfig":
        """Build an :class:`AppConfig` from a raw TOML dict.

        Missing or malformed sections fall back to defaults rather than
        raising, so callers can always rely on a valid config object.
        """
        if not raw:
            return cls()

        output_raw: dict[str, Any] = raw.get("output", {})
        if not isinstance(output_raw, dict):
            output_raw = {}

        fields_raw: dict[str, Any] = raw.get("fields", {})
        if not isinstance(fields_raw, dict):
            fields_raw = {}

        folders_raw: list[FolderConfig] = raw.get("folders", [])
        if not isinstance(folders_raw, list):
            folders_raw = []

        return cls(
            output_filename=str(raw.get("output_filename", cls.output_filename)),
            liked_output_filename=raw.get("liked_output_filename"),
            archive_output_filename=raw.get("archive_output_filename"),
            fields=fields_raw,
            output=output_raw,
            folders=folders_raw,
        )

    @property
    def format(self) -> str:
        """Resolved output format, defaulting to ``csv``."""
        return str(self.output.get("format", "csv"))

    @property
    def add_instapaper_url(self) -> bool:
        """Default value for the read-url field flag."""
        return bool(self.fields.get("read_url", False))

    @property
    def add_article_preview(self) -> bool:
        """Default value for the article-preview field flag."""
        return bool(self.fields.get("article_preview", False))

    def folder_by_key(self, key: str) -> FolderConfig | None:
        """Return the folder config matching ``key``/``id``/``slug``."""
        for folder in self.folders:
            if key in (folder.get("key"), str(folder.get("id")), folder.get("slug")):
                return folder
        return None
