# Tools

Utility scripts for processing and exporting translation data.

## Markup convention

The translation lives in `book/translations/v1/translation_chunk_NN.md`, one file
per 12 source pages. Every file follows the same markup, so each output can find
the book's structure. `tools/book_markup.py` holds the patterns;
`tools/check-structure.py` enforces them.

| Element | Markup | Example |
|---|---|---|
| File header | First line only | `# Translation: Pages 61-72 (Chunk 06/39)` |
| Page marker | One per source page, in order, never repeated, nothing after the number | `## Page 61` |
| Annotation | Page 2 only: heading, then the publisher's blurb up to the next page marker | `# Annotation` |
| Title and dedication | Page 3 only: the title, then the dedication in italics | `# The Dance of the Fool` |
| Part | Number and title on one line, where the part opens | `# Part 2: The Girl with the Rabbit on Her Lap` |
| Chapter | Bare number; numbering restarts in each part | `### 1` |
| Disclaimer | The author's afterword, page 466 | `# DISCLAIMER` |

- Headings sit on their own line with a blank line before and after. A chapter
  that opens on a new page goes after that page's marker.
- No other heading forms: not `**1**`, not `#### 1`, not a chapter number inside a
  page marker. No section breaks (`***`, `---`): the source has none.
- No production notes in the text (placeholders, "End of chunk", "continued").
  Notes about the translation go in `translation_chunk_NN_uncertainty.md`.
- The annotation is book metadata, not reading text: the web build moves it out of
  the reader into `annotation` in the data file; the PDF and EPUB put it on the page
  after the title page, and the EPUB also uses it as the book description.
- Names and recurring terms: [`book/GLOSSARY.md`](../book/GLOSSARY.md).

The book has 4 parts with 9, 33, 18 and 15 chapters. Check before committing:

```bash
python3 tools/check-structure.py          # summary; exit 1 on any problem
python3 tools/check-structure.py --toc    # every chapter with its page
```

## Available Tools

### Structure

**`check-structure.py`**
- Checks the markup convention above and compares parts and chapters with the
  source EPUB (`book/originals/`)
- Standard library only; runs in CI before the web, PDF and EPUB builds

**`book_markup.py`**
- The convention's patterns and helpers, shared by the checks and the builds

### Data Aggregation

**`build-webui-data.py`**
- Aggregates translation chunks into structured JSON for the web UI
- Reads: `book/originals/chunks/chunk_*.json`, `book/translations/v1/translation_chunk_*.md`, `book/translations/v1/translation_chunk_*_uncertainty.md`
- Outputs: `webui/src/data/translation-data.json`
- Usage: `python3 tools/build-webui-data.py`
- Called automatically by `npm run dev` and `npm run build` in webui/

### PDF Export

**`generate-pdf.py`**
- Generates reader-friendly PDF from English translation
- Removes chunk/page structure for natural book flow
- Options:
  - `--output <path>` - Output file path (default: `dist/translation.pdf`)
  - `--include-uncertainties` - Include translator notes
- Usage:
  ```bash
  python3 tools/generate-pdf.py --output dist/translation.pdf
  python3 tools/generate-pdf.py --output dist/translation-with-notes.pdf --include-uncertainties
  ```
- Requires: `reportlab>=4.0.0`
- Output: Letter-size PDF (1.1 MB clean, 1.2 MB with notes)

### EPUB Export

**`generate-epub.py`**
- Generates reader-friendly EPUB e-book from English translation
- Organizes 39 chunks into 6 natural chapters
- Options:
  - `--output <path>` - Output file path (default: `dist/translation.epub`)
  - `--include-uncertainties` - Include translator notes
- Usage:
  ```bash
  python3 tools/generate-epub.py --output dist/translation.epub
  python3 tools/generate-epub.py --output dist/translation-with-notes.epub --include-uncertainties
  ```
- Requires: `ebooklib>=0.18`
- Output: EPUB 3 format (369K clean, 397K with notes)

## Quick Start

Install dependencies:

```bash
# All export tools
pip install -e ".[export-tools]"

# Or individually
pip install reportlab ebooklib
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
