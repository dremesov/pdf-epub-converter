"""Orchestrates the normalization stage: marker output → pandoc-ready markdown."""
from __future__ import annotations

import logging
from pathlib import Path

from pdf_epub_converter.extract.marker_extractor import ExtractionResult
from pdf_epub_converter.normalize.cross_refs import (
    build_toc_from_metadata,
    process_citations,
    process_figure_table_refs,
    process_urls,
    render_toc_markdown,
    tag_bibliography_entries,
)
from pdf_epub_converter.normalize.footnotes import convert_footnotes
from pdf_epub_converter.normalize.images import rewrite_image_paths, save_images
from pdf_epub_converter.normalize.models import NormalizationResult
from pdf_epub_converter.normalize.renderer import write_chapter_files
from pdf_epub_converter.normalize.splitter import split_into_chapters

logger = logging.getLogger(__name__)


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
    from pdf_epub_converter.normalize.footnotes import render_footnote_definitions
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

    # Prepend TOC to first chapter if we have one
    if toc:
        toc_md = render_toc_markdown(toc, max_level=3)
        if chapters:
            chapters[0].rendered_content = toc_md + "\n\n" + chapters[0].rendered_content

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
