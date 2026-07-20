"""End-to-end tests: PDF to EPUB conversion against a real PDF fixture.

These tests require marker model weights and pandoc. They are marked as 'e2e'
and can be skipped via: pytest -m "not e2e"
"""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from pdf_epub_converter.config import ConversionConfig
from pdf_epub_converter.pipeline import run_conversion

pytestmark = pytest.mark.e2e


class TestE2EConversion:
    """Full pipeline tests against the DDD book PDF fixture."""

    def test_basic_conversion(self, test_pdf: Path, tmp_path: Path):
        """Convert a real PDF and verify EPUB output."""
        output = tmp_path / "output.epub"
        config = ConversionConfig(
            input_path=test_pdf,
            output_path=output,
            page_range="0-5",
            split_level=1,
        )
        epub_path = run_conversion(config)
        assert epub_path.exists()
        assert epub_path.stat().st_size > 0
        assert epub_path.suffix == ".epub"

    def test_epub_is_valid_zip(self, test_pdf: Path, tmp_path: Path):
        """EPUB is a valid zip archive with required structure."""
        output = tmp_path / "output.epub"
        config = ConversionConfig(
            input_path=test_pdf,
            output_path=output,
            page_range="0-3",
        )
        epub_path = run_conversion(config)
        assert zipfile.is_zipfile(epub_path)
        with zipfile.ZipFile(epub_path) as zf:
            names = zf.namelist()
            assert "META-INF/container.xml" in names
            assert any(n.endswith(".opf") for n in names)

    def test_epub_has_toc(self, test_pdf: Path, tmp_path: Path):
        """EPUB contains a table of contents (nav doc or ncx)."""
        output = tmp_path / "output.epub"
        config = ConversionConfig(
            input_path=test_pdf,
            output_path=output,
            page_range="0-10",
            toc_depth=3,
        )
        epub_path = run_conversion(config)
        with zipfile.ZipFile(epub_path) as zf:
            names = zf.namelist()
            assert any("nav" in n.lower() or n.endswith(".ncx") for n in names)

    def test_keep_md_produces_files(self, test_pdf: Path, tmp_path: Path):
        """--keep-md saves intermediate markdown files."""
        keep_dir = tmp_path / "md"
        output = tmp_path / "output.epub"
        config = ConversionConfig(
            input_path=test_pdf,
            output_path=output,
            page_range="0-3",
            keep_md=keep_dir,
        )
        run_conversion(config)
        assert keep_dir.exists()
        md_files = list(keep_dir.glob("*.md"))
        assert len(md_files) >= 1

    def test_metadata_override(self, test_pdf: Path, tmp_path: Path):
        """--meta overrides appear in the EPUB metadata."""
        output = tmp_path / "output.epub"
        config = ConversionConfig(
            input_path=test_pdf,
            output_path=output,
            page_range="0-2",
            meta_overrides={"title": "Test Book Title", "author": "Test Author"},
        )
        run_conversion(config)
        with zipfile.ZipFile(output) as zf:
            opf_files = [n for n in zf.namelist() if n.endswith(".opf")]
            assert opf_files
            opf_content = zf.read(opf_files[0]).decode("utf-8")
            assert "Test Book Title" in opf_content
            assert "Test Author" in opf_content
