"""Render normalized chapters as pandoc-ready markdown files."""
from __future__ import annotations

import logging
from pathlib import Path

from pdf_epub_converter.normalize.models import Chapter, TocEntry

logger = logging.getLogger(__name__)


def render_chapter(
    chapter: Chapter,
    toc: list[TocEntry],
    bibliography_mode: bool,
) -> str:
    """Render a chapter as a complete markdown document."""
    content = chapter.rendered_content or chapter.raw_content

    # Prepend metadata YAML if this is the first chapter
    parts: list[str] = []

    # The chapter content itself (already includes the heading)
    parts.append(content.strip())

    # Append footnote definitions
    if chapter.footnotes:
        from pdf_epub_converter.normalize.footnotes import render_footnote_definitions
        parts.append(render_footnote_definitions(chapter.footnotes))

    return "\n\n".join(parts)


def write_chapter_files(
    chapters: list[Chapter],
    output_dir: Path,
    metadata_yaml: str,
) -> list[Path]:
    """Write each chapter as a separate .md file.

    The first chapter gets the YAML front-matter prepended.
    Returns list of written file paths (in order).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for i, chapter in enumerate(chapters):
        content = chapter.rendered_content or chapter.raw_content

        parts: list[str] = []
        if i == 0:
            # First chapter gets YAML metadata
            parts.append(metadata_yaml)
            parts.append("")

        parts.append(content.strip())

        # Append footnote definitions
        if chapter.footnotes:
            from pdf_epub_converter.normalize.footnotes import render_footnote_definitions
            parts.append(render_footnote_definitions(chapter.footnotes))

        file_content = "\n\n".join(parts) + "\n"
        file_path = output_dir / chapter.filename
        file_path.write_text(file_content, encoding="utf-8")
        written.append(file_path)
        logger.debug("Wrote chapter: %s", file_path)

    return written
