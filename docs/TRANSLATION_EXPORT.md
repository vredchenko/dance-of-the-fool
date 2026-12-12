# Translation export: PDF and EPUB

`tools/generate-pdf.py` and `tools/generate-epub.py` turn the Markdown translation in
`book/translations/v1/` into the downloadable books. Both read the text through
`tools/book_structure.py`, so the PDF bookmarks and the EPUB navigation always agree.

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
| Notes (annotated) | After each chapter | After each chapter, as an endnotes section |

The edition notice carries the fan-translation disclaimer, the version and build date,
and links to the site and the repository. Its wording lives in `book_structure.colophon()`.

## How the structure is read

`book_structure.load_book()` walks the chunks in order and:

- drops production scaffolding: chunk headers, `## Page N` markers, the cover
  placeholder, the flattened contents list and `End of Chunk` lines;
- recognises parts (`### Part N: Title`, and the older `**Part N**`, `## Part N`,
  `# Part N` with the title on the next line) and chapters (`#### N`, and the older
  `### N`, `**N**`, `## Page N (Section N)`);
- joins paragraphs that a source-page seam cut in two;
- keeps the annotation (blurb), the dedication, the closing *The End* and the author's
  afterword;
- reads every translator's note (`**Original:** / **Question:** / **Current translation:**`)
  and attaches it to the chapter its page belongs to.

It warns when a part has gaps in its chapter numbers, which shows up as a missing entry
in the contents.

Quotes, apostrophes and `...` are set typographically at build time; the Markdown is
not changed.

## Fonts

The PDF embeds Literata (SIL Open Font License, `tools/fonts/OFL.txt`), which covers
Latin and Cyrillic. Characters it lacks fall back to DejaVu Serif when that is installed.
The EPUB embeds no fonts and leaves the choice to the reading system.

## Validation

The release workflow runs [EPUBCheck](https://www.w3.org/publishing/epubcheck/) on both
EPUBs and stops if it reports an error. Pull requests that touch the text or the tools
build all four files and attach them to the workflow run
(`.github/workflows/build-downloads.yml`). To check locally:

```bash
pip install epubcheck   # bundles the EPUBCheck jar; needs Java 11+
epubcheck dist/dance-of-the-fool.epub
```
