#!/usr/bin/env python3
"""
Render the English translation as a book-sized PDF.

A5 pages, Literata body text, part and chapter openers, a clickable contents page,
PDF bookmarks by part and chapter, document metadata, a title page and an edition
notice. With --include-uncertainties each translator's note follows the paragraph it
refers to (placed by book_text.py).

Usage:
    python3 tools/generate-pdf.py --output dist/dance-of-the-fool.pdf
    python3 tools/generate-pdf.py --output dist/dance-of-the-fool-annotated.pdf --include-uncertainties
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import book_structure as bs

try:
    from reportlab import rl_config
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.fonts import addMapping
    from reportlab.lib.pagesizes import A5
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont
    from reportlab.platypus import (
        BaseDocTemplate,
        Flowable,
        Frame,
        KeepTogether,
        NextPageTemplate,
        PageBreak,
        PageTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.platypus.flowables import HRFlowable
except ImportError:  # pragma: no cover
    sys.exit("reportlab is required: pip install reportlab pyphen pillow")

rl_config.useA85 = 0  # binary streams: ASCII85 would add a quarter to the file size

PAGE_W, PAGE_H = A5
MARGIN_X = 17 * mm
MARGIN_TOP = 19 * mm
MARGIN_BOTTOM = 21 * mm

INK = colors.HexColor("#1c1a18")
MUTED = colors.HexColor("#6f6862")
MUTED_HEX = "#6f6862"
ACCENT = colors.HexColor("#a33f1c")  # ember, from the cover
SCENE_BREAK = "*\u2009\u2009\u2009\u2009*\u2009\u2009\u2009\u2009*"  # a dinkus

BODY_FONT = "Literata"
TYPEFACE_NAME = "Literata"
FALLBACK_FONT = (
    None  # set when DejaVu Serif is available, for the odd glyph Literata lacks
)


# --- Fonts ---------------------------------------------------------------------------


def register_fonts() -> None:
    global TYPEFACE_NAME, FALLBACK_FONT
    faces = {
        "Literata": "Literata-Regular.ttf",
        "Literata-Italic": "Literata-Italic.ttf",
        "Literata-Bold": "Literata-Bold.ttf",
        "Literata-BoldItalic": "Literata-BoldItalic.ttf",
        "Literata-SemiBold": "Literata-SemiBold.ttf",
    }
    try:
        for name, file in faces.items():
            pdfmetrics.registerFont(TTFont(name, str(bs.FONT_DIR / file)))
        addMapping("Literata", 0, 0, "Literata")
        addMapping("Literata", 0, 1, "Literata-Italic")
        addMapping("Literata", 1, 0, "Literata-Bold")
        addMapping("Literata", 1, 1, "Literata-BoldItalic")
    except (
        OSError,
        TTFError,
    ) as exc:  # fall back to DejaVu so a build never fails on fonts
        print(
            f"   warning: Literata not available ({exc}); falling back to DejaVu Serif"
        )
        _register_dejavu("Literata")
        TYPEFACE_NAME = "DejaVu Serif"
        return
    try:
        pdfmetrics.registerFont(
            TTFont("Fallback", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")
        )
        FALLBACK_FONT = "Fallback"
    except (OSError, TTFError):
        FALLBACK_FONT = None


def _register_dejavu(alias: str) -> None:
    base = "/usr/share/fonts/truetype/dejavu/"
    files = {
        alias: "DejaVuSerif.ttf",
        f"{alias}-Italic": "DejaVuSerif-Italic.ttf",
        f"{alias}-Bold": "DejaVuSerif-Bold.ttf",
        f"{alias}-BoldItalic": "DejaVuSerif-BoldItalic.ttf",
        f"{alias}-SemiBold": "DejaVuSerif-Bold.ttf",
    }
    for name, file in files.items():
        pdfmetrics.registerFont(TTFont(name, base + file))
    addMapping(alias, 0, 0, alias)
    addMapping(alias, 0, 1, f"{alias}-Italic")
    addMapping(alias, 1, 0, f"{alias}-Bold")
    addMapping(alias, 1, 1, f"{alias}-BoldItalic")


def cover_glyphs(markup: str) -> str:
    """Route characters the body font lacks (an arrow, a macron) to the fallback font."""
    face = pdfmetrics.getFont(BODY_FONT).face
    cmap = getattr(face, "charToGlyph", None)
    if not cmap:
        return markup
    out, in_tag = [], False
    for ch in markup:
        if ch == "<":
            in_tag = True
        if in_tag or ch in "\n" or ord(ch) in cmap or ch == " ":
            out.append(ch)
        elif FALLBACK_FONT:
            out.append(f'<font name="{FALLBACK_FONT}">{ch}</font>')
        else:
            out.append({"→": "->"}.get(ch, ch))
        if ch == ">":
            in_tag = False
    return "".join(out)


# --- Styles --------------------------------------------------------------------------


def tracked(text: str) -> str:
    """Letter-spaced capitals (ReportLab has no tracking, so use thin spaces)."""
    words = ["\u2009".join(w) for w in text.upper().split()]
    return "\u00a0\u2009\u00a0".join(words)


def make_styles() -> dict[str, ParagraphStyle]:
    f = BODY_FONT
    hy = {
        "hyphenationLang": "en_US",
        "embeddedHyphenation": 1,
        "uriWasteReduce": 0.3,
        "hyphenationMinWordLength": 7,
    }
    body = ParagraphStyle(
        "Body",
        fontName=f,
        fontSize=10,
        leading=14.6,
        alignment=TA_JUSTIFY,
        firstLineIndent=12,
        textColor=INK,
        allowWidows=0,
        allowOrphans=0,
        **hy,
    )
    s = {
        "body": body,
        "first": ParagraphStyle("First", parent=body, firstLineIndent=0),
        "break": ParagraphStyle(
            "Break",
            fontName=f,
            fontSize=10,
            leading=12,
            alignment=TA_CENTER,
            textColor=ACCENT,
            spaceBefore=7,
            spaceAfter=3,
        ),
        "kicker": ParagraphStyle(
            "Kicker",
            fontName=f,
            fontSize=8,
            leading=11,
            alignment=TA_CENTER,
            textColor=ACCENT,
        ),
        "part_title": ParagraphStyle(
            "PartTitle",
            fontName=f + "-Italic",
            fontSize=21,
            leading=27,
            alignment=TA_CENTER,
            textColor=INK,
        ),
        "chapter_num": ParagraphStyle(
            "ChapterNum",
            fontName=f + "-SemiBold",
            fontSize=26,
            leading=30,
            alignment=TA_CENTER,
            textColor=ACCENT,
        ),
        "heading": ParagraphStyle(
            "Heading",
            fontName=f + "-Italic",
            fontSize=17,
            leading=22,
            alignment=TA_CENTER,
            textColor=INK,
        ),
        "title": ParagraphStyle(
            "Title",
            fontName=f + "-SemiBold",
            fontSize=25,
            leading=30,
            alignment=TA_CENTER,
            textColor=INK,
        ),
        "title_uk": ParagraphStyle(
            "TitleUk",
            fontName=f + "-Italic",
            fontSize=13,
            leading=18,
            alignment=TA_CENTER,
            textColor=MUTED,
        ),
        "author": ParagraphStyle(
            "Author",
            fontName=f,
            fontSize=10,
            leading=14,
            alignment=TA_CENTER,
            textColor=INK,
        ),
        "small_center": ParagraphStyle(
            "SmallCenter",
            fontName=f + "-Italic",
            fontSize=9,
            leading=13,
            alignment=TA_CENTER,
            textColor=MUTED,
        ),
        "blurb": ParagraphStyle(
            "Blurb",
            parent=body,
            fontSize=10,
            leading=15,
            firstLineIndent=0,
            spaceAfter=7,
            alignment=TA_LEFT,
            hyphenationLang="",
        ),
        "dedication": ParagraphStyle(
            "Dedication",
            fontName=f + "-Italic",
            fontSize=10.5,
            leading=16,
            alignment=TA_CENTER,
            textColor=INK,
        ),
        "colophon": ParagraphStyle(
            "Colophon",
            fontName=f,
            fontSize=7.6,
            leading=10.6,
            alignment=TA_LEFT,
            textColor=MUTED,
            spaceAfter=5,
        ),
        "toc_part": ParagraphStyle(
            "TocPart", fontName=f + "-Italic", fontSize=10.5, leading=14, textColor=INK
        ),
        "toc_page": ParagraphStyle(
            "TocPage",
            fontName=f,
            fontSize=9.5,
            leading=14,
            alignment=TA_RIGHT,
            textColor=MUTED,
        ),
        "toc_chapters": ParagraphStyle(
            "TocChapters",
            fontName=f,
            fontSize=8,
            leading=12.5,
            textColor=MUTED,
            spaceAfter=9,
        ),
        "toc_kicker": ParagraphStyle(
            "TocKicker",
            fontName=f,
            fontSize=7,
            leading=10,
            textColor=ACCENT,
            spaceBefore=3,
        ),
        "end": ParagraphStyle(
            "End",
            fontName=f,
            fontSize=9,
            leading=13,
            alignment=TA_CENTER,
            textColor=INK,
            spaceBefore=22,
        ),
        "end_place": ParagraphStyle(
            "EndPlace",
            fontName=f + "-Italic",
            fontSize=9,
            leading=13,
            alignment=TA_CENTER,
            textColor=MUTED,
            spaceBefore=6,
        ),
        "note_head": ParagraphStyle(
            "NoteHead",
            fontName=f,
            fontSize=6.6,
            leading=9,
            textColor=ACCENT,
            spaceAfter=1.5,
        ),
        "note": ParagraphStyle(
            "Note",
            fontName=f,
            fontSize=8,
            leading=10.8,
            alignment=TA_LEFT,
            textColor=INK,
        ),
    }
    return s


def md(text: str) -> str:
    return cover_glyphs(
        bs.inline_markup(
            text,
            ("<b>", "</b>"),
            ("<i>", "</i>"),
            link=lambda url, label: f'<a href="{url}" color="#a33f1c">{label}</a>',
        )
    )


# --- Document ------------------------------------------------------------------------


class Anchor(Flowable):
    """Zero-size marker: a bookmark, an outline entry and the page's furniture."""

    def __init__(
        self,
        key: str,
        title: str | None = None,
        level: int = 0,
        *,
        head: bool = True,
        folio: bool = True,
        running: str | None = None,
        closed: bool = False,
    ):
        super().__init__()
        self.key, self.title, self.level = key, title, level
        self.head, self.folio, self.running, self.closed = head, folio, running, closed
        self.width = self.height = 0

    def wrap(self, aw, ah):
        return 0, 0

    def draw(self):
        pass


class BookDoc(BaseDocTemplate):
    def __init__(self, filename, cover, **kw):
        super().__init__(
            filename,
            pagesize=A5,
            leftMargin=MARGIN_X,
            rightMargin=MARGIN_X,
            topMargin=MARGIN_TOP,
            bottomMargin=MARGIN_BOTTOM,
            **kw,
        )
        self.cover = cover
        self.page_map: dict[str, int] = {}
        self.page_flags: dict[int, set[str]] = {}
        self.running = bs.TITLE
        frame = Frame(
            MARGIN_X,
            MARGIN_BOTTOM,
            PAGE_W - 2 * MARGIN_X,
            PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="text",
        )
        self.addPageTemplates(
            [
                PageTemplate(id="cover", frames=[frame], onPage=self._draw_cover),
                PageTemplate(id="front", frames=[frame]),
                PageTemplate(id="body", frames=[frame], onPageEnd=self._draw_furniture),
            ]
        )

    def afterFlowable(self, flowable):
        if not isinstance(flowable, Anchor):
            return
        c = self.canv
        page = c.getPageNumber()
        c.bookmarkPage(flowable.key)
        self.page_map[flowable.key] = page
        if flowable.title:
            c.addOutlineEntry(
                flowable.title,
                flowable.key,
                level=flowable.level,
                closed=flowable.closed,
            )
        flags = self.page_flags.setdefault(page, set())
        if not flowable.head:
            flags.add("nohead")
        if not flowable.folio:
            flags.add("nofolio")
        if flowable.running is not None:
            self.running = flowable.running

    def _draw_cover(self, canvas, doc):
        canvas.showOutline()
        if not self.cover:
            return
        data, (w, h), edge = self.cover
        canvas.saveState()
        canvas.setFillColorRGB(*(v / 255 for v in edge))
        canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        scale = min(PAGE_W / w, PAGE_H / h)
        dw, dh = w * scale, h * scale
        canvas.drawImage(
            ImageReader(io.BytesIO(data)), (PAGE_W - dw) / 2, (PAGE_H - dh) / 2, dw, dh
        )
        canvas.restoreState()

    def _draw_furniture(self, canvas, doc):
        page = canvas.getPageNumber()
        flags = self.page_flags.get(page, set())
        canvas.saveState()
        if "nohead" not in flags:
            text = bs.TITLE if page % 2 == 0 else self.running
            canvas.setFont(BODY_FONT + "-Italic", 7.8)
            canvas.setFillColor(MUTED)
            canvas.drawCentredString(PAGE_W / 2, PAGE_H - MARGIN_TOP + 7 * mm, text)
        if "nofolio" not in flags:
            canvas.setFont(BODY_FONT, 8.5)
            canvas.setFillColor(MUTED)
            canvas.drawCentredString(PAGE_W / 2, MARGIN_BOTTOM - 10 * mm, str(page))
        canvas.restoreState()


# --- Story ---------------------------------------------------------------------------


def lead_in(markup: str) -> str:
    """Set the first words of a chapter in (simulated) small capitals."""
    m = re.match(r"^(\S+(?:\s+\S+){0,2})(\s.*)?$", markup, re.DOTALL)
    if not m or any(ch in m.group(1) for ch in "<>&"):
        return markup
    return f'<font size="8.6">{m.group(1).upper()}</font>{m.group(2) or ""}'


def block_flowables(
    blocks: list[bs.Block], st, annotated: bool, first_after_opener: bool = True
) -> list:
    """Paragraphs and scene breaks; when annotated, each block's notes follow it."""
    out: list = []
    fresh = first_after_opener
    lead = first_after_opener
    for b in blocks:
        if b.kind == "break":
            out.append(Paragraph(SCENE_BREAK, st["break"]))
            fresh = True
        else:
            markup = md(b.text)
            if lead:
                markup = lead_in(markup)
                lead = False
            out.append(Paragraph(markup, st["first" if fresh else "body"]))
            fresh = False
        if annotated and b.notes:
            out.append(notes_flowable(b.notes, st))
            fresh = True
    return out


def notes_flowable(notes: list[bs.Note], st) -> Table:
    """Translator's notes set off by a thin rule, one table row per note.

    Rows can fall on different pages, so a paragraph with many notes still fits.
    """
    rows = []
    for n in notes:
        fields = [("Original", n.original), ("Question", n.question)]
        fields += [("Translation", n.translation), *n.extra]
        body = "<br/>".join(
            f'<font color="{MUTED_HEX}">{label}:</font> {md(text)}'
            for label, text in fields
            if text
        )
        rows.append(
            [
                [
                    Paragraph(
                        tracked("Translator's note") + f"\u00a0\u00a0\u00a0p.\u00a0{n.page}",
                        st["note_head"],
                    ),
                    Paragraph(body, st["note"]),
                ]
            ]
        )
    return Table(
        rows,
        colWidths=[PAGE_W - 2 * MARGIN_X - 10],
        hAlign="RIGHT",
        style=TableStyle(
            [
                ("LINEBEFORE", (0, 0), (0, -1), 0.6, ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        ),
        spaceBefore=4,
        spaceAfter=8,
    )


def contents_flowables(
    book: bs.Book, st, page_map: dict[str, int], annotated: bool
) -> list:
    out: list = [
        Anchor("contents", "Contents", head=False, folio=False),
        Spacer(1, 14 * mm),
        Paragraph(tracked("Contents"), st["kicker"]),
        Spacer(1, 9 * mm),
    ]
    col = [PAGE_W - 2 * MARGIN_X - 14 * mm, 14 * mm]
    tstyle = TableStyle(
        [
            ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]
    )

    def row(label_markup: str, key: str):
        page = page_map.get(key, "")
        return Table(
            [
                [
                    Paragraph(f'<a href="#{key}">{label_markup}</a>', st["toc_part"]),
                    Paragraph(f'<a href="#{key}">{page}</a>', st["toc_page"]),
                ]
            ],
            colWidths=col,
            style=tstyle,
        )

    for part in book.parts:
        links = "\u00a0\u00a0 ".join(
            f'<a href="#{c.key}">{c.number}</a>'
            for c in part.chapters
            if c.number is not None
        )
        out.append(
            KeepTogether(
                [
                    Paragraph(tracked(part.label), st["toc_kicker"]),
                    row(md(part.title), part.key),
                    Paragraph(links, st["toc_chapters"]),
                ]
            )
        )
    out.append(Paragraph(tracked("From the author"), st["toc_kicker"]))
    out.append(row(md(book.afterword_title), "afterword"))
    if annotated:
        out.append(Spacer(1, 8 * mm))
        out.append(
            Paragraph(
                f"Translator's notes ({len(book.notes)}) follow the paragraph they refer to.",
                st["small_center"],
            )
        )
    return out


def build_story(
    book: bs.Book, st, page_map: dict[str, int], annotated: bool, version: str
) -> list:
    story: list = [
        NextPageTemplate("front"),
        Anchor("cover", "Cover", head=False, folio=False),
        PageBreak(),
    ]

    # Blurb
    if book.annotation:
        story += [
            Anchor("blurb", head=False, folio=False),
            Spacer(1, 30 * mm),
            Paragraph(tracked(bs.TITLE), st["kicker"]),
            Spacer(1, 8 * mm),
        ]
        for b in book.annotation:
            story.append(Paragraph(md(b.text), st["blurb"]))
            if annotated and b.notes:
                story.append(notes_flowable(b.notes, st))
        story.append(PageBreak())

    # Title page
    story += [
        Anchor("title", "Title page", head=False, folio=False),
        Spacer(1, 44 * mm),
        Paragraph(bs.TITLE, st["title"]),
        Spacer(1, 3 * mm),
        Paragraph(bs.TITLE_UK, st["title_uk"]),
        Spacer(1, 10 * mm),
        HRFlowable(
            width=16 * mm,
            thickness=0.7,
            color=ACCENT,
            hAlign="CENTER",
            spaceAfter=10 * mm,
        ),
        Paragraph(tracked(bs.AUTHOR), st["author"]),
        Spacer(1, 1.5 * mm),
        Paragraph(bs.AUTHOR_UK, st["small_center"]),
        Spacer(1, 34 * mm),
        Paragraph("An unofficial English translation", st["small_center"]),
    ]
    if annotated:
        story.append(Paragraph("with translator's notes", st["small_center"]))
    story.append(PageBreak())

    # Edition notice, set low on the page like a copyright page
    paras = bs.colophon(version, bs.build_date(), annotated, typeface=TYPEFACE_NAME)
    story += [
        Anchor("colophon", "About this edition", head=False, folio=False),
        Spacer(1, 62 * mm),
        Paragraph(
            tracked("About this edition"),
            ParagraphStyle("k", parent=st["kicker"], alignment=TA_LEFT),
        ),
        Spacer(1, 3 * mm),
    ]
    story += [Paragraph(md(p), st["colophon"]) for p in paras]
    story.append(PageBreak())

    # Dedication
    if book.dedication:
        story += [
            Anchor("dedication", head=False, folio=False),
            Spacer(1, 60 * mm),
            Paragraph("<br/>".join(md(d) for d in book.dedication), st["dedication"]),
            PageBreak(),
        ]

    story += contents_flowables(book, st, page_map, annotated)
    story += [NextPageTemplate("body"), PageBreak()]

    # Parts and chapters
    last_chapter = book.chapters[-1] if book.chapters else None
    for part in book.parts:
        story += [
            Anchor(
                part.key,
                f"{part.label}: {part.title}",
                0,
                head=False,
                folio=False,
                running=part.title,
                closed=True,
            ),
            Spacer(1, 52 * mm),
            Paragraph(tracked(part.label), st["kicker"]),
            Spacer(1, 6 * mm),
            Paragraph(bs.keep_last_words(md(part.title)), st["part_title"]),
            Spacer(1, 8 * mm),
            HRFlowable(width=16 * mm, thickness=0.7, color=ACCENT, hAlign="CENTER"),
        ]
        if annotated and part.notes:
            story += [Spacer(1, 14 * mm), notes_flowable(part.notes, st)]
        story.append(PageBreak())
        for chapter in part.chapters:
            story += [
                Anchor(chapter.key, chapter.label, 1, head=False),
                Spacer(1, 20 * mm),
                Paragraph(str(chapter.number or ""), st["chapter_num"]),
                Spacer(1, 2 * mm),
                HRFlowable(width=8 * mm, thickness=0.6, color=ACCENT, hAlign="CENTER"),
                Spacer(1, 11 * mm),
            ]
            text = block_flowables(chapter.blocks, st, annotated)
            if chapter is last_chapter and book.ending:
                # Keep "The End" with the closing paragraph rather than alone on a page.
                closing = [text.pop()] if text else []
                closing.append(Paragraph(tracked("The End"), st["end"]))
                for b in book.ending:
                    closing.append(Paragraph(md(b.text), st["end_place"]))
                    if annotated and b.notes:
                        closing.append(notes_flowable(b.notes, st))
                text.append(KeepTogether(closing))
            story += text
            story.append(PageBreak())

    # The author's afterword
    if book.afterword:
        story += [
            Anchor(
                "afterword",
                book.afterword_title,
                0,
                head=False,
                running=book.afterword_title,
            ),
            Spacer(1, 20 * mm),
            Paragraph(tracked("From the author"), st["kicker"]),
            Spacer(1, 4 * mm),
            Paragraph(md(book.afterword_title), st["heading"]),
            Spacer(1, 11 * mm),
        ]
        story += block_flowables(book.afterword, st, annotated)
    return story


def generate_pdf(output_path: Path, include_uncertainties: bool = False) -> None:
    started = time.time()
    version = bs.book_version()
    print(
        f"Generating PDF: {output_path} (version {version}, notes: {include_uncertainties})"
    )
    register_fonts()
    book = bs.load_book()
    print("   " + bs.describe(book).replace("\n", "\n   "))
    st = make_styles()
    cover = bs.compressed_cover()

    title = bs.TITLE + (" (with translator's notes)" if include_uncertainties else "")
    meta = {
        "title": title,
        "author": bs.AUTHOR,
        "subject": (
            f"Unofficial English translation of «{bs.TITLE_UK}» by {bs.AUTHOR_UK} "
            f"({bs.PUBLISHER}, {bs.ORIGINAL_YEAR}). Version {version}."
        ),
        "keywords": [
            "The Dance of the Fool",
            bs.TITLE_UK,
            bs.AUTHOR,
            "science fiction",
            "Ukrainian literature",
            "translation",
            f"version {version}",
        ],
        "creator": f"dance-of-the-fool {version} (tools/generate-pdf.py)",
        "lang": "en-US",
        "displayDocTitle": 1,
    }

    # Pass 1 finds the page of every part for the contents page; pass 2 writes the file.
    probe = BookDoc(io.BytesIO(), cover, **meta)
    probe.build(build_story(book, st, {}, include_uncertainties, version))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = BookDoc(str(output_path), cover, **meta)
    doc.build(build_story(book, st, probe.page_map, include_uncertainties, version))

    size = output_path.stat().st_size / 1024 / 1024
    print(f"   {doc.page} pages, {size:.2f} MB, {time.time() - started:.0f}s")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a book-sized PDF of the English translation"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=bs.REPO_ROOT / "dist" / "dance-of-the-fool.pdf",
        help="Output PDF path",
    )
    parser.add_argument(
        "--include-uncertainties",
        action="store_true",
        help="Add each translator's note after the paragraph it refers to",
    )
    args = parser.parse_args()
    generate_pdf(args.output, args.include_uncertainties)


if __name__ == "__main__":
    main()
