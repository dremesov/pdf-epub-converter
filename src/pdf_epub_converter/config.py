"""Configuration dataclasses for the conversion pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ConversionConfig:
    """All options controlling a single conversion."""

    input_path: Path
    output_path: Path = field(default_factory=lambda: Path("output.epub"))

    # Extraction (marker)
    force_ocr: bool = False
    strip_ocr: bool = False
    page_range: str | None = None
    workers: int = 1
    device: str | None = None  # "cuda", "mps", "cpu", or None for auto-detect

    # Normalization
    split_level: int = 1

    # Compilation (pandoc)
    css_path: Path | None = None
    bibliography: Path | None = None
    toc_depth: int = 3

    # Metadata overrides
    meta_overrides: dict[str, str] = field(default_factory=dict)

    # Resume / caching
    resume: bool = False

    # Debugging
    keep_md: Path | None = None
    workdir: Path | None = None


@dataclass
class BookMetadata:
    """Book-level metadata extracted from the PDF."""

    title: str = "Untitled"
    author: str = "Unknown"
    language: str = "en"
    identifier: str | None = None
    publisher: str | None = None
    date: str | None = None
    description: str | None = None
    cover_image: str | None = None

    def as_yaml(self) -> str:
        """Render as YAML front-matter for pandoc."""
        lines = ["---"]
        lines.append(f"title: {_yaml_escape(self.title)}")
        lines.append(f"author: {_yaml_escape(self.author)}")
        lines.append(f"lang: {self.language}")
        if self.identifier:
            lines.append(f"identifier: {_yaml_escape(self.identifier)}")
        if self.publisher:
            lines.append(f"publisher: {_yaml_escape(self.publisher)}")
        if self.date:
            lines.append(f"date: {_yaml_escape(self.date)}")
        if self.description:
            lines.append(f"description: {_yaml_escape(self.description)}")
        if self.cover_image:
            lines.append(f"cover-image: {_yaml_escape(self.cover_image)}")
        lines.append("---")
        return "\n".join(lines)


def _yaml_escape(value: str) -> str:
    """Minimal YAML escaping: quote if it contains special chars."""
    if any(c in value for c in [":", "#", '"', "'", "{", "}", "[", "]", "\n"]):
        escaped = value.replace('"', '\\"')
        return f'"{escaped}"'
    return value
