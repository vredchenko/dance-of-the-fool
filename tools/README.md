# Tools

Utility scripts for processing and exporting translation data.

## Available Tools

### Data Aggregation

**`build-webui-data.py`**
- Aggregates translation chunks into structured JSON for the web UI
- Reads: `book/originals/chunks/chunk_*.json`, `book/translations/v1/translation_chunk_*.md`, `book/translations/v1/translation_chunk_*_uncertainty.md`
- Outputs: `webui/src/data/translation-data.json`
- Usage: `python3 tools/build-webui-data.py`
- Called automatically by `npm run dev` and `npm run build` in webui/

### PDF and EPUB Export

**`generate-pdf.py`** and **`generate-epub.py`**
- Render the translation as books: cover, title page, edition notice, contents, part and
  chapter openers, the author's afterword; the PDF has bookmarks, the EPUB has navigation
  by part and chapter and one file per chapter
- Options:
  - `--output <path>` - Output file path (default: `dist/dance-of-the-fool.pdf` / `.epub`)
  - `--include-uncertainties` - Add the translator's notes after each chapter
- Usage:
  ```bash
  python3 tools/generate-pdf.py --output dist/dance-of-the-fool.pdf
  python3 tools/generate-epub.py --output dist/dance-of-the-fool-annotated.epub --include-uncertainties
  ```
- Requires: `reportlab`, `pyphen`, `pillow` (PDF); `ebooklib`, `pillow` (EPUB)
- Output: A5 PDF set in Literata (`fonts/`, OFL); EPUB 3 that passes EPUBCheck

**`book_structure.py`**
- Shared by both generators: reads the chunks as front matter, parts, chapters and back
  matter, drops scaffolding, joins paragraphs split by page seams, attaches notes to chapters
- Run it on its own to print the structure and any warnings: `python3 tools/book_structure.py`;
  add `--strict` to exit non-zero on a warning, as the release workflow does
- Details: [`docs/TRANSLATION_EXPORT.md`](../docs/TRANSLATION_EXPORT.md)

## Quick Start

Install dependencies:

```bash
# All export tools
pip install -e ".[export-tools]"

# Or individually
pip install reportlab ebooklib pyphen pillow
```

Generate all formats:

```bash
# Using the regeneration script (recommended)
python3 tools/regenerate_all.py
# or
./regenerate-all.sh

# Or individually:
# Clean versions
python3 tools/generate-pdf.py --output dist/translation.pdf
python3 tools/generate-epub.py --output dist/translation.epub

# With translator notes
python3 tools/generate-pdf.py --output dist/translation-with-notes.pdf --include-uncertainties
python3 tools/generate-epub.py --output dist/translation-with-notes.epub --include-uncertainties
```

## Additional Tools

**`regenerate_all.py`**
- Regenerates all output formats in one go
- Runs build-webui-data, generate-pdf (both versions), and generate-epub (both versions)
- Available as CLI command: `regenerate-all` (after installing with pip/uv)

**`extract-cover.py`**
- Extracts page 1 from the PDF as a high-quality PNG for webui background

**`normalize-markdown.py`**
- Normalizes all translation markdown files to consistent format

**`normalize-ukrainian-linebreaks.py`**
- Normalizes line breaks in Ukrainian text chunks (removes PDF layout artifacts)

## See Also

- `../pyproject.toml` - Dependency definitions
- `../README.md` - Main project documentation
