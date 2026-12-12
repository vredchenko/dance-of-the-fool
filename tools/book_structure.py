"""
Read the English translation as a book: front matter, parts, chapters, back matter
and translator's notes.

The PDF and EPUB generators both build from this model, so PDF bookmarks and EPUB
navigation always agree. The translation Markdown stays page-structured
(`## Page N` markers, one file per 12-page chunk); everything here is derived at
build time and nothing is written back.

Parts and chapters are recognised in every style the text uses, so the model does not
depend on one markup convention:

    Part:     **Part 1**  /  ## Part 2  /  # Part 4  /  Part 3: Title
              (the part title is the inline title or the next heading or bold line)
    Chapter:  #### 1  /  ### 1  /  **1**  /  ## Chapter 1  /  ## Page 371 (Section 1)

Production scaffolding (chunk headers, cover placeholders, the flattened contents list,
"End of Chunk" lines) is dropped, and paragraphs split by a source-page seam are joined.
"""

from __future__ import annotations

import datetime as _dt
import io
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TRANSLATION_DIR = REPO_ROOT / "book" / "translations" / "v1"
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
_WORD_NUMBERS = {w.lower(): n for n, w in PART_WORDS.items()}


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
    """One paragraph-level unit of text, in inline Markdown (**bold**, *italic*)."""

    kind: str  # "para" | "lines" (line-broken, e.g. a sign) | "break" (scene break)
    text: str
    page: int
    after_seam: bool = False  # first block after a source-page marker


@dataclass
class Note:
    page: int
    original: str
    question: str
    translation: str


@dataclass
class Chapter:
    part: int
    number: int | None
    blocks: list[Block] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"p{self.part}c{self.number or 0:02d}"

    @property
    def label(self) -> str:
        return f"Chapter {self.number}" if self.number else "Opening"

    @property
    def first_page(self) -> int:
        return self.blocks[0].page if self.blocks else 0

    @property
    def last_page(self) -> int:
        return self.blocks[-1].page if self.blocks else 0


@dataclass
class Part:
    number: int
    title: str
    chapters: list[Chapter] = field(default_factory=list)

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
    ending: list[Block]  # "The End" and the place and years of writing
    afterword_title: str
    afterword: list[Block]
    afterword_notes: list[Note]
    notes: list[Note]
    seams_joined: int
    warnings: list[str]

    @property
    def chapters(self) -> list[Chapter]:
        return [c for p in self.parts for c in p.chapters]


# --- Parsing -------------------------------------------------------------------------

_PAGE_RE = re.compile(r"^#{1,6}\s*Page\s+(\d+)\b(.*)$", re.IGNORECASE)
_SECTION_IN_PAGE_RE = re.compile(
    r"\(\s*(?:Section|Chapter)\s+(\d+)\s*\)", re.IGNORECASE
)
_CHUNK_HEADER_RE = re.compile(r"^#\s*Translation\b", re.IGNORECASE)
_SCAFFOLD_RE = re.compile(
    r"^\*?\s*(?:\(Cover page[^)]*\)|End of Chunk\b.*|\(?continued\)?)\s*\*?$",
    re.IGNORECASE,
)
_PART_RE = re.compile(
    r"^(?:#{1,6}\s*)?(?:\*\*)?\s*Part\s+(\d+|one|two|three|four|five|six)\b\s*(?:\*\*)?"
    r"\s*(?:[:.—–-]\s*(?P<title>.+?))?\s*(?:\*\*)?$",
    re.IGNORECASE,
)
_CHAPTER_RE = re.compile(
    r"^(?:#{1,6}\s*)?(?:\*\*)?\s*(?:Chapter\s+)?(\d{1,3})\s*(?:\*\*)?$", re.IGNORECASE
)
_BREAK_RE = re.compile(r"^(?:\*\s*\*\s*\*|-{3,}|_{3,}|⁂|•\s*•\s*•)$")
_END_RE = re.compile(
    r"^(?:#{1,6}\s*)?(?:\*\*)?\s*T\s*H\s*E\s+E\s*N\s*D\s*(?:\*\*)?$", re.IGNORECASE
)
_TITLE_LIKE_RE = re.compile(r"^(?:#{1,6}\s+(?P<h>.+)|\*\*(?P<b>[^*]+)\*\*)$")


def _strip_emphasis(text: str) -> str:
    return re.sub(r"^[#\s]*|[*_]", "", text).strip()


def _title_text(block_text: str) -> str | None:
    """The plain text of a single-line heading or bold-only block, else None."""
    if "\n" in block_text:
        return None
    m = _TITLE_LIKE_RE.match(block_text.strip())
    if not m:
        return None
    return _strip_emphasis(m.group("h") or m.group("b"))


def _raw_blocks() -> list[Block]:
    """Read every chunk in order and split it into blocks, tracking source pages."""
    blocks: list[Block] = []
    page = 0
    seam = False
    pending: list[str] = []
    pending_page = 0
    pending_seam = False

    def flush() -> None:
        nonlocal pending, pending_seam
        lines = [ln.rstrip() for ln in pending if ln.strip()]
        pending = []
        if not lines:
            return
        text = "\n".join(ln.strip() for ln in lines)
        kind = "lines" if len(lines) > 1 else "para"
        blocks.append(
            Block(kind=kind, text=text, page=pending_page, after_seam=pending_seam)
        )
        pending_seam = False

    files = sorted(TRANSLATION_DIR.glob("translation_chunk_[0-9][0-9].md"))
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if _CHUNK_HEADER_RE.match(stripped):
                flush()
                continue
            m = _PAGE_RE.match(stripped)
            if m:
                flush()
                page = int(m.group(1))
                seam = True
                section = _SECTION_IN_PAGE_RE.search(m.group(2))
                if section:
                    # Chapter number carried in the page heading: emit it as a marker.
                    blocks.append(
                        Block(kind="para", text=f"#### {section.group(1)}", page=page)
                    )
                    seam = False
                continue
            if _SCAFFOLD_RE.match(stripped):
                continue
            if not stripped:
                flush()
                continue
            if stripped.startswith("#"):
                # A Markdown heading is a block of its own, even without blank lines around it.
                flush()
                blocks.append(
                    Block(kind="para", text=stripped, page=page, after_seam=seam)
                )
                seam = False
                continue
            if not pending:
                pending_page = page
                pending_seam = seam
                seam = False
            pending.append(stripped)
        flush()
    return blocks


def _ends_open(text: str) -> bool:
    """True if a paragraph ends mid-sentence (so the next page continues it)."""
    tail = text.rstrip().rstrip("*_").rstrip()
    return bool(tail) and (tail[-1].isalnum() or tail[-1] in ",;(")


def _starts_lower(text: str) -> bool:
    head = text.lstrip().lstrip("*_\"'“‘(").lstrip()
    return bool(head) and head[0].islower()


def _join_seams(blocks: list[Block]) -> tuple[list[Block], int]:
    """Join paragraphs that a source-page seam cut in two."""
    out: list[Block] = []
    joined = 0
    for b in blocks:
        prev = out[-1] if out else None
        if (
            prev is not None
            and b.after_seam
            and prev.kind == "para"
            and b.kind == "para"
            and _classify(prev.text) == "text"
            and _classify(b.text) == "text"
            and _title_text(prev.text) is None
            and _title_text(b.text) is None
            and (_ends_open(prev.text) or _starts_lower(b.text))
        ):
            sep = (
                "" if prev.text.endswith("-") and not prev.text.endswith(" -") else " "
            )
            prev.text = prev.text.rstrip() + sep + b.text.lstrip()
            joined += 1
            continue
        out.append(b)
    return out, joined


def _classify(text: str) -> str:
    if "\n" in text:
        return "text"
    s = text.strip()
    if _BREAK_RE.match(s):
        return "break"
    if _END_RE.match(s):
        return "end"
    if _PART_RE.match(s):
        return "part"
    if _CHAPTER_RE.match(s):
        return "chapter"
    return "text"


def _part_number(token: str) -> int:
    return int(token) if token.isdigit() else _WORD_NUMBERS[token.lower()]


_NOTE_RE = re.compile(
    r"\*\*Original:\*\*\s*(?P<o>.+?)\s*\n\s*\*\*Question:\*\*\s*(?P<q>.+?)\s*\n\s*"
    r"\*\*Current translation:\*\*\s*(?P<t>.+?)\s*(?=\n\s*\n|\n\s*\*\*[^*\n]{1,40}:\*\*|\n#|\Z)",
    re.DOTALL,
)


def _unquote(s: str) -> str:
    s = s.strip()
    if (
        len(s) >= 2
        and s[0] in '"“'
        and s[-1] in '"”'
        and s.count('"') + s.count("“") + s.count("”") == 2
    ):
        return s[1:-1].strip()
    return s


def _parse_notes() -> list[Note]:
    """Every Original / Question / Current translation entry, with the page it sits under."""
    notes: list[Note] = []
    for path in sorted(
        TRANSLATION_DIR.glob("translation_chunk_[0-9][0-9]_uncertainty.md")
    ):
        sections = re.split(
            r"^#{1,6}\s*Page\s+(\d+)",
            path.read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
        for i in range(1, len(sections) - 1, 2):
            page = int(sections[i])
            for m in _NOTE_RE.finditer(sections[i + 1]):
                notes.append(
                    Note(page, _unquote(m["o"]), m["q"].strip(), _unquote(m["t"]))
                )
    return notes


def _normalise(s: str) -> str:
    s = re.sub(r"[*_\"“”‘’'«»]", "", s).lower()
    return re.sub(r"\s+", " ", s).strip()


def _assign_notes(book: Book) -> None:
    chapters = book.chapters
    if not chapters:
        book.afterword_notes.extend(book.notes)
        return
    after_start = book.afterword[0].page if book.afterword else 10**9
    for note in book.notes:
        if note.page >= after_start:
            book.afterword_notes.append(note)
            continue
        candidates = [c for c in chapters if c.first_page <= note.page <= c.last_page]
        target = None
        if len(candidates) > 1:
            needle = _normalise(note.translation)[:40]
            for c in candidates:
                hay = _normalise(
                    " ".join(b.text for b in c.blocks if b.page == note.page)
                )
                if needle and needle in hay:
                    target = c
                    break
        if target is None and candidates:
            target = candidates[-1]
        if target is None:
            earlier = [c for c in chapters if c.first_page <= note.page]
            target = earlier[-1] if earlier else chapters[0]
        target.notes.append(note)


def load_book() -> Book:
    blocks, joined = _join_seams(_raw_blocks())
    warnings: list[str] = []

    # Front matter: everything before the first part marker.
    first_part = next(
        (i for i, b in enumerate(blocks) if _classify(b.text) == "part"), None
    )
    if first_part is None:
        raise SystemExit(
            "No part markers found in the translation; cannot build a table of contents."
        )
    front, body = blocks[:first_part], blocks[first_part:]

    annotation: list[Block] = []
    dedication: list[str] = []
    in_annotation = False
    for b in front:
        title = _title_text(b.text)
        if title is not None:
            in_annotation = title.lower() in ("annotation", "about the book", "blurb")
            continue
        lines = b.text.split("\n")
        if all(re.fullmatch(r"[*_].+[*_]", ln) for ln in lines):
            dedication.extend(_strip_emphasis(ln) for ln in lines)
            in_annotation = False
            continue
        if in_annotation and b.kind == "para":
            annotation.append(b)

    parts: list[Part] = []
    ending: list[Block] = []
    afterword: list[Block] = []
    afterword_title = "Disclaimer"
    state = "body"  # body -> end -> afterword
    i = 0
    while i < len(body):
        b = body[i]
        kind = _classify(b.text)
        if state == "body":
            if kind == "part":
                m = _PART_RE.match(b.text.strip())
                assert m
                number = _part_number(m.group(1))
                title = _strip_emphasis(m.group("title") or "")
                if not title and i + 1 < len(body) and _title_text(body[i + 1].text):
                    nxt = _title_text(body[i + 1].text) or ""
                    if _classify(body[i + 1].text) == "text":
                        title = nxt
                        i += 1
                parts.append(Part(number=number, title=title))
            elif kind == "chapter":
                number = int(_CHAPTER_RE.match(b.text.strip()).group(1))  # type: ignore[union-attr]
                parts[-1].chapters.append(Chapter(part=parts[-1].number, number=number))
            elif kind == "end":
                state = "end"
            else:
                if not parts[-1].chapters:
                    parts[-1].chapters.append(
                        Chapter(part=parts[-1].number, number=None)
                    )
                block_kind = "break" if kind == "break" else b.kind
                parts[-1].chapters[-1].blocks.append(
                    Block(block_kind, b.text, b.page, b.after_seam)
                )
        elif state == "end":
            title = _title_text(b.text)
            if title is not None:
                afterword_title = title.title() if title.isupper() else title
                state = "afterword"
            else:
                ending.append(b)
        else:
            afterword.append(b)
        i += 1

    # Sanity checks: four parts, chapter numbers without gaps.
    numbers = [p.number for p in parts]
    if numbers != list(range(1, len(parts) + 1)):
        warnings.append(f"part numbers are {numbers}, expected 1..{len(parts)}")
    for p in parts:
        nums = [c.number for c in p.chapters if c.number is not None]
        expected = list(range(1, (max(nums) if nums else 0) + 1))
        missing = sorted(set(expected) - set(nums))
        if missing:
            warnings.append(f"{p.label}: no marker for chapter(s) {_ranges(missing)}")
        dupes = sorted({n for n in nums if nums.count(n) > 1})
        if dupes:
            warnings.append(f"{p.label}: duplicate chapter marker(s) {dupes}")
        if not p.title:
            warnings.append(f"{p.label}: no title found")

    book = Book(
        annotation=annotation,
        dedication=dedication,
        parts=parts,
        ending=ending,
        afterword_title=afterword_title,
        afterword=afterword,
        afterword_notes=[],
        notes=_parse_notes(),
        seams_joined=joined,
        warnings=warnings,
    )
    _assign_notes(book)
    return book


def _ranges(nums: list[int]) -> str:
    out, start, prev = [], None, None
    for n in nums + [None]:  # type: ignore[list-item]
        if start is None:
            start = prev = n
        elif n is not None and n == prev + 1:  # type: ignore[operator]
            prev = n
        else:
            out.append(f"{start}" if start == prev else f"{start}-{prev}")
            start = prev = n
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
        (
            f"{len(book.parts)} parts, {len(chapters)} chapters, {len(book.notes)} notes, "
            f"{book.seams_joined} paragraphs joined across page seams"
        )
    ]
    for p in book.parts:
        nums = [c.number for c in p.chapters if c.number]
        lines.append(
            f"  {p.label}: {p.title} ({len(p.chapters)} chapters, {nums[0] if nums else '-'}-{nums[-1] if nums else '-'})"
        )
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
        "chapter markers, untitled parts), so a release cannot ship a broken contents",
    )
    args = parser.parse_args()
    book = load_book()
    print(describe(book))
    if book.warnings:
        for w in book.warnings:
            print(f"::warning title=Book structure::{w}")
        if args.strict:
            sys.exit(f"{len(book.warnings)} structure warning(s); refusing to build")
