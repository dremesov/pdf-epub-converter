"""Resolve cross-references: TOC, citations, figure/table refs, external URLs."""
from __future__ import annotations

import logging
import re
from typing import Any

from pdf_epub_converter.normalize.models import TocEntry
from pdf_epub_converter.normalize.slugs import slugify

logger = logging.getLogger(__name__)


def build_toc_from_metadata(
    metadata: dict[str, Any],
    split_level: int = 1,
) -> list[TocEntry]:
    """Build a TOC from marker's metadata.table_of_contents."""
    raw_toc = metadata.get("table_of_contents", [])
    entries: list[TocEntry] = []
    for item in raw_toc:
        title = item.get("title", "").strip()
        if not title:
            continue
        level = item.get("heading_level") or 1
        entries.append(
            TocEntry(
                title=title,
                level=level,
                page_id=item.get("page_id"),
                slug=slugify(title),
            )
        )
    return entries


def render_toc_markdown(toc: list[TocEntry], max_level: int = 3) -> str:
    """Render a markdown table of contents with anchor links."""
    if not toc:
        return ""
    lines = ["# Table of Contents", ""]
    for entry in toc:
        if entry.level > max_level:
            continue
        indent = "  " * (entry.level - 1)
        lines.append(f"{indent}- [{entry.title}](#{entry.slug})")
    lines.append("")
    return "\n".join(lines)


# Citation patterns: [1], [2, 3], [Smith 2020], [Smith et al. 2020]
_CITATION_NUM_RE = re.compile(r"\[(\d+(?:\s*[-,]\s*\d+)*)\]")
_CITATION_AUTHOR_RE = re.compile(
    r"\[([A-Z][a-z]+(?:\s+et al\.)?\s*,?\s*\d{4}[a-z]?)\]"
)

# Figure/table reference patterns: "Figure 1", "Fig. 2", "Table 3"
_FIGURE_REF_RE = re.compile(
    r"(?:Figure|Fig\.?)\s*(\d+)", re.IGNORECASE
)
_TABLE_REF_RE = re.compile(
    r"(?:Table|Tab\.?)\s*(\d+)", re.IGNORECASE
)

# Caption patterns: "Figure 1: ..." or "**Figure 1:** ..."
_CAPTION_RE = re.compile(
    r"^(?:\*{0,2})(Figure|Fig\.?|Table|Tab\.?)\s*(\d+)(?:\*{0,2})\s*[:\.]?\s*(.+)$",
    re.IGNORECASE,
)


def process_citations(
    markdown: str,
    bibliography_mode: bool = False,
) -> str:
    """Convert citation markers to links or pandoc citation syntax.

    If bibliography_mode is True, converts [1] → [@ref1] for pandoc-citeproc.
    Otherwise, wraps in anchor links to a bibliography section if one exists.
    """
    if bibliography_mode:
        # Convert numeric citations [1] to [@id1] format
        def _num_to_csl(match: re.Match) -> str:
            nums = match.group(1)
            # Parse "1, 2, 3" or "1-3" into individual refs
            ids = _parse_citation_nums(nums)
            return "[" + "; ".join(f"@ref{n}" for n in ids) + "]"

        result = _CITATION_NUM_RE.sub(_num_to_csl, markdown)
        return result

    # Non-bibliography mode: try to link to bibliography section
    # Find if there's a References/Bibliography section
    has_refs = bool(
        re.search(r"^#{1,3}\s*(References|Bibliography|Works Cited)", markdown, re.MULTILINE | re.IGNORECASE)
    )
    if not has_refs:
        return markdown

    # Convert [1] to [\[1\]](#ref-1) style links
    def _num_to_link(match: re.Match) -> str:
        nums = match.group(1)
        ids = _parse_citation_nums(nums)
        links = [f"[\\[{n}\\]](#ref-{n})" for n in ids]
        return "; ".join(links)

    return _CITATION_NUM_RE.sub(_num_to_link, markdown)


def _parse_citation_nums(nums: str) -> list[str]:
    """Parse citation number string like '1, 2, 3' or '1-3' into list."""
    result: list[str] = []
    parts = re.split(r"[,;]", nums)
    for part in parts:
        part = part.strip()
        if "-" in part:
            # Range like "1-3"
            try:
                start, end = part.split("-")
                for n in range(int(start.strip()), int(end.strip()) + 1):
                    result.append(str(n))
            except ValueError:
                result.append(part)
        else:
            result.append(part)
    return result


def process_figure_table_refs(markdown: str) -> str:
    """Convert 'Figure 1' / 'Table 2' references to anchor links.

    Assumes captions have been tagged with pandoc heading IDs.
    """
    # First, tag captions with IDs
    def _tag_caption(match: re.Match) -> str:
        kind = match.group(1).lower()
        num = match.group(2)
        text = match.group(3)
        # Normalize kind to 'fig' or 'table'
        prefix = "fig" if kind.startswith("fig") else "table"
        slug = f"{prefix}-{num}"
        return f"**{match.group(1)} {num}:** {text} {{#{slug}}}"

    tagged = _CAPTION_RE.sub(_tag_caption, markdown)

    # Then convert references (but not the captions themselves) to links
    # We need to be careful not to link the caption lines themselves
    lines = tagged.split("\n")
    result_lines: list[str] = []
    for line in lines:
        if _CAPTION_RE.match(line.strip()):
            result_lines.append(line)
            continue

        # Replace "Figure 1" → "[Figure 1](#fig-1)" (but not in captions)
        def _fig_link(m: re.Match) -> str:
            num = m.group(1)
            return f"[{m.group(0)}](#fig-{num})"

        def _tab_link(m: re.Match) -> str:
            num = m.group(1)
            return f"[{m.group(0)}](#table-{num})"

        line = _FIGURE_REF_RE.sub(_fig_link, line)
        line = _TABLE_REF_RE.sub(_tab_link, line)
        result_lines.append(line)

    return "\n".join(result_lines)


def process_urls(markdown: str) -> str:
    """Ensure external URLs are proper markdown links.

    marker already produces markdown links, but we validate and
    fix bare URLs that aren't wrapped in link syntax.
    """
    # Bare URL pattern (not already in a link or code block)
    bare_url_re = re.compile(
        r"(?<![\[\(])(?<!\])(?<![\w/])(https?://[^\s\)\]]+)(?![\w\)])"
    )

    def _wrap_url(match: re.Match) -> str:
        url = match.group(1).rstrip(".")
        return f"[{url}]({url})"

    # Don't modify inside code blocks
    lines = markdown.split("\n")
    in_code_block = False
    result_lines: list[str] = []

    for line in lines:
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            result_lines.append(line)
            continue

        if not in_code_block:
            line = bare_url_re.sub(_wrap_url, line)

        result_lines.append(line)

    return "\n".join(result_lines)


def tag_bibliography_entries(markdown: str) -> str:
    """Add anchor IDs to bibliography entries for citation linking."""
    # Find References/Bibliography section
    ref_section_re = re.compile(
        r"^(#{1,3}\s*(?:References|Bibliography|Works Cited))\s*$",
        re.MULTILINE | re.IGNORECASE,
    )
    match = ref_section_re.search(markdown)
    if not match:
        return markdown

    # Find the start position of the section content
    section_start = match.end()
    remaining = markdown[section_start:]

    # Tag lines like "1. Author, Title..." or "[1] Author..." with IDs
    def _tag_entry(m: re.Match) -> str:
        num = m.group(1)
        return f'<a id="ref-{num}"></a>{m.group(0)}'

    # Pattern: line starting with number or [number]
    entry_pattern = re.compile(
        r"^(\d+)\.\s+", re.MULTILINE
    )
    remaining = entry_pattern.sub(_tag_entry, remaining)

    # Also handle [1] style
    entry_pattern2 = re.compile(
        r"^\[(\d+)\]\s+", re.MULTILINE
    )
    remaining = entry_pattern2.sub(_tag_entry, remaining)

    return markdown[:section_start] + remaining
