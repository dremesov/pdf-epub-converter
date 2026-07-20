"""Convert marker's footnote superscripts to pandoc footnote syntax."""
from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

# Marker renders footnotes as HTML <sup> tags: <sup>1</sup> or <sup>text</sup>
# Also handles unicode superscript characters: ¹ ² ³ etc.
# And markdown-style [^id] that might already be present.

_SUP_TAG_RE = re.compile(r"<sup>(\d+)</sup>")
_UNICODE_SUP_MAP = {
    "\u2070": "0",  # ⁰
    "\u00b9": "1",  # ¹ (Latin-1 supplement)
    "\u00b2": "2",  # ² (Latin-1 supplement)
    "\u00b3": "3",  # ³ (Latin-1 supplement)
    "\u2074": "4",  # ⁴
    "\u2075": "5",  # ⁵
    "\u2076": "6",  # ⁶
    "\u2077": "7",  # ⁷
    "\u2078": "8",  # ⁸
    "\u2079": "9",  # ⁹
}
# Match both Latin-1 superscripts (¹²³) and the U+2070 block (⁰⁴⁵⁶⁷⁸⁹)
_UNICODE_SUP_RE = re.compile(r"[\u00b9\u00b2\u00b3\u2070\u2074-\u2079]+")


def _unicode_sup_to_str(match: re.Match) -> str:
    """Convert unicode superscript sequence to regular digits."""
    chars = match.group(0)
    return "".join(_UNICODE_SUP_MAP.get(c, c) for c in chars)


def convert_footnotes(markdown: str) -> tuple[str, dict[str, str]]:
    """Convert footnote markers to pandoc [^id] syntax.

    Returns (converted_markdown, footnote_definitions) where definitions
    is a dict mapping footnote id to its text content.

    Marker typically renders footnotes as:
    - Inline: text<sup>1</sup> more text
    - At end of page/section: <sup>1</sup> Footnote text here

    This function:
    1. Finds footnote definitions (lines starting with <sup>N</sup> followed by text)
    2. Collects their text content
    3. Replaces inline <sup>N</sup> markers with [^N] references
    4. Removes definition lines from the body
    """
    footnotes: dict[str, str] = {}
    lines = markdown.split("\n")
    cleaned_lines: list[str] = []

    # First pass: find footnote definitions
    # Pattern: line starting with <sup>N</sup> followed by text
    def_pattern = re.compile(r"^<sup>(\d+)</sup>\s*(.+)$")

    for line in lines:
        match = def_pattern.match(line.strip())
        if match:
            num, text = match.groups()
            footnotes[num] = text.strip()
        else:
            cleaned_lines.append(line)

    # Second pass: replace inline <sup>N</sup> with [^N]
    result = "\n".join(cleaned_lines)
    result = _SUP_TAG_RE.sub(lambda m: f"[^{m.group(1)}]", result)

    # Also convert unicode superscripts
    result = _UNICODE_SUP_RE.sub(
        lambda m: f"[^{_unicode_sup_to_str(m)}]", result
    )

    # Collect footnote numbers that were referenced but not defined
    referenced = set(_SUP_TAG_RE.findall(markdown))
    referenced.update(
        _unicode_sup_to_str(m) for m in _UNICODE_SUP_RE.finditer(markdown)
    )
    for num in referenced:
        if num not in footnotes:
            # Footnote referenced but no definition found — create placeholder
            footnotes[num] = "Definition not found in source PDF."

    # Also handle existing [^id] references that already have pandoc syntax
    existing_refs = re.findall(r"\[\^([^\]]+)\]", result)
    for ref_id in existing_refs:
        if ref_id.isdigit() and ref_id not in footnotes:
            footnotes[ref_id] = "Definition not found in source PDF."

    logger.info("Found %d footnote definitions", len(footnotes))
    return result, footnotes


def render_footnote_definitions(footnotes: dict[str, str]) -> str:
    """Render footnote definitions in pandoc format at end of chapter."""
    if not footnotes:
        return ""
    lines = ["", ""]
    for num in sorted(footnotes.keys(), key=lambda x: int(x) if x.isdigit() else 0):
        text = footnotes[num]
        lines.append(f"[^{num}]: {text}")
    return "\n".join(lines)
