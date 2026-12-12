# Translation export: PDF and EPUB

`tools/generate-pdf.py` and `tools/generate-epub.py` turn the Markdown translation in
`book/translations/v1/` into the downloadable books. Both read the text through
`tools/book_structure.py`, which sits on the shared reading model in `tools/book_text.py`,
so the PDF bookmarks and the EPUB navigation always agree, and the downloads join pages
and place notes as the web reader does.

## Build

```bash
uv sync --extra export-tools

uv run python3 tools/generate-pdf.py  --output dist/dance-of-the-fool.pdf
uv run python3 tools/generate-pdf.py  --output dist/dance-of-the-fool-annotated.pdf  --include-uncertainties
uv run python3 tools/generate-epub.py --output dist/dance-of-the-fool.epub
uv run python3 tools/generate-epub.py --output dist/dance-of-the-fool-annotated.epub --include-uncertainties

# Print the structure the generators will use, with any warnings
uv run python3 tools/book_structure.py

# The same, but exit non-zero on any warning (the release workflow runs this)
uv run python3 tools/book_structure.py --strict
```

Dependencies: ReportLab, pyphen (hyphenation), Pillow (cover), ebooklib. Each build takes a
few seconds. The version printed in the books comes from the root `VERSION` file; set
`SOURCE_DATE_EPOCH` to fix the build date.

## What goes in

| | PDF | EPUB |
|---|---|---|
| Page | A5, Literata 10/14.6 pt, justified and hyphenated | Reader's choice; book CSS with no colours, so reader themes work |
| Front matter | Cover, blurb, title page, edition notice, dedication, clickable contents | Same, plus a declared cover image |
| Navigation | Bookmarks by part and chapter; the outline opens with the file | `nav.xhtml` and `toc.ncx` by part and chapter; landmarks |
| Structure | Part openers on their own page; each chapter starts a page | One file per part opener and per chapter |
| Metadata | Title, author, subject, keywords, language | Title, author (with file-as and Ukrainian spelling), description, subjects, date, source ISBN, rights, accessibility; identifier per version and variant |
| Notes (annotated) | After the paragraph they refer to, set off by a rule | After the paragraph they refer to, in a box with a side rule |

The edition notice carries the fan-translation disclaimer, the version and build date,
and links to the site and the repository. Its wording lives in `book_structure.colophon()`.

## How the structure is read

`book_text.reading_stream()` reads the chunks in order, joins paragraphs that a
source-page seam cut in two and places each translator's note after the paragraph it
refers to (see `tools/book_text.py`). `book_structure.load_book()` then follows the
markup convention (`tools/book_markup.py`, described in `tools/README.md`):

- `# Annotation` starts the blurb; `# The Dance of the Fool` the title page, whose italic
  lines are the dedication;
- `# Part N: Title` starts a part and `### N` a chapter;
- `**T H E   E N D**` closes the novel, followed by the place and years of writing;
- `# DISCLAIMER` starts the author's afterword.

A note on a part title stays with the part and shows on its opener; a note on any other
heading goes with the next paragraph. The model warns about anything that does not fit:
a gap or duplicate in a part's chapter numbers, an untitled part, text outside these
sections, or a note that did not make it into the book. `--strict` turns warnings into a
failure, and the release runs it after `tools/check-structure.py`.

Quotes, apostrophes and `...` are set typographically at build time; the Markdown is
not changed.

## Fonts

The PDF embeds Literata (SIL Open Font License, `tools/fonts/OFL.txt`), which covers
Latin and Cyrillic. Characters it lacks fall back to DejaVu Serif when that is installed.
The EPUB embeds no fonts and leaves the choice to the reading system.

## Validation

The release workflow checks the structure (above) before building and runs
[EPUBCheck](https://www.w3.org/publishing/epubcheck/) on both EPUBs, and stops if either
reports a problem. Pull requests that touch the text or the tools
build all four files and attach them to the workflow run
(`.github/workflows/build-downloads.yml`). To check locally:

```bash
pip install epubcheck   # bundles the EPUBCheck jar; needs Java 11+
epubcheck dist/dance-of-the-fool.epub
```
