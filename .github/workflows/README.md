# GitHub Actions Workflows

CI/CD for building and publishing the translation outputs.

## Workflows

### `release.yml` — Release (primary)

**Trigger:** pushing a `vX.Y.Z` tag (or manual dispatch with a version input).

Builds every output and publishes a **GitHub Release** with the files attached.
It verifies the pushed tag matches the root `VERSION` file, then builds:

| Asset (stable name) | Contents |
|---------------------|----------|
| `dance-of-the-fool.pdf` | Translation, clean |
| `dance-of-the-fool-annotated.pdf` | Translation + translator's notes |
| `dance-of-the-fool.epub` | Translation, clean |
| `dance-of-the-fool-annotated.epub` | Translation + translator's notes |
| `dance-of-the-fool-web.zip` | Static web reader bundle |

Because the asset names are stable, `releases/latest/download/<name>` always
resolves to the newest build. See [`docs/VERSIONING.md`](../../docs/VERSIONING.md)
for the version scheme and how to cut a release.

Before building, it runs `tools/check-structure.py` and `tools/book_structure.py --strict`
and stops if the markup breaks the convention, a chapter is missing or duplicated, or a
translator's note would be lost, so a release cannot ship a broken contents. Before
publishing, it runs EPUBCheck on both EPUBs and stops on any error.

### `build-downloads.yml` — Build downloads (pull requests)

**Trigger:** a pull request that touches `book/translations/`, `tools/` or `VERSION`
(or manual dispatch).

Runs the same structure checks, builds the two PDFs and two EPUBs, runs EPUBCheck,
and attaches the four files to
the workflow run for 30 days so they can be opened before merging. Nothing is published.

### `deploy-pages.yml` — Deploy web reader to GitHub Pages

**Trigger:** push to `main` (or manual dispatch).

Builds the `webui/` Astro app with the Pages base path and deploys it to
GitHub Pages (<https://vredchenko.github.io/dance-of-the-fool/>).

### `build-webui.yml` — Build WebUI bundle (ad-hoc)

**Trigger:** manual dispatch.

Builds only the static webui bundle and uploads it as a 90-day artifact. Handy
for previewing a build without deploying or cutting a release.

## Local testing

```bash
# WebUI
python3 tools/build-webui-data.py
cd webui && npm ci && npm run build

# PDF
python3 tools/generate-pdf.py --output dist/test.pdf
python3 tools/generate-pdf.py --output dist/test-notes.pdf --include-uncertainties

# EPUB
python3 tools/generate-epub.py --output dist/test.epub
python3 tools/generate-epub.py --output dist/test-notes.epub --include-uncertainties

# Or regenerate everything
./regenerate-all.sh   # or: python3 tools/regenerate_all.py
```

## Dependencies (installed automatically in CI)

- Python 3.11 · ReportLab, pyphen, Pillow (PDF) · ebooklib (EPUB) · EPUBCheck (Java)
- Node.js 24 (webui build; Astro 7 needs 22.23.4 or later)
- Literata is vendored in `tools/fonts/`; DejaVu covers the few glyphs it lacks
