# pdf-epub-converter

## Dev commands

```sh
uv pip install -e ".[dev]"    # install project + dev deps
ruff check src tests           # lint (line-length 100)
mypy src tests                 # typecheck
pytest                         # unit tests only
pytest -m e2e                  # e2e tests (requires marker models + pandoc + PDF fixture)
pytest --cov=pdf_epub_converter
```

## CLI flags

- `--resume` — skip extraction/normalization if cached in `workdir/.resume/`

## Architecture

Three-stage pipeline: **PDF → [marker-pdf] → normalize → [pandoc] → EPUB**

```
extract/marker_extractor.py  →  normalize/*.py  →  compile/pandoc_compiler.py
```

- `extract` — wraps marker-pdf's ML-based `PdfConverter`; returns markdown + images + metadata
- `normalize` — pure Python; saves images, converts footnotes to `[^id]`, resolves cross-refs, splits by heading into chapters, renders TOC + frontmatter
- `compile` — shell out to pandoc CLI; produces EPUB3

## Critical quirks

- **Device detection must run before any marker import.** `configure_device()` sets `TORCH_DEVICE` env var; marker caches it at import time.
- **Metadata auto-detected from PDF:** title/author/language extracted from PDF info dict (marker-pdf metadata), falling back to TOC → filename. Cover image auto-detected from first extracted image page. All overridable via `--meta`.
- **Pandoc is a runtime dependency** (system binary, not a Python package). Not installed by `pip install`.
- **src-layout** — package lives under `src/pdf_epub_converter/`. Hatchling build.
- **marker-pdf models** (~1–2 GB) download on first use; also triggered by `pdf2epub download-models`. Stored in `models/` (gitignored).
- **No CI/CD, no pre-commit** — run lint/typecheck/test manually.
- **e2e fixture** — requires `PDF2EPUB_TEST_FIXTURE` env var pointing to a PDF, or a hardcoded path in `tests/conftest.py`.
- **`tmp/`** is gitignored but can contain artifacts from prior conversions.
