"""Internal data model for the normalization stage."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TocEntry:
    """A single table-of-contents entry."""

    title: str
    level: int
    page_id: int | None = None
    slug: str = ""
    children: list["TocEntry"] = field(default_factory=list)


@dataclass
class Chapter:
    """A single chapter (split section) of the book."""

    index: int
    title: str
    slug: str
    level: int
    raw_content: str = ""
    rendered_content: str = ""
    footnotes: dict[str, str] = field(default_factory=dict)

    @property
    def filename(self) -> str:
        return f"{self.index:02d}_{self.slug}.md"


@dataclass
class NormalizationResult:
    """Output of the normalization stage."""

    chapters: list[Chapter]
    toc: list[TocEntry]
    images: dict[str, bytes]
    metadata_yaml: str
