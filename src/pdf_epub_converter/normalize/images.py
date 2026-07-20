"""Persist extracted images and normalize image references in markdown."""
from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

# Match markdown image syntax: ![alt](path)
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def save_images(
    images: dict[str, bytes],
    output_dir: Path,
) -> dict[str, str]:
    """Save image bytes to output_dir/images/.

    Returns a mapping of original_filename -> relative_path_for_markdown.
    """
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    path_map: dict[str, str] = {}
    for filename, data in images.items():
        # Clean filename - marker sometimes returns paths with subdirs
        clean_name = Path(filename).name
        if not clean_name:
            clean_name = f"image_{hash(filename) & 0xFFFFFF:x}.png"

        dest = images_dir / clean_name

        # Avoid name collisions
        if dest.exists():
            stem = dest.stem
            suffix = dest.suffix
            i = 1
            while dest.exists():
                dest = images_dir / f"{stem}_{i}{suffix}"
                i += 1
            clean_name = dest.name

        dest.write_bytes(data)
        # Relative path for markdown references (relative to chapter dir)
        path_map[filename] = f"images/{clean_name}"
        logger.debug("Saved image: %s -> %s", filename, dest)

    return path_map


def rewrite_image_paths(markdown: str, path_map: dict[str, str]) -> str:
    """Rewrite image paths in markdown to use relative paths.

    marker's image paths may be bare filenames or relative paths.
    We normalize them to point to images/<filename>.
    """
    def _rewrite(match: re.Match) -> str:
        alt = match.group(1)
        path = match.group(2)

        # Try exact match first
        if path in path_map:
            new_path = path_map[path]
        else:
            # Try basename match
            basename = Path(path).name
            if basename in path_map:
                new_path = path_map[basename]
            else:
                # Try without extension variations
                for orig, mapped in path_map.items():
                    if Path(orig).name == basename:
                        new_path = mapped
                        break
                else:
                    # Keep original if no mapping found
                    new_path = path

        return f"![{alt}]({new_path})"

    return _IMAGE_RE.sub(_rewrite, markdown)
