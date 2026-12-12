#!/usr/bin/env python3
"""
Render the English translation as an EPUB 3 book.

One file per chapter, navigation by part and chapter, a cover, title page, edition
notice, dedication and contents page, and complete package metadata with an identifier
per version. With --include-uncertainties each translator's note follows the paragraph
it refers to (placed by book_text.py).

Usage:
    python3 tools/generate-epub.py --output dist/dance-of-the-fool.epub
    python3 tools/generate-epub.py --output dist/dance-of-the-fool-annotated.epub --include-uncertainties
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import book_structure as bs

try:
    from ebooklib import epub
except ImportError:  # pragma: no cover
    sys.exit("ebooklib is required: pip install ebooklib pillow")

CSS = """
@namespace epub "http://www.idpf.org/2007/ops";

body { margin: 0; padding: 0; line-height: 1.5; }

p {
  margin: 0;
  text-indent: 1.3em;
  text-align: justify;
  -webkit-hyphens: auto; -epub-hyphens: auto; hyphens: auto;
  widows: 2; orphans: 2;
}
p.first, p.break { text-indent: 0; }
p.break { text-align: center; margin: 1em 0; letter-spacing: 0.5em; }
.lead { font-variant: small-caps; letter-spacing: 0.03em; }

.kicker {
  text-indent: 0; text-align: center; font-size: 0.72em; font-weight: normal;
  letter-spacing: 0.25em; text-transform: uppercase; margin: 0 0 1em;
}
hr.rule { border: 0; border-top: 1px solid; width: 3em; margin: 1.4em auto; opacity: 0.6; }

section.part { text-align: center; padding-top: 30%; }
h1.part-title { font-size: 1.6em; font-style: italic; font-weight: normal; margin: 0; line-height: 1.3; }

header.opener { text-align: center; margin: 2.5em 0 2em; page-break-inside: avoid; }
h2.chapter-num { font-size: 2em; font-weight: 600; margin: 0; line-height: 1.2; }
h2.section-title { font-size: 1.5em; font-style: italic; font-weight: normal; margin: 0; }

p.end { text-align: center; text-indent: 0; margin-top: 2.5em; letter-spacing: 0.35em; }
p.end-place { text-align: center; text-indent: 0; font-style: italic; margin-top: 0.4em; }

section.titlepage { text-align: center; padding-top: 18%; }
section.titlepage h1 { font-size: 2em; font-weight: 600; margin: 0; line-height: 1.2; }
section.titlepage p { text-indent: 0; text-align: center; }
p.title-uk { font-style: italic; font-size: 1.1em; margin-top: 0.4em; }
p.author { letter-spacing: 0.2em; text-transform: uppercase; margin-top: 0.5em; }
p.author-uk { font-size: 0.85em; font-style: italic; }
p.translation { font-size: 0.85em; font-style: italic; margin-top: 3em; }

section.blurb { padding-top: 15%; }
section.blurb p { text-indent: 0; text-align: left; margin: 0 0 0.9em; }

section.colophon { padding-top: 20%; }
section.colophon p { font-size: 0.8em; text-indent: 0; text-align: left; margin: 0 0 0.7em; line-height: 1.4; }
section.colophon h1.kicker { text-align: left; }

section.dedication { padding-top: 35%; text-align: center; }
section.dedication p { text-indent: 0; text-align: center; font-style: italic; }

section.contents p { text-indent: 0; text-align: left; }
section.contents p.toc-kicker { font-size: 0.68em; letter-spacing: 0.22em; text-transform: uppercase; margin-top: 1.2em; }
section.contents p.toc-part { font-style: italic; }
section.contents p.toc-chapters { font-size: 0.85em; line-height: 1.9; }
section.contents p.toc-chapters a { margin-right: 0.9em; }
section.contents a { color: inherit; text-decoration: none; }

div.notes { margin: 0.5em 0 1em 0.6em; padding-left: 0.7em; border-left: 1px solid; font-size: 0.8em; line-height: 1.4; }
div.notes p { text-indent: 0; text-align: left; margin: 0; }
div.notes p.note-head { font-size: 0.8em; letter-spacing: 0.18em; text-transform: uppercase; margin-top: 0.6em; }
div.notes p.note-head:first-child { margin-top: 0; }

nav ol { list-style: none; }
"""

_CYRILLIC_RUN = re.compile(
    r"[\u0400-\u04ff][\u0400-\u04ff\u2019'\-\s]*[\u0400-\u04ff]|[\u0400-\u04ff]"
)


def mark_ukrainian(markup: str) -> str:
    """Tag runs of Cyrillic so reading systems pick the right language (and voice)."""
    parts = re.split(r"(<[^>]+>)", markup)
    for i, part in enumerate(parts):
        if part.startswith("<"):
            continue
        parts[i] = _CYRILLIC_RUN.sub(
            lambda m: f'<span lang="uk">{m.group(0)}</span>', part
        )
    return "".join(parts)


def md(text: str) -> str:
    return mark_ukrainian(
        bs.inline_markup(
            text,
            ("<b>", "</b>"),
            ("<i>", "</i>"),
            link=lambda url, label: f'<a href="{url}">{label}</a>',
        )
    )


def lead_in(markup: str) -> str:
    m = re.match(r"^(\S+(?:\s+\S+){0,2})(\s.*)?$", markup, re.DOTALL)
    if not m or any(ch in m.group(1) for ch in "<>&"):
        return markup
    return f'<span class="lead">{m.group(1)}</span>{m.group(2) or ""}'


def blocks_html(blocks: list[bs.Block], annotated: bool, lead: bool = True) -> str:
    """Paragraphs and scene breaks; when annotated, each block's notes follow it."""
    out = []
    fresh = True
    for b in blocks:
        if b.kind == "break":
            out.append('<p class="break" role="separator">* * *</p>')
            fresh = True
        else:
            markup = md(b.text)
            if lead:
                markup, lead = lead_in(markup), False
            out.append(
                f'<p class="first">{markup}</p>' if fresh else f"<p>{markup}</p>"
            )
            fresh = False
        if annotated and b.notes:
            out.append(notes_html(b.notes))
            fresh = True
    return "\n".join(out)


def notes_html(notes: list[bs.Note]) -> str:
    """Translator's notes in the flow of the text, after the paragraph they discuss.

    A plain div rather than an epub:type footnote, which some reading systems hide.
    """
    if not notes:
        return ""
    items = []
    for n in notes:
        fields = [("Original", n.original), ("Question", n.question)]
        fields += [("Translation", n.translation), *n.extra]
        items.append(
            f'<p class="note-head">Translator’s note \u00b7 p.\u00a0{n.page}</p>'
            + "".join(
                f"<p><i>{label}:</i> {md(text)}</p>" for label, text in fields if text
            )
        )
    return (
        '<div class="notes" role="note" aria-label="Translator\'s notes">'
        + "".join(items)
        + "</div>"
    )


def page(title: str, body: str) -> str:
    return (
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">'
        f"<head><title>{title}</title></head><body>{body}</body></html>"
    )


def xhtml(
    book: epub.EpubBook,
    css: epub.EpubItem,
    file_name: str,
    title: str,
    body: str,
    *,
    linear: bool = True,
) -> epub.EpubHtml:
    item = epub.EpubHtml(title=title, file_name=file_name, lang="en")
    item.content = page(title, body)
    item.add_item(css)
    item.is_linear = linear
    book.add_item(item)
    return item


def generate_epub(output_path: Path, include_uncertainties: bool = False) -> None:
    version = bs.book_version()
    date = bs.build_date()
    annotated = include_uncertainties
    print(f"Generating EPUB: {output_path} (version {version}, notes: {annotated})")
    model = bs.load_book()
    print("   " + bs.describe(model).replace("\n", "\n   "))

    book = epub.EpubBook()
    title = bs.TITLE + (" (with translator’s notes)" if annotated else "")

    # --- Package metadata ----------------------------------------------------------
    book.set_identifier(bs.edition_identifier(version, annotated))
    book.set_title(title)
    book.set_language("en")
    book.add_metadata("DC", "creator", bs.AUTHOR, {"id": "creator"})
    book.add_metadata(
        None,
        "meta",
        "aut",
        {"refines": "#creator", "property": "role", "scheme": "marc:relators"},
    )
    book.add_metadata(
        None, "meta", bs.AUTHOR_FILE_AS, {"refines": "#creator", "property": "file-as"}
    )
    book.add_metadata(
        None,
        "meta",
        bs.AUTHOR_UK,
        {
            "refines": "#creator",
            "property": "alternate-script",
            "{http://www.w3.org/XML/1998/namespace}lang": "uk",
        },
    )
    blurb = " ".join(bs.plain_text(b.text) for b in model.annotation)
    book.add_metadata(
        "DC",
        "description",
        blurb or f"An unofficial English translation of {bs.TITLE_UK}.",
    )
    for subject in bs.SUBJECTS:
        book.add_metadata("DC", "subject", subject)
    book.add_metadata("DC", "date", date.isoformat())
    book.add_metadata("DC", "source", "urn:isbn:" + bs.ORIGINAL_ISBN.replace("-", ""))
    book.add_metadata(
        "DC",
        "rights",
        f"Unofficial, non-commercial fan translation. The original novel is © {bs.AUTHOR} "
        f"and {bs.PUBLISHER}; not authorized or endorsed by them.",
    )
    book.add_metadata(None, "meta", version, {"property": "schema:version"})
    for prop, value in [
        ("schema:accessMode", "textual"),
        ("schema:accessModeSufficient", "textual"),
        ("schema:accessibilityFeature", "structuralNavigation"),
        ("schema:accessibilityFeature", "tableOfContents"),
        ("schema:accessibilityFeature", "readingOrder"),
        ("schema:accessibilityHazard", "none"),
        (
            "schema:accessibilitySummary",
            "Text-only novel with navigation by part and chapter; the reading order follows the printed book.",
        ),
    ]:
        book.add_metadata(None, "meta", value, {"property": prop})

    css = epub.EpubItem(
        uid="style", file_name="style/book.css", media_type="text/css", content=CSS
    )
    book.add_item(css)

    spine: list = []
    guide: list[dict] = []

    cover = bs.compressed_cover()
    if cover:
        book.set_cover("images/cover.jpg", cover[0], create_page=True)
        cover_page = book.get_item_with_id("cover")
        cover_page.add_item(css)
        spine.append(cover_page)
        guide.append({"type": "cover", "href": "cover.xhtml", "title": "Cover"})

    # --- Front matter --------------------------------------------------------------
    if model.annotation:
        body = (
            f'<section class="blurb" aria-label="About the book"><h1 class="kicker">{bs.TITLE}</h1>'
            + "".join(
                f"<p>{md(b.text)}</p>" + (notes_html(b.notes) if annotated else "")
                for b in model.annotation
            )
            + "</section>"
        )
        spine.append(xhtml(book, css, "blurb.xhtml", "About the book", body))

    title_body = (
        '<section class="titlepage" epub:type="titlepage">'
        f"<h1>{bs.TITLE}</h1>"
        f'<p class="title-uk" lang="uk">{bs.TITLE_UK}</p>'
        '<hr class="rule"/>'
        f'<p class="author">{bs.AUTHOR}</p>'
        f'<p class="author-uk" lang="uk">{bs.AUTHOR_UK}</p>'
        '<p class="translation">An unofficial English translation'
        + ("<br/>with translator’s notes" if annotated else "")
        + "</p></section>"
    )
    spine.append(xhtml(book, css, "title.xhtml", "Title page", title_body))

    paras = bs.colophon(version, date, annotated)
    colophon = xhtml(
        book,
        css,
        "colophon.xhtml",
        "About this edition",
        '<section class="colophon" epub:type="colophon" aria-label="About this edition">'
        '<h1 class="kicker">About this edition</h1>'
        + "".join(f"<p>{md(p)}</p>" for p in paras)
        + "</section>",
    )
    spine.append(colophon)

    if model.dedication:
        spine.append(
            xhtml(
                book,
                css,
                "dedication.xhtml",
                "Dedication",
                '<section class="dedication" epub:type="dedication" aria-label="Dedication"><p>'
                + "<br/>".join(md(d) for d in model.dedication)
                + "</p></section>",
            )
        )

    def part_file(p: bs.Part) -> str:
        return f"part-{p.number}.xhtml"

    def chapter_file(c: bs.Chapter) -> str:
        return f"part-{c.part}-chapter-{c.number or 0:02d}.xhtml"

    contents = [
        '<section class="contents" aria-label="Contents"><h1 class="kicker">Contents</h1>'
    ]
    for p in model.parts:
        links = "".join(
            f'<a href="{chapter_file(c)}">{c.number}</a> '
            for c in p.chapters
            if c.number
        )
        contents.append(
            f'<p class="toc-kicker">{p.label}</p>'
            f'<p class="toc-part"><a href="{part_file(p)}">{md(p.title)}</a></p>'
            f'<p class="toc-chapters">{links.strip()}</p>'
        )
    if model.afterword:
        contents.append(
            '<p class="toc-kicker">From the author</p>'
            f'<p class="toc-part"><a href="afterword.xhtml">{md(model.afterword_title)}</a></p>'
        )
    contents.append("</section>")
    spine.append(xhtml(book, css, "contents.xhtml", "Contents", "".join(contents)))

    # --- Parts and chapters -----------------------------------------------------------
    toc: list = [epub.Link("colophon.xhtml", "About this edition", "toc-colophon")]
    last_chapter = model.chapters[-1] if model.chapters else None
    for p in model.parts:
        opener = xhtml(
            book,
            css,
            part_file(p),
            f"{p.label}: {bs.plain_text(p.title)}",
            f'<section class="part" epub:type="part" role="doc-part" aria-labelledby="{p.key}">'
            f'<p class="kicker">{p.label}</p>'
            f'<h1 class="part-title" id="{p.key}">{bs.keep_last_words(md(p.title))}</h1>'
            '<hr class="rule"/>'
            + (notes_html(p.notes) if annotated else "")
            + "</section>",
        )
        spine.append(opener)
        if p.number == 1:
            guide.append(
                {"type": "text", "href": part_file(p), "title": "Start of the book"}
            )
        children = []
        for c in p.chapters:
            body = [
                f'<section class="chapter" epub:type="chapter" role="doc-chapter" aria-label="{c.label}">',
                f'<header class="opener"><h2 class="chapter-num">{c.number or ""}</h2></header>',
                blocks_html(c.blocks, annotated),
            ]
            if c is last_chapter and model.ending:
                body.append('<p class="end">THE END</p>')
                for b in model.ending:
                    body.append(f'<p class="end-place">{md(b.text)}</p>')
                    if annotated:
                        body.append(notes_html(b.notes))
            body.append("</section>")
            item = xhtml(
                book, css, chapter_file(c), f"{p.label}, {c.label}", "".join(body)
            )
            spine.append(item)
            children.append(epub.Link(chapter_file(c), c.label, f"toc-{c.key}"))
        toc.append(
            (
                epub.Section(f"{p.label}: {bs.plain_text(p.title)}", href=part_file(p)),
                children,
            )
        )

    if model.afterword:
        body = (
            '<section class="afterword" epub:type="afterword" role="doc-afterword" aria-labelledby="afterword">'
            '<header class="opener"><p class="kicker">From the author</p>'
            f'<h2 class="section-title" id="afterword">{md(model.afterword_title)}</h2></header>'
            + blocks_html(model.afterword, annotated)
            + "</section>"
        )
        spine.append(xhtml(book, css, "afterword.xhtml", model.afterword_title, body))
        toc.append(
            epub.Link(
                "afterword.xhtml",
                f"{model.afterword_title} (from the author)",
                "toc-afterword",
            )
        )

    book.toc = toc
    nav = epub.EpubNav(title="Contents")
    nav.add_item(css)
    book.add_item(nav)
    book.add_item(epub.EpubNcx())
    guide.append({"type": "toc", "href": "nav.xhtml", "title": "Contents"})
    book.guide = guide
    book.spine = spine + [(nav, "no")]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    epub.write_epub(
        str(output_path), book, {"epub3_pages": False, "landmark_title": "Landmarks"}
    )
    print(
        f"   {len(spine)} files in reading order, {output_path.stat().st_size / 1024:.0f} KB"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate an EPUB of the English translation"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=bs.REPO_ROOT / "dist" / "dance-of-the-fool.epub",
        help="Output EPUB path",
    )
    parser.add_argument(
        "--include-uncertainties",
        action="store_true",
        help="Add each translator's note after the paragraph it refers to",
    )
    args = parser.parse_args()
    generate_epub(args.output, args.include_uncertainties)


if __name__ == "__main__":
    main()
