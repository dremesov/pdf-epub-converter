"""Orchestrates the normalization stage: marker output → pandoc-ready markdown."""
from __future__ import annotations

import logging
import re
from pathlib import Path

from pdf_epub_converter.extract.marker_extractor import ExtractionResult
from pdf_epub_converter.normalize.cross_refs import (
    build_toc_from_metadata,
    process_citations,
    process_figure_table_refs,
    process_urls,
    tag_bibliography_entries,
)
from pdf_epub_converter.normalize.footnotes import convert_footnotes
from pdf_epub_converter.normalize.images import rewrite_image_paths, save_images
from pdf_epub_converter.normalize.models import NormalizationResult
from pdf_epub_converter.normalize.renderer import write_chapter_files
from pdf_epub_converter.normalize.splitter import split_into_chapters

logger = logging.getLogger(__name__)

_SELF_CLOSING_TAGS = frozenset({
    "br", "hr", "img", "input", "meta", "link", "area",
    "base", "col", "embed", "source", "track", "wbr",
})

_OPEN_TAG_RE = re.compile(
    r"<(" + "|".join(_SELF_CLOSING_TAGS) + r")(\s[^>]*?)?(/?)(\s*/?\s*)>",
    re.IGNORECASE,
)


def _normalize_html_tags(markdown: str) -> str:
    """Ensure self-closing HTML tags use XHTML-compatible syntax (<br />).

    Marker-pdf may output raw HTML with bare <br> or <br > inside tables.
    Pandoc converts markdown to XHTML (EPUB) and passes raw HTML through
    verbatim, producing invalid XHTML.
    """
    def _fix(m: re.Match) -> str:
        tag = m.group(1).lower()
        attrs = m.group(2) or ""
        return f"<{tag}{attrs} />"

    return _OPEN_TAG_RE.sub(_fix, markdown)


# ── Dialog dash normalization ─────────────────────────────────────────────
# marker-pdf converts typographic em-dashes (—) to hyphens (-) in dialog
# lines.  Markdown treats "- " at line start as an unordered-list item,
# making prose dialog render as <ul><li> in the EPUB.
#
# Heuristic (segment-level):
#   1. Group consecutive "- " lines separated by blank lines.
#   2. If any line has an anti-pattern (bold, bullet char, digit list) →
#      skip the whole segment (it's a real list).
#   3. Score each remaining line for dialog signals and convert the segment
#      if the mean score per line ≥ threshold (0.3 Cyrillic, 0.5 Latin).

_DIALOG_ANTI_RE = re.compile(r"^(?:\*{1,2}|•|\d[\.\)])")

# Dialog verbs (English + Russian) – matched as whole words at line end.
_DIALOG_VERBS = re.compile(
    r"\b("
    r"said|says|ask(?:ed)?|replied|exclaimed|answered|"
    r"whisper(?:ed)?|mutter(?:ed)?|shout(?:ed)?|"
    r"сказа(?:л|ла|ли)?|ответи(?:л|ла|ли)?|"
    r"воскликну(?:л|ла|ли)?|спроси(?:л|ла|ли)?|"
    r"произн(?:ёс|ес|есла|если|есло)?|"
    r"продолжа(?:л|ла|ли)?|закрича(?:л|ла|ли)?|"
    r"прибави(?:л|ла|ли)?|возрази(?:л|ла|ли)?|"
    r"молви(?:л|ла|ли)?|шепну(?:л|ла|ли)?|"
    r"вскрича(?:л|ла|ли)?|бормота(?:л|ла|ли)?|"
    r"крикну(?:л|ла|ли)?|повтори(?:л|ла|ли)?|"
    r"добави(?:л|ла|ли)?|подтверди(?:л|ла|ли)?"
    r")\b",
    re.IGNORECASE,
)


def _is_dialog_strong(line: str) -> bool:
    """Strong dialog signals (score 2 each)."""
    content = line[2:].strip()
    # H1: inline closing dash  e.g. "- Great! - said he."
    if re.search(r"\s-\s", line[3:]):
        return True
    # H2: ends with ? or !
    if content and content[-1] in "?!":
        return True
    # H3: ? or ! in the last half of content (late exclamation/question)
    half = len(content) // 2
    rest = content[half:]
    if "?" in rest or "!" in rest:
        return True
    return False


def _is_dialog_weak(line: str) -> bool:
    """Weak dialog signals (score 1 each)."""
    content = line[2:].strip()
    # H4: dialog verb in last 60 characters
    tail = content[-60:] if len(content) > 60 else content
    if _DIALOG_VERBS.search(tail):
        return True
    # H5: ends with exclamation, question, closing quote (not plain period)
    if content and content[-1] in '!?"»':
        return True
    return False


def _has_cyrillic(line: str) -> bool:
    return bool(re.search(r"[а-яА-Я]", line[2:]))


def _normalize_dialog_dashes(markdown: str) -> str:
    """Replace leading ``- `` with ``— `` in prose dialog segments.

    Operates on whole segments of consecutive ``- `` lines to keep
    formatting consistent within a conversation.
    """
    lines = markdown.split("\n")
    result: list[str] = []

    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.startswith("- ") or len(line) <= 3:
            result.append(line)
            i += 1
            continue

        # Collect a segment of consecutive dash-lines
        seg_start = i
        while i < len(lines) and i < len(lines) and lines[i].startswith("- ") and len(lines[i]) > 3:
            i += 1
        seg_end = i
        segment = lines[seg_start:seg_end]

        # Anti-pattern check: any line looks like a real list
        if any(_DIALOG_ANTI_RE.match(line[2:].lstrip()) for line in segment):
            result.extend(segment)
            continue

        # Score every line in the segment
        scores: list[int] = []
        for line in segment:
            s = 0
            if _is_dialog_strong(line):
                s += 2
            if _is_dialog_weak(line):
                s += 1
            scores.append(s)

        avg = sum(scores) / len(scores) if scores else 0.0
        some_cyr = any(_has_cyrillic(line) for line in segment)
        threshold = 0.3 if some_cyr else 0.5

        if avg >= threshold:
            if result and result[-1] != "":
                result.append("")
            result.extend("— " + line[2:] for line in segment)
        else:
            result.extend(segment)

    return "\n".join(result)


def normalize(
    extraction: ExtractionResult,
    workdir: Path,
    split_level: int = 1,
    bibliography_mode: bool = False,
    keep_md: Path | None = None,
) -> tuple[list[Path], NormalizationResult]:
    """Run the full normalization pipeline.

    Returns (list of chapter .md paths, normalization result).
    """
    markdown = extraction.markdown
    metadata = extraction.metadata

    # 1. Save images and rewrite paths
    path_map = save_images(extraction.images, workdir)
    markdown = rewrite_image_paths(markdown, path_map)

    # Normalize HTML self-closing tags for XHTML compliance (EPUB)
    markdown = _normalize_html_tags(markdown)

    # Convert prose dialog dashes (—) from list items to em-dashes
    markdown = _normalize_dialog_dashes(markdown)

    # Resolve cover-image to actual saved path (after collision-aware save_images)
    if extraction.book_metadata.cover_image and path_map:
        orig_name = Path(extraction.book_metadata.cover_image).name
        actual_path = path_map.get(orig_name)
        if actual_path:
            extraction.book_metadata.cover_image = actual_path

    # 2. Process cross-references (before splitting so refs span the whole doc)
    markdown = process_urls(markdown)
    markdown = process_figure_table_refs(markdown)
    markdown = process_citations(markdown, bibliography_mode=bibliography_mode)
    markdown = tag_bibliography_entries(markdown)

    # 3. Convert footnotes (before splitting to catch all definitions)
    markdown, footnotes = convert_footnotes(markdown)

    # 4. Split into chapters
    chapters = split_into_chapters(markdown, split_level=split_level)

    # 5. Assign footnotes to chapters (by reference location)
    # For simplicity, all footnotes go to the last chapter or the chapter
    # where they're referenced. We assign to each chapter based on which
    # [^id] references appear in that chapter's content.
    import re

    for chapter in chapters:
        content = chapter.raw_content
        # Find which footnote IDs are referenced in this chapter
        referenced = set(re.findall(r"\[\^([^\]]+)\]", content))
        chapter.footnotes = {
            fid: footnotes.get(fid, "Definition not found.")
            for fid in referenced
        }
        chapter.rendered_content = content

    # 6. Build TOC
    toc = build_toc_from_metadata(metadata, split_level)

    # 7. Write chapter files
    chapters_dir = workdir / "chapters"
    metadata_yaml = extraction.book_metadata.as_yaml()

    chapter_paths = write_chapter_files(chapters, chapters_dir, metadata_yaml)

    # 8. Copy CSS if provided
    result = NormalizationResult(
        chapters=chapters,
        toc=toc,
        images=extraction.images,
        metadata_yaml=metadata_yaml,
    )

    # 9. Optionally save intermediate markdown + images
    if keep_md:
        keep_md.mkdir(parents=True, exist_ok=True)
        (keep_md / "raw_extracted.md").write_text(extraction.markdown, encoding="utf-8")
        (keep_md / "normalized_full.md").write_text(markdown, encoding="utf-8")
        for path in chapter_paths:
            dest = keep_md / path.name
            dest.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        # Copy images so markdown references resolve in keep_md too
        if path_map:
            import shutil

            keep_images = keep_md / "images"
            keep_images.mkdir(parents=True, exist_ok=True)
            workdir_images = workdir / "images"
            if workdir_images.exists():
                for img_file in workdir_images.iterdir():
                    if img_file.is_file():
                        shutil.copy2(img_file, keep_images / img_file.name)
            logger.info("Copied %d images to %s", len(path_map), keep_images)

    logger.info(
        "Normalization complete: %d chapters, %d TOC entries, %d footnotes",
        len(chapters),
        len(toc),
        len(footnotes),
    )

    return chapter_paths, result
