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
- The annotation stays where the source has it, on page 2, so the reader, the PDF
  and the EPUB open on it. Whether it moves to front matter is open (issue #51).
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

### Reading model (shared)

**`book_text.py`**
- Imported by `build-webui-data.py`, `generate-pdf.py` and `generate-epub.py`; not run directly
- Parses `translation_chunk_NN.md` (the markup convention above) into pages in reading order
- **Joins paragraphs across page seams at build time.** The Markdown stays page-structured
  (side-by-side reading needs it); the outputs read straight through. A page's last paragraph
  runs on into the next page's first paragraph when it stops without ending a sentence, or
  trails off with an ellipsis before a lower-case continuation. It does not join after a
  colon that introduces a quotation or a capital, across headings or fully emphasised lines
  (the dedication), or across a page with no English text
- Reads every `**Original:**` entry of the uncertainty files (all 619), with any extra fields
  such as `**Note:**`, and places each note after the paragraph that contains a phrase it
  quotes from the translation (own page first, then up to three pages either side); a note
  that quotes nothing findable follows the last paragraph of its page, or of the nearest
  earlier page with text
- Tests: `uv run pytest tests/test_book_text.py`

### Data Aggregation

**`build-webui-data.py`**
- Builds the web reader's data, organised as the book is: front matter (pages 2–3), four parts
  with their chapters, and the closing disclaimer, from the part, chapter and disclaimer
  headings of the markup convention above. Stops with an error unless there are four parts,
  each with chapters numbered from 1
- Reads: `book/translations/v1/original_chunk_*.md` (Ukrainian), and through `book_text.py` the
  English `translation_chunk_*.md` and `translation_chunk_*_uncertainty.md`
- A page where one chapter ends and the next begins is split between the two chapters. The
  English splits at the heading; the Ukrainian at the chapter number the source carries inline.
  Where that number is not on the page, the page's Ukrainian stays whole with one chapter and
  the other says so (the build lists these pages)
- Each page gets `blocks` for the reader, each marked for English mode, side-by-side mode or
  both: a paragraph that crosses a seam appears whole in English mode (on the page where it
  ends, with a margin reference where each page begins) and split as written side by side.
  Headings stop paragraphs running on, so none crosses a chapter boundary
- Also writes a page-to-chapter index and the page ranges of the retired chunk pages, so that
  old `/book/` and `/chunk/NN/` addresses and page numbers resolve to chapters
- Outputs: `webui/src/data/translation-data.json`
- Usage: `python3 tools/build-webui-data.py`
- Called automatically by `npm run dev` and `npm run build` in webui/

### PDF and EPUB Export

**`generate-pdf.py`** and **`generate-epub.py`**
- Render the translation as books: cover, title page, edition notice, contents, part and
  chapter openers, the author's afterword; the PDF has bookmarks, the EPUB has navigation
  by part and chapter and one file per chapter
- Continuous text from `book_text.py`: no chunk/page structure, paragraphs joined across
  page seams; with notes, each note follows the paragraph it refers to
- Options:
  - `--output <path>` - Output file path (default: `dist/dance-of-the-fool.pdf` / `.epub`)
  - `--include-uncertainties` - Add each translator's note after the paragraph it refers to
- Usage:
  ```bash
  python3 tools/generate-pdf.py --output dist/dance-of-the-fool.pdf
  python3 tools/generate-epub.py --output dist/dance-of-the-fool-annotated.epub --include-uncertainties
  ```
- Requires: `reportlab`, `pyphen`, `pillow` (PDF); `ebooklib`, `pillow` (EPUB)
- Output: A5 PDF set in Literata (`fonts/`, OFL); EPUB 3 that passes EPUBCheck

**`book_structure.py`**
- Shared by both generators: shapes `book_text.py`'s continuous text into front matter,
  parts, chapters and back matter, following the markup convention above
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
