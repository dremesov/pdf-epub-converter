"""Split marker markdown into chapters by heading level."""
from __future__ import annotations

import logging

from pdf_epub_converter.normalize.models import Chapter
from pdf_epub_converter.normalize.slugs import parse_heading, slugify

logger = logging.getLogger(__name__)


def split_into_chapters(
    markdown: str,
    split_level: int = 1,
) -> list[Chapter]:
    """Split markdown into Chapter objects by headings at split_level.

    If no headings at split_level are found, the entire document becomes
    a single chapter.
    """
    lines = markdown.split("\n")
    chapters: list[Chapter] = []
    current_lines: list[str] = []
    current_title = "Introduction"
    current_slug = "introduction"
    current_level = 0

    for line in lines:
        heading = parse_heading(line)
        if heading and heading[0] <= split_level:
            # Flush current chapter if it has content
            if current_lines and any(l.strip() for l in current_lines):
                chapters.append(
                    Chapter(
                        index=len(chapters),
                        title=current_title,
                        slug=current_slug,
                        level=current_level or split_level,
                        raw_content="\n".join(current_lines),
                    )
                )
            current_lines = []
            current_level = heading[0]
            current_title = heading[1]
            current_slug = slugify(heading[1])
            # Include the heading itself in the new chapter
            current_lines.append(line)
        else:
            current_lines.append(line)

    # Flush last chapter
    if current_lines and any(l.strip() for l in current_lines):
        chapters.append(
            Chapter(
                index=len(chapters),
                title=current_title,
                slug=current_slug,
                level=current_level or split_level,
                raw_content="\n".join(current_lines),
            )
        )

    if not chapters:
        # Fallback: single chapter
        chapters.append(
            Chapter(
                index=0,
                title="Document",
                slug="document",
                level=split_level,
                raw_content=markdown,
            )
        )
    elif chapters[0].title == "Introduction" and not any(
        parse_heading(l) and parse_heading(l)[0] <= split_level
        for l in markdown.split("\n")
    ):
        # No headings found — rename the single-chapter default
        chapters[0].title = "Document"
        chapters[0].slug = "document"

    # Renumber indices
    for i, ch in enumerate(chapters):
        ch.index = i

    logger.info("Split into %d chapters", len(chapters))
    return chapters
