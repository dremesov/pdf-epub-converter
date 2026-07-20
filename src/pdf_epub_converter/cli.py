"""CLI entry point: pdf2epub command."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from pdf_epub_converter import __version__
from pdf_epub_converter.config import ConversionConfig
from pdf_epub_converter.extract.marker_extractor import MarkerExtractor
from pdf_epub_converter.pipeline import run_batch, run_conversion

logger = logging.getLogger("pdf2epub")


def _setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _parse_meta(items: list[str]) -> dict[str, str]:
    """Parse --meta KEY=VAL arguments into a dict."""
    result: dict[str, str] = {}
    for item in items:
        if "=" in item:
            key, val = item.split("=", 1)
            result[key.strip()] = val.strip()
        else:
            logger.warning("Ignoring malformed --meta: %s (expected KEY=VAL)", item)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pdf2epub",
        description="Convert PDF to EPUB via structured markdown with cross-references.",
    )
    parser.add_argument("--version", action="version", version=f"pdf2epub {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- convert ---
    convert_parser = subparsers.add_parser("convert", help="Convert a single PDF to EPUB")
    convert_parser.add_argument("input", type=Path, help="Input PDF file")
    convert_parser.add_argument("-o", "--output", type=Path, default=None, help="Output EPUB path")
    convert_parser.add_argument("--force-ocr", action="store_true", help="Force OCR on all pages")
    convert_parser.add_argument("--strip-ocr", action="store_true", help="Strip existing OCR and re-OCR")
    convert_parser.add_argument("--page-range", type=str, default=None, help="Page range e.g. '0,5-10,20'")
    convert_parser.add_argument("--split-level", type=int, default=1, help="Heading level to split chapters at (default: 1)")
    convert_parser.add_argument("--css", type=Path, default=None, help="Custom EPUB stylesheet")
    convert_parser.add_argument("--bibliography", type=Path, default=None, help="BibTeX file for CSL citations")
    convert_parser.add_argument("--toc-depth", type=int, default=3, help="TOC depth (default: 3)")
    convert_parser.add_argument("--meta", action="append", default=[], help="Metadata override: --meta title=... --meta author=...")
    convert_parser.add_argument("--keep-md", type=Path, default=None, help="Keep intermediate markdown in this dir")
    convert_parser.add_argument("--workdir", type=Path, default=None, help="Working directory")
    convert_parser.add_argument("--resume", action="store_true", help="Resume from cached extraction/normalization in workdir")
    convert_parser.add_argument("--workers", type=int, default=1, help="Number of marker workers")
    convert_parser.add_argument(
        "--device",
        type=str,
        default=None,
        choices=["cuda", "mps", "cpu", "auto"],
        help="Compute device for marker ML inference (default: auto-detect)",
    )

    # --- batch ---
    batch_parser = subparsers.add_parser("batch", help="Convert all PDFs in a directory")
    batch_parser.add_argument("input_dir", type=Path, help="Directory containing PDF files")
    batch_parser.add_argument("-o", "--output-dir", type=Path, default=Path("./epubs"), help="Output directory")
    batch_parser.add_argument("--force-ocr", action="store_true")
    batch_parser.add_argument("--strip-ocr", action="store_true")
    batch_parser.add_argument("--page-range", type=str, default=None)
    batch_parser.add_argument("--split-level", type=int, default=1)
    batch_parser.add_argument("--css", type=Path, default=None)
    batch_parser.add_argument("--bibliography", type=Path, default=None)
    batch_parser.add_argument("--toc-depth", type=int, default=3)
    batch_parser.add_argument("--meta", action="append", default=[])
    batch_parser.add_argument("--keep-md", type=Path, default=None)
    batch_parser.add_argument("--workdir", type=Path, default=None)
    batch_parser.add_argument("--resume", action="store_true", help="Resume from cached extraction/normalization in workdir")
    batch_parser.add_argument("--workers", type=int, default=1)
    batch_parser.add_argument(
        "--device",
        type=str,
        default=None,
        choices=["cuda", "mps", "cpu", "auto"],
        help="Compute device for marker ML inference (default: auto-detect)",
    )

    # --- download-models ---
    dl_parser = subparsers.add_parser("download-models", help="Pre-download marker model weights")
    dl_parser.add_argument(
        "--device",
        type=str,
        default=None,
        choices=["cuda", "mps", "cpu", "auto"],
        help="Compute device (default: auto-detect)",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    _setup_logging(getattr(args, "verbose", False))

    if args.command == "download-models":
        device = args.device if args.device and args.device != "auto" else None
        extractor = MarkerExtractor(device=device)
        extractor.download_models()
        print("Model weights downloaded and cached.")
        return 0

    if args.command == "convert":
        output = args.output or Path(args.input.stem + ".epub")
        device = args.device if args.device and args.device != "auto" else None
        config = ConversionConfig(
            input_path=args.input,
            output_path=output,
            force_ocr=args.force_ocr,
            strip_ocr=args.strip_ocr,
            page_range=args.page_range,
            workers=args.workers,
            device=device,
            split_level=args.split_level,
            css_path=args.css,
            bibliography=args.bibliography,
            toc_depth=args.toc_depth,
            meta_overrides=_parse_meta(args.meta),
            keep_md=args.keep_md,
            workdir=args.workdir,
            resume=args.resume,
        )
        try:
            from pdf_epub_converter.device import get_device_info
            info = get_device_info()
            logger.info("Device: %s (%s, VRAM: %s)", info["gpu"], info["device"], info["vram"])
            epub_path = run_conversion(config)
            print(f"\n✓ EPUB created: {epub_path}")
            return 0
        except Exception as e:
            logger.error("Conversion failed: %s", e, exc_info=args.verbose)
            return 1

    if args.command == "batch":
        from pdf_epub_converter.config import ConversionConfig as CC

        config_template = CC(
            input_path=args.input_dir,  # placeholder
            output_path=args.output_dir,
            force_ocr=args.force_ocr,
            strip_ocr=args.strip_ocr,
            page_range=args.page_range,
            workers=args.workers,
            device=args.device if args.device and args.device != "auto" else None,
            split_level=args.split_level,
            css_path=args.css,
            bibliography=args.bibliography,
            toc_depth=args.toc_depth,
            meta_overrides=_parse_meta(args.meta),
            keep_md=args.keep_md,
            workdir=args.workdir,
            resume=args.resume,
        )
        results = run_batch(args.input_dir, args.output_dir, config_template)
        print(f"\n✓ Converted {len(results)} files to {args.output_dir}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
