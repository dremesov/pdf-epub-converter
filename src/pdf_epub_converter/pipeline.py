"""Orchestrates the full pipeline: extract → normalize → compile."""
from __future__ import annotations

import logging
import pickle
import tempfile
from pathlib import Path

from pdf_epub_converter.compile.pandoc_compiler import compile_epub
from pdf_epub_converter.config import ConversionConfig
from pdf_epub_converter.extract.marker_extractor import (
    ExtractionResult,
    MarkerExtractor,
)
from pdf_epub_converter.normalize.pipeline import normalize

logger = logging.getLogger(__name__)

_RESUME_DIR = ".resume"
_EXTRACTION_CACHE = "extraction.pkl"


def _cached_extraction_path(workdir: Path) -> Path:
    return workdir / _RESUME_DIR / _EXTRACTION_CACHE


def _load_cached_extraction(workdir: Path) -> ExtractionResult | None:
    path = _cached_extraction_path(workdir)
    if path.exists():
        logger.info("Loading cached extraction result from %s", path)
        with open(path, "rb") as f:
            return pickle.load(f)
    return None


def _save_cached_extraction(workdir: Path, extraction: ExtractionResult) -> None:
    path = _cached_extraction_path(workdir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(extraction, f)
    logger.info("Cached extraction result to %s", path)


def _normalization_done(workdir: Path) -> bool:
    chapters_dir = workdir / "chapters"
    return chapters_dir.is_dir() and any(chapters_dir.iterdir())


def _get_chapter_paths(workdir: Path) -> list[Path] | None:
    chapters_dir = workdir / "chapters"
    if not chapters_dir.is_dir():
        return None
    paths = sorted(chapters_dir.iterdir())
    if not paths:
        return None
    return paths


def run_conversion(
    config: ConversionConfig,
    extractor: MarkerExtractor | None = None,
) -> Path:
    """Run the full PDF → EPUB conversion pipeline.

    Args:
        config: Conversion configuration.
        extractor: Optional pre-configured extractor (for reuse in batch mode).

    Returns:
        Path to the generated EPUB file.
    """
    # Validate input
    if not config.input_path.exists():
        raise FileNotFoundError(f"Input PDF not found: {config.input_path}")

    # Set up working directory
    if config.workdir:
        workdir = config.workdir.resolve()
        workdir.mkdir(parents=True, exist_ok=True)
        cleanup = False
    else:
        workdir = Path(tempfile.mkdtemp(prefix="pdf2epub_"))
        cleanup = True

    try:
        # Stage 1: Extract (skip if cached and --resume)
        extraction: ExtractionResult | None = None
        if config.resume:
            extraction = _load_cached_extraction(workdir)
            if extraction is not None:
                logger.info("=== Stage 1: Extraction (cached, skipping) ===")

        if extraction is None:
            extractor = extractor or MarkerExtractor(device=config.device)
            logger.info("=== Stage 1: Extraction ===")
            extraction = extractor.extract(config.input_path, config)
            if config.workdir:
                _save_cached_extraction(workdir, extraction)

        # Stage 2: Normalize (skip if chapters already exist and --resume)
        chapter_paths: list[Path] | None = None
        if config.resume:
            chapter_paths = _get_chapter_paths(workdir)
            if chapter_paths is not None:
                logger.info(
                    "=== Stage 2: Normalization (cached, skipping) ==="
                )

        if chapter_paths is None:
            logger.info("=== Stage 2: Normalization ===")
            bibliography_mode = config.bibliography is not None
            chapter_paths, _ = normalize(
                extraction,
                workdir=workdir,
                split_level=config.split_level,
                bibliography_mode=bibliography_mode,
                keep_md=config.keep_md,
            )

        # Stage 3: Compile
        logger.info("=== Stage 3: Compilation ===")
        output_path = config.output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        epub_path = compile_epub(
            chapter_paths=chapter_paths,
            workdir=workdir,
            output_path=output_path,
            config=config,
        )

        logger.info("=== Conversion complete: %s ===", epub_path)
        return epub_path

    finally:
        if cleanup:
            if config.keep_md is None:
                import shutil
                shutil.rmtree(workdir, ignore_errors=True)
            else:
                logger.info("Intermediate files kept in: %s", workdir)


def run_batch(
    input_dir: Path,
    output_dir: Path,
    config_template: ConversionConfig,
) -> list[Path]:
    """Convert all PDFs in a directory.

    Args:
        input_dir: Directory containing PDF files.
        output_dir: Directory to write EPUB files.
        config_template: Base config (input_path/output_path will be overridden).

    Returns:
        List of generated EPUB paths.
    """
    pdf_files = sorted(input_dir.glob("*.pdf"))
    if not pdf_files:
        logger.warning("No PDF files found in: %s", input_dir)
        return []

    output_dir.mkdir(parents=True, exist_ok=True)
    extractor = MarkerExtractor(device=config_template.device)

    results: list[Path] = []
    for pdf_path in pdf_files:
        epub_path = output_dir / (pdf_path.stem + ".epub")
        config = ConversionConfig(
            input_path=pdf_path,
            output_path=epub_path,
            force_ocr=config_template.force_ocr,
            strip_ocr=config_template.strip_ocr,
            page_range=config_template.page_range,
            workers=config_template.workers,
            device=config_template.device,
            split_level=config_template.split_level,
            css_path=config_template.css_path,
            bibliography=config_template.bibliography,
            toc_depth=config_template.toc_depth,
            meta_overrides=dict(config_template.meta_overrides),
            keep_md=config_template.keep_md,
            workdir=config_template.workdir,
            resume=config_template.resume,
        )
        try:
            result = run_conversion(config, extractor=extractor)
            results.append(result)
        except Exception as e:
            logger.error("Failed to convert %s: %s", pdf_path, e)

    logger.info("Batch complete: %d/%d succeeded", len(results), len(pdf_files))
    return results
