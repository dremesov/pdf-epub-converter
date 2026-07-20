"""Marker PDF extractor: PDF → markdown + metadata + images."""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pdf_epub_converter.config import BookMetadata, ConversionConfig
from pdf_epub_converter.device import DeviceType, configure_device

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """Output of the marker extraction stage."""

    markdown: str
    metadata: dict[str, Any]
    images: dict[str, bytes]  # filename -> raw bytes
    book_metadata: BookMetadata


class MarkerExtractor:
    """Wraps marker's PdfConverter for controlled extraction."""

    def __init__(self, device: str | DeviceType | None = None) -> None:
        # Configure device BEFORE any marker/surya imports
        configure_device(device)
        self._converter: Any = None
        self._artifact_dict: Any = None

    def _get_converter(self, config_parser: Any | None = None) -> Any:
        """Lazy-load marker converter (heavy: loads ML models)."""
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict

        if self._artifact_dict is None:
            logger.info("Loading marker models (this may take a moment)...")
            self._artifact_dict = create_model_dict()
            logger.info("Marker models loaded.")

        if config_parser is not None:
            return PdfConverter(
                config=config_parser.generate_config_dict(),
                artifact_dict=self._artifact_dict,
                processor_list=config_parser.get_processors(),
                renderer=config_parser.get_renderer(),
                llm_service=config_parser.get_llm_service(),
            )

        if self._converter is None:
            self._converter = PdfConverter(artifact_dict=self._artifact_dict)
        return self._converter

    def extract(self, pdf_path: Path, config: ConversionConfig) -> ExtractionResult:
        """Run marker on a single PDF and return structured results."""
        from marker.config.parser import ConfigParser
        from marker.output import text_from_rendered

        marker_config: dict[str, Any] = {
            "output_format": "markdown",
        }
        if config.force_ocr:
            marker_config["force_ocr"] = True
        if config.strip_ocr:
            marker_config["strip_existing_ocr"] = True
        if config.page_range:
            marker_config["page_range"] = config.page_range

        config_parser = ConfigParser(marker_config) if marker_config else None
        converter = self._get_converter(config_parser)

        logger.info("Extracting: %s", pdf_path)
        rendered = converter(str(pdf_path))
        text, meta_str, images_raw = text_from_rendered(rendered)

        # metadata is a JSON string from text_from_rendered; the rendered
        # object itself has the parsed .metadata dict
        if isinstance(rendered.metadata, dict):
            meta = rendered.metadata
        elif isinstance(meta_str, dict):
            meta = meta_str
        else:
            import json
            meta = json.loads(meta_str) if meta_str else {}

        # Convert PIL Image objects to raw bytes
        images: dict[str, bytes] = {}
        for filename, img_obj in images_raw.items():
            try:
                if isinstance(img_obj, bytes):
                    images[filename] = img_obj
                elif hasattr(img_obj, "save"):
                    # PIL Image object
                    buf = io.BytesIO()
                    img_format = "PNG"
                    if filename.lower().endswith((".jpg", ".jpeg")):
                        img_format = "JPEG"
                    elif filename.lower().endswith(".gif"):
                        img_format = "GIF"
                    img_obj.save(buf, format=img_format)
                    images[filename] = buf.getvalue()
                else:
                    logger.warning("Unexpected image type for %s: %s", filename, type(img_obj))
            except Exception as e:
                logger.warning("Failed to encode image %s: %s", filename, e)

        book_metadata = self._extract_metadata(meta, config, pdf_path)

        logger.info(
            "Extraction complete: %d chars, %d images, %d TOC entries",
            len(text),
            len(images),
            len(meta.get("table_of_contents", [])),
        )

        return ExtractionResult(
            markdown=text,
            metadata=meta,
            images=images,
            book_metadata=book_metadata,
        )

    def _extract_metadata(
        self,
        meta: dict[str, Any],
        config: ConversionConfig,
        pdf_path: Path,
    ) -> BookMetadata:
        """Build BookMetadata from marker metadata + config overrides."""
        title = pdf_path.stem.replace("_", " ").title()
        toc = meta.get("table_of_contents", [])
        if toc:
            first_title = toc[0].get("title", "").strip()
            if first_title:
                title = first_title

        author = "Unknown"
        language = "en"

        overrides = config.meta_overrides
        title = overrides.get("title", title)
        author = overrides.get("author", author)
        language = overrides.get("lang", overrides.get("language", language))

        return BookMetadata(
            title=title,
            author=author,
            language=language,
            identifier=overrides.get("identifier"),
            publisher=overrides.get("publisher"),
            date=overrides.get("date"),
            description=overrides.get("description"),
            cover_image=overrides.get("cover-image"),
        )

    def download_models(self) -> None:
        """Pre-download marker model weights."""
        from pdf_epub_converter.device import get_device_info

        info = get_device_info()
        logger.info("Device: %s (%s, VRAM: %s)", info["gpu"], info["device"], info["vram"])
        logger.info("Pre-downloading marker model weights...")
        from marker.models import create_model_dict

        create_model_dict()
        logger.info("Model weights downloaded and cached.")
