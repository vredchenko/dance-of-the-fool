"""
Read the English translation as a book: front matter, parts, chapters and back matter.

The PDF and EPUB generators both build from this model, so the PDF bookmarks and the
EPUB navigation always agree. It sits on top of the shared reading model in
`book_text.py`: that module reads the page-structured Markdown, joins paragraphs split
by a source-page seam and places each translator's note after the paragraph it refers
to. This module adds the shape of the book, following the markup convention in
`book_markup.py` (tools/README.md, "Markup convention"):

    # Annotation                  the blurb
    # The Dance of the Fool       the title page, then the dedication in italics
    # Part N: Title               a part
    ### N                         a chapter
    **T H E   E N D**             the end of the novel, then the place and years
    # DISCLAIMER                  the author's afterword

Nothing is written back to the Markdown.
"""

from __future__ import annotations

import datetime as _dt
import io
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import book_text
from book_markup import ANNOTATION, CHAPTER, DISCLAIMER, PART
from book_markup import TITLE as TITLE_HEADING
from book_text import Note

REPO_ROOT = Path(__file__).resolve().parent.parent
COVER_PATH = REPO_ROOT / "webui" / "public" / "book-cover.png"
VERSION_FILE = REPO_ROOT / "VERSION"
FONT_DIR = Path(__file__).resolve().parent / "fonts"

# --- Bibliographic facts -------------------------------------------------------------

TITLE = "The Dance of the Fool"
TITLE_UK = "Танець недоумка"
AUTHOR = "Illarion Pavliuk"
AUTHOR_UK = "Ілларіон Павлюк"
AUTHOR_FILE_AS = "Pavliuk, Illarion"
PUBLISHER = "The Old Lion Publishing House"
PUBLISHER_UK = "Видавництво Старого Лева"
ORIGINAL_PLACE = "Lviv"
ORIGINAL_YEAR = 2019
ORIGINAL_ISBN = "978-617-679-720-3"
SITE_URL = os.environ.get(
    "BOOK_SITE_URL", "https://vredchenko.github.io/dance-of-the-fool/"
)
REPO_URL = os.environ.get(
    "BOOK_REPO_URL", "https://github.com/vredchenko/dance-of-the-fool"
)
SUBJECTS = [
    "Science fiction",
    "Psychological fiction",
    "Ukrainian fiction -- Translations into English",
]

PART_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six"}


def book_version() -> str:
    """The release version, from the root VERSION file (the source of truth)."""
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def build_date() -> _dt.date:
    """Build date; honours SOURCE_DATE_EPOCH so rebuilds can be reproducible."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch and epoch.isdigit():
        return _dt.datetime.fromtimestamp(int(epoch), _dt.UTC).date()
    return _dt.datetime.now(_dt.UTC).date()


def edition_identifier(version: str, annotated: bool) -> str:
    """A stable identifier per version and variant (clean vs annotated)."""
    variant = "annotated" if annotated else "clean"
    return "urn:uuid:" + str(
        uuid.uuid5(uuid.NAMESPACE_URL, f"{REPO_URL}/releases/v{version}/{variant}")
    )


# --- Model ---------------------------------------------------------------------------


@dataclass
class Block:
    """A paragraph or scene break of the continuous text, in inline Markdown."""

    kind: str  # "para" | "break"
    text: str
    page: int  # source page the block starts on
    notes: list[Note] = field(default_factory=list)  # follow the block when annotated


def _notes_of(blocks: list[Block]) -> list[Note]:
    return [n for b in blocks for n in b.notes]


@dataclass
class Chapter:
    part: int
    number: int | None
    blocks: list[Block] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"p{self.part}c{self.number or 0:02d}"

    @property
    def label(self) -> str:
        return f"Chapter {self.number}" if self.number else "Opening"

    @property
    def notes(self) -> list[Note]:
        return _notes_of(self.blocks)


@dataclass
class Part:
    number: int
    title: str
    chapters: list[Chapter] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)  # notes on the part title itself

    @property
    def key(self) -> str:
        return f"part{self.number}"

    @property
    def label(self) -> str:
        return f"Part {PART_WORDS.get(self.number, self.number)}"


@dataclass
class Book:
    annotation: list[Block]
    dedication: list[str]
    parts: list[Part]
    ending: list[Block]  # the place and years of writing, after "The End"
    afterword_title: str
    afterword: list[Block]
    warnings: list[str]

    @property
    def chapters(self) -> list[Chapter]:
        return [c for p in self.parts for c in p.chapters]

    @property
    def notes(self) -> list[Note]:
        """Every translator's note, in reading order."""
        out = _notes_of(self.annotation)
        for p in self.parts:
            out += p.notes
            for c in p.chapters:
                out += c.notes
        return out + _notes_of(self.ending) + _notes_of(self.afterword)


# --- Reading the stream --------------------------------------------------------------

_END_RE = re.compile(r"^\*\*\s*T\s*H\s*E\s+E\s*N\s*D\s*\*\*$")
_ITALIC_LINE_RE = re.compile(r"\*([^*]+)\*")


def _is_dedication(text: str) -> bool:
    """A paragraph made only of italic lines, like the dedication."""
    return bool(text.strip()) and not _ITALIC_LINE_RE.sub("", text).strip()


def load_book(pages: list[book_text.Page] | None = None) -> Book:
    """The book in parts and chapters, from book_text's continuous reading stream."""
    stream = book_text.reading_stream(
        pages if pages is not None else book_text.load_pages()
    )
    warnings: list[str] = []
    annotation: list[Block] = []
    dedication: list[str] = []
    parts: list[Part] = []
    ending: list[Block] = []
    afterword: list[Block] = []
    afterword_title = "Disclaimer"
    carried: list[Note] = []  # notes on a heading go with the next paragraph
    stray: list[int] = []  # pages of paragraphs that belong nowhere
    expected = sum(len(b.notes) for b in stream)

    section = "front"  # front -> annotation | title -> body -> end -> afterword
    for sb in stream:
        heading = "#" * int(sb.kind[1]) + " " + sb.text if sb.kind[:1] == "h" else ""
        if heading:
            if m := PART.match(heading):
                parts.append(Part(int(m.group(1)), m.group(2).strip(), notes=sb.notes))
                section = "body"
                continue
            if section == "body" and (m := CHAPTER.match(heading)):
                part = parts[-1]
                part.chapters.append(Chapter(part.number, int(m.group(1))))
            elif heading == ANNOTATION and section == "front":
                section = "annotation"
            elif heading == TITLE_HEADING and section in ("front", "annotation"):
                section = "title"
            elif heading == DISCLAIMER and section in ("body", "end"):
                section = "afterword"
            else:
                warnings.append(
                    f"page {sb.page}: heading outside the convention: {heading[:60]!r}"
                )
            carried += sb.notes
            continue

        block = Block(
            "break" if sb.kind == "break" else "para",
            sb.text,
            sb.page,
            carried + list(sb.notes),
        )
        carried = []
        if section == "body" and _END_RE.match(sb.text.strip()):
            section = "end"
            carried = block.notes
        elif section == "annotation":
            annotation.append(block)
        elif section == "title" and _is_dedication(sb.text):
            dedication += [s.strip() for s in _ITALIC_LINE_RE.findall(sb.text)]
            carried = block.notes
        elif section == "body":
            part = parts[-1]
            if not part.chapters:
                part.chapters.append(Chapter(part.number, None))
            part.chapters[-1].blocks.append(block)
        elif section == "end":
            ending.append(block)
        elif section == "afterword":
            afterword.append(block)
        else:
            stray.append(sb.page)

    if stray:
        warnings.append(
            f"{len(stray)} paragraph(s) outside the annotation, dedication or any part "
            f"are left out (first on page {stray[0]})"
        )

    # Sanity checks: parts 1..n with titles, chapters 1..n without gaps, every note kept.
    numbers = [p.number for p in parts]
    if not parts:
        warnings.append("no part headings found")
    elif numbers != list(range(1, len(parts) + 1)):
        warnings.append(f"part numbers are {numbers}, expected 1..{len(parts)}")
    for p in parts:
        nums = [c.number for c in p.chapters if c.number is not None]
        missing = sorted(set(range(1, max(nums, default=0) + 1)) - set(nums))
        if missing:
            warnings.append(f"{p.label}: no marker for chapter(s) {_ranges(missing)}")
        dupes = sorted({n for n in nums if nums.count(n) > 1})
        if dupes:
            warnings.append(f"{p.label}: duplicate chapter marker(s) {dupes}")
        if not p.title:
            warnings.append(f"{p.label}: no title found")
    if not afterword:
        warnings.append("no afterword found after THE END")

    book = Book(
        annotation=annotation,
        dedication=dedication,
        parts=parts,
        ending=ending,
        afterword_title=afterword_title,
        afterword=afterword,
        warnings=warnings,
    )
    if carried:
        (afterword or ending or [Block("para", "", 0)])[-1].notes.extend(carried)
    kept = len(book.notes)
    if kept != expected:
        warnings.append(f"{expected - kept} translator's note(s) left out of the book")
    return book


def _ranges(nums: list[int]) -> str:
    """[11, 12, 13, 15] -> "11-13, 15"."""
    out: list[str] = []
    for n in nums:
        if out and n == int(out[-1].rsplit("-", 1)[-1]) + 1:
            out[-1] = f"{out[-1].split('-')[0]}-{n}"
        else:
            out.append(str(n))
    return ", ".join(out)


# --- Text helpers shared by the generators -------------------------------------------

_OPENERS = set(" \t\n([{—–-/“‘\"'")


def smarten(text: str) -> str:
    """Straight quotes to typographic ones, three dots to an ellipsis.

    Markdown emphasis markers are transparent to the quote logic.
    """
    text = text.replace("...", "\u2026")
    out = []
    n = len(text)
    for i, ch in enumerate(text):
        if ch not in "\"'":
            out.append(ch)
            continue
        j = i - 1
        while j >= 0 and text[j] in "*_":
            j -= 1
        prev = text[j] if j >= 0 else ""
        k = i + 1
        while k < n and text[k] in "*_":
            k += 1
        nxt = text[k] if k < n else ""
        opening = (prev == "" or prev in _OPENERS) and nxt != "" and not nxt.isspace()
        if ch == '"':
            out.append("“" if opening else "”")
        else:
            out.append("‘" if opening and nxt.isalpha() else "’")
    return "".join(out)


_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def inline_markup(
    text: str, bold: tuple[str, str], italic: tuple[str, str], link=None
) -> str:
    """Escape, smarten quotes and convert **bold**, *italic* and [label](url) to markup.

    `link(url, label)` returns the markup for a link; without it links become their label.
    """
    links: list[tuple[str, str]] = []

    def stash(m: re.Match) -> str:
        links.append((m.group(2), m.group(1)))
        return f"\x00{len(links) - 1}\x00"

    text = _LINK_RE.sub(stash, text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = smarten(text)
    text = re.sub(r"\*\*(.+?)\*\*", lambda m: bold[0] + m.group(1) + bold[1], text)
    text = re.sub(
        r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])",
        lambda m: italic[0] + m.group(1) + italic[1],
        text,
    )
    text = text.replace("*", "")  # stray markers from unbalanced emphasis

    def unstash(m: re.Match) -> str:
        url, label = links[int(m.group(1))]
        label = smarten(
            label.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        )
        return link(url.replace("&", "&amp;"), label) if link else label

    return re.sub(r"\x00(\d+)\x00", unstash, text)


def colophon(
    version: str, date: _dt.date, annotated: bool, typeface: str | None = None
) -> list[str]:
    """The edition notice shared by the PDF and the EPUB, as inline-Markdown paragraphs."""
    variant = " (with translator's notes)" if annotated else ""
    site = SITE_URL.rstrip("/")
    return [
        (
            f"*{TITLE}* is an unofficial English translation of *{TITLE_UK}* by {AUTHOR_UK} "
            f"({AUTHOR}), first published in Ukrainian by {PUBLISHER_UK} ({PUBLISHER}), "
            f"{ORIGINAL_PLACE}, {ORIGINAL_YEAR}. ISBN of the original edition: {ORIGINAL_ISBN}."
        ),
        (
            "This is a non-commercial fan translation, shared for readers who cannot read the novel "
            "in Ukrainian. It is not authorized by, affiliated with or endorsed by the author or the "
            "publisher. All rights in the original work belong to them; no rights in it are claimed "
            "or granted here."
        ),
        (
            "If you hold rights in the original and would like this translation changed or withdrawn, "
            "please get in touch through the project page; requests will be honored promptly. If you "
            "enjoy the story, please support the author by buying the original."
        ),
        f"Version {version}{variant}, built {date.day} {date:%B %Y}.",
        f"Read online, get the latest version and report mistakes: [{site.split('://', 1)[-1]}]({SITE_URL})",
        f"Source: [{REPO_URL.split('://', 1)[-1]}]({REPO_URL})",
        f"Cover art © {PUBLISHER}." + (f" Set in {typeface}." if typeface else ""),
    ]


def keep_last_words(text: str) -> str:
    """Join the last two words of a display line so it never ends on a single word."""
    head, sep, tail = text.rpartition(" ")
    return f"{head}\u00a0{tail}" if sep and " " in head else text


def plain_text(text: str) -> str:
    return smarten(re.sub(r"[*_]", "", text)).strip()


def compressed_cover(
    max_height: int = 1600, quality: int = 82
) -> tuple[bytes, tuple[int, int], tuple[int, int, int]] | None:
    """The cover as a JPEG, plus its size and the colour of its edges (for padding)."""
    if not COVER_PATH.exists():
        return None
    from PIL import Image

    with Image.open(COVER_PATH) as im:
        im = im.convert("RGB")
        if im.height > max_height:
            im = im.resize(
                (round(im.width * max_height / im.height), max_height), Image.LANCZOS
            )
        edge = im.crop((0, 0, im.width, 4)).resize((1, 1), Image.BOX).getpixel((0, 0))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality, optimize=True, progressive=False)
        return buf.getvalue(), im.size, edge  # type: ignore[return-value]


def describe(book: Book) -> str:
    chapters = book.chapters
    lines = [
        f"{len(book.parts)} parts, {len(chapters)} chapters, {len(book.notes)} notes"
    ]
    for p in book.parts:
        nums = [c.number for c in p.chapters if c.number]
        span = f"{nums[0]}-{nums[-1]}" if nums else "-"
        lines.append(f"  {p.label}: {p.title} ({len(p.chapters)} chapters, {span})")
    lines += [f"  warning: {w}" for w in book.warnings]
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Print how the translation reads as parts and chapters."
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit non-zero if the structure has warnings (missing or duplicate "
        "chapter markers, untitled parts, lost notes), so a release cannot ship a "
        "broken contents",
    )
    args = parser.parse_args()
    book = load_book()
    print(describe(book))
    if book.warnings:
        for w in book.warnings:
            print(f"::warning title=Book structure::{w}")
        if args.strict:
            sys.exit(f"{len(book.warnings)} structure warning(s); refusing to build")
