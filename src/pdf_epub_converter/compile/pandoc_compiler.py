"""Compile markdown chapters into EPUB using pandoc."""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from pdf_epub_converter.config import ConversionConfig

logger = logging.getLogger(__name__)


class PandocNotFoundError(RuntimeError):
    """Raised when pandoc binary is not found on the system."""


def find_pandoc() -> str:
    """Locate the pandoc binary. Raises if not found."""
    pandoc = shutil.which("pandoc")
    if not pandoc:
        raise PandocNotFoundError(
            "pandoc not found. Install it:\n"
            "  macOS:  brew install pandoc\n"
            "  Ubuntu: sudo apt install pandoc\n"
            "  Windows: choco install pandoc\n"
            "  Or visit: https://pandoc.org/installing.html"
        )
    return pandoc


def compile_epub(
    chapter_paths: list[Path],
    workdir: Path,
    output_path: Path,
    config: ConversionConfig,
) -> Path:
    output_path = output_path.resolve()
    """Run pandoc to produce an EPUB from markdown chapters.

    Args:
        chapter_paths: Ordered list of chapter .md files.
        workdir: Working directory containing images/ and chapters/.
        output_path: Destination .epub path.
        config: Conversion config with css, bibliography, etc.

    Returns:
        Path to the generated EPUB file.
    """
    pandoc = find_pandoc()
    logger.info("Using pandoc: %s", pandoc)

    # Build pandoc command
    cmd: list[str] = [pandoc]

    # Input files (in order)
    cmd.extend(str(p) for p in chapter_paths)

    # Output format
    cmd.extend(["-o", str(output_path)])

    # EPUB options
    cmd.extend(["--toc", f"--toc-depth={config.toc_depth}"])
    cmd.append("--split-level=1")
    cmd.append("--webtex")

    # CSS
    css_path = config.css_path
    if css_path is None:
        # Use default bundled CSS
        default_css = Path(__file__).parent.parent.parent.parent / "epub.css"
        if default_css.exists():
            css_path = default_css
    if css_path and css_path.exists():
        cmd.extend(["--css", str(css_path)])

    # Bibliography (CSL citations)
    if config.bibliography and config.bibliography.exists():
        cmd.extend(["--bibliography", str(config.bibliography)])
        cmd.append("--citeproc")

    # Resource path (so pandoc can find images)
    cmd.extend(["--resource-path", str(workdir)])

    # Metadata file is already in the first chapter's YAML front-matter,
    # so we don't need a separate --metadata-file

    logger.info("Running pandoc: %s", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            cwd=str(workdir),
        )
        if result.stderr:
            logger.debug("pandoc stderr: %s", result.stderr)
    except subprocess.CalledProcessError as e:
        logger.error("pandoc failed (exit %d)", e.returncode)
        logger.error("stderr: %s", e.stderr)
        raise RuntimeError(f"pandoc failed: {e.stderr}") from e

    if not output_path.exists():
        raise RuntimeError(
            f"pandoc did not produce output file: {output_path}"
        )

    size_mb = output_path.stat().st_size / (1024 * 1024)
    logger.info("EPUB created: %s (%.2f MB)", output_path, size_mb)

    return output_path
