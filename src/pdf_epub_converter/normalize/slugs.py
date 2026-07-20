"""Utilities for slug generation and heading parsing."""
from __future__ import annotations

import re
import unicodedata


def slugify(text: str) -> str:
    """Generate a pandoc-compatible slug from heading text.

    Follows pandoc's auto_identifiers rule:
    - Remove all formatting, links, etc.
    - Remove all punctuation except hyphens
    - Replace spaces with hyphens
    - Convert to lowercase
    - Strip leading/trailing hyphens
    """
    # Remove markdown formatting
    clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    clean = re.sub(r"\*([^*]+)\*", r"\1", clean)
    clean = re.sub(r"`([^`]+)`", r"\1", clean)
    clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", clean)

    # Normalize unicode (decompose accents)
    clean = unicodedata.normalize("NFKD", clean)

    # Remove everything that's not alphanumeric, space, or hyphen
    clean = re.sub(r"[^\w\s-]", "", clean, flags=re.UNICODE)

    # Replace spaces with hyphens, lowercase
    clean = re.sub(r"\s+", "-", clean.strip())
    clean = clean.lower()

    # Collapse multiple hyphens
    clean = re.sub(r"-+", "-", clean)

    # Strip leading/trailing hyphens
    clean = clean.strip("-")

    # Ensure non-empty
    if not clean:
        clean = "section"

    return clean


_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def parse_heading(line: str) -> tuple[int, str] | None:
    """Parse a markdown heading line.

    Returns (level, title) or None if not a heading.
    """
    match = _HEADING_RE.match(line)
    if match:
        hashes, title = match.groups()
        return len(hashes), title.strip()
    return None


def find_heading_id(line: str) -> str | None:
    """Extract pandoc-style heading id from `{#id}` suffix."""
    match = re.search(r"\{#([^}]+)\}\s*$", line)
    if match:
        return match.group(1)
    return None
