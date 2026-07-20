# pdf-epub-converter

Convert PDF documents to EPUB ebooks with preserved formatting, embedded
graphics, footnotes, and cross-references.

## Pipeline

```
PDF ──[marker]──▶ markdown + metadata + images ──[normalize]──▶ chapters/*.md ──[pandoc]──▶ .epub
```

1. **Extract** — [marker-pdf](https://github.com/VikParuchuri/marker) converts
   the PDF to structured markdown with formatting, tables, equations, and
   extracted images.
2. **Normalize** — the markdown is split into chapters, footnotes are converted
   to Pandoc syntax, cross-references (TOC links, citations, figure/table refs,
   external URLs) are resolved, and image paths are normalised.
3. **Compile** — [Pandoc](https://pandoc.org/) assembles the chapters into a
   valid EPUB3 with a navigation document, embedded images, and CSS styling.

## Prerequisites

- Python 3.10–3.13
- [Pandoc](https://pandoc.org/installing.html) (`brew install pandoc`)
- PyTorch (auto-installed with marker-pdf)

## GPU acceleration

The tool auto-detects the best available compute device at startup:

| Device | When | Notes |
|--------|------|-------|
| **CUDA** | NVIDIA GPU available | Fastest; uses bfloat16 |
| **MPS** | Apple Silicon (M1/M2/M3+) | Apple Metal; some model layers fall back to CPU |
| **CPU** | No GPU | Works everywhere, slower |

Override with `--device cuda|mps|cpu|auto`. The detected device is logged at startup:

```
[INFO] pdf_epub_converter.device: Using torch device: mps (auto-detected)
```

## Installation

```bash
uv pip install -e ".[dev]"
```

## Model warmup

marker downloads ~1–2 GB of model weights on first use. Pre-download them:

```bash
pdf2epub download-models
```

## Usage

### Convert a single PDF

```bash
pdf2epub convert input.pdf -o output.epub
```

Options:

```
--force-ocr              Force OCR on all pages (fixes garbled text)
--strip-ocr              Strip existing OCR text and re-OCR
--page-range 0,5-10      Convert only specified pages
--split-level 1          Heading level to split chapters at (default: 1)
--device {cuda,mps,cpu,auto}
                         Compute device for ML inference (default: auto-detect)
--css PATH               Custom EPUB stylesheet
--meta KEY=VAL            Override metadata (title, author, lang, ...)
--bibliography PATH       BibTeX file for CSL citation rendering
--keep-md DIR            Keep intermediate markdown for inspection
--workdir DIR            Working directory (default: temp)
--workers N              Number of marker conversion workers
```

### Batch convert

```bash
pdf2epub batch ./pdfs/ -o ./epubs/
```

### Docker

```bash
docker build -t pdf2epub .
docker run --rm -v /path/to/pdfs:/data -v pdf2epub-models:/models \
    pdf2epub convert /data/input.pdf -o /data/output.epub
```

## Cross-reference handling

| Type | Handling |
|------|----------|
| Internal TOC | PDF bookmarks → anchor links + Pandoc-generated EPUB nav |
| Citations `[1]`, `[Smith 2020]` | Linked to bibliography entries; CSL via `--bibliography` |
| Footnotes/endnotes | Converted to Pandoc `[^id]` syntax, rendered as EPUB notes |
| External URLs | Preserved as markdown links |
| Figure/table refs | Linked to caption anchors |

## License

GPL-3.0-or-later (inherited from marker-pdf).
