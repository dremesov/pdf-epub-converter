"""Extract ISBN from markdown text and enrich book metadata via OpenLibrary API."""
from __future__ import annotations

import json
import logging
import re
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path

from pdf_epub_converter.config import BookMetadata

logger = logging.getLogger(__name__)

# ISBN-13: 13 digits (prefix 978|979, last may be X)
# ISBN-10: 10 digits (last may be X)
# Both allow hyphens/spaces between digits.
_ISBN13_RE = re.compile(r"(?:ISBN[-: ]*)?((?:\d[ -]?){12}[\dX])")
_ISBN10_RE = re.compile(r"(?:ISBN[-: ]*)?((?:\d[ -]?){9}[\dX])")


def _normalize_isbn(raw: str) -> str:
    digits = re.sub(r"[^0-9X]", "", raw)
    return digits.upper()


def extract_isbn(text: str) -> str | None:
    for raw in _ISBN13_RE.findall(text):
        norm = _normalize_isbn(raw)
        if len(norm) == 13:
            return norm
    for raw in _ISBN10_RE.findall(text):
        norm = _normalize_isbn(raw)
        if len(norm) == 10:
            return norm
    return None


def _lookup_openlibrary(isbn: str) -> dict | None:
    """Query OpenLibrary API. Returns a dict of metadata or None."""
    try:
        url = f"https://openlibrary.org/search.json?isbn={isbn}"
        resp = urllib.request.urlopen(url, timeout=10)
        data = json.loads(resp.read())
        if data.get("numFound", 0) == 0:
            return None
        doc = data["docs"][0]
        result: dict[str, str | None] = {}
        result["title"] = doc.get("title")
        authors = doc.get("author_name")
        if authors and isinstance(authors, list):
            result["author"] = ", ".join(authors)
        elif isinstance(authors, str):
            result["author"] = authors
        else:
            result["author"] = None
        languages = doc.get("language")
        if languages and isinstance(languages, list):
            result["language"] = languages[0][:2] if languages[0] else None
        else:
            result["language"] = None
        return result
    except urllib.error.URLError as e:
        logger.warning("OpenLibrary API error: %s", e)
        return None
    except (json.JSONDecodeError, KeyError, IndexError) as e:
        logger.warning("OpenLibrary API response parse error: %s", e)
        return None


def enrich_metadata(
    metadata: BookMetadata,
    markdown: str,
    pdf_path: Path | None = None,
) -> BookMetadata:
    """Try to enrich BookMetadata by extracting ISBN and querying OpenLibrary.

    Only runs if there's a gap worth filling (author unknown or title missing).
    """
    author_ok = metadata.author not in (None, "", "Unknown")
    title_ok = metadata.title not in (None, "")
    if author_ok and title_ok:
        return metadata

    isbn = extract_isbn(markdown)
    if not isbn:
        return metadata

    logger.info("Found ISBN: %s — looking up metadata on OpenLibrary", isbn)
    ol_data = _lookup_openlibrary(isbn)
    if not ol_data:
        return metadata

    changed = []
    if not metadata.author or metadata.author == "Unknown":
        author = ol_data.get("author")
        if author:
            metadata.author = author
            changed.append(f"author={author}")
    if not metadata.title:
        title = ol_data.get("title")
        if title:
            metadata.title = title
            changed.append(f"title={title}")
    lang = ol_data.get("language")
    if lang and metadata.language == "en":
        metadata.language = lang
        changed.append(f"language={lang}")

    if changed:
        logger.info("Enriched metadata via ISBN: %s", ", ".join(changed))
    return metadata
