"""Reading model for the English translation, shared by every output.

The translation Markdown (``book/translations/v1/translation_chunk_NN.md``) is
kept page-structured: one ``## Page N`` section per source page, so the
side-by-side reader can line English up with the Ukrainian original. Source
pages end wherever the printed book ran out of paper, which is often in the
middle of a sentence. This module turns those sections into something that
reads like a book, at build time, without touching the Markdown:

* :func:`load_pages` parses every chunk into logical pages in reading order and
  attaches each translator's note to the paragraph it refers to.
* :func:`reading_stream` joins paragraphs across page seams for the PDF and
  EPUB.
* :func:`reader_blocks` does the same for the web reader, keeping a per-page
  version of the seam paragraphs for side-by-side mode.

A seam is joined only when the page's last paragraph plainly stops mid-sentence
(see :func:`continues_onto`). Anything that ends like a sentence, a heading, a
scene break or a fully emphasised line is left alone.

Standard library only, so the web build can import it with a bare ``python3``.
"""

from __future__ import annotations

import bisect
import html
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

REPO_ROOT = Path(__file__).resolve().parent.parent
V1_DIR = REPO_ROOT / "book" / "translations" / "v1"
CHUNK_COUNT = 39

# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------


@dataclass
class Note:
    """One translator's note from a ``translation_chunk_NN_uncertainty.md`` file."""

    page: int
    original: str
    question: str
    translation: str
    extra: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class Block:
    """A block of page text: a paragraph, a heading or a scene break."""

    kind: str  # "p", "h1".."h4" or "break"
    text: str  # inline Markdown; empty for "break"
    notes: list[Note] = field(default_factory=list)


@dataclass
class Page:
    """A logical source page: all ``## Page N`` sections that carry number N."""

    number: int
    chunk: int
    blocks: list[Block]
    markdown: str  # the page's text as written, for search


@dataclass
class StreamBlock:
    """A block of the continuous reading stream (PDF, EPUB)."""

    kind: str
    text: str
    notes: list[Note]
    chunk: int  # chunk the block starts in
    page: int  # page the block starts on


# Where the web reader can show a block: the whole-book page or a chunk page,
# each in continuous English mode or side by side.
VIEWS = ("book-en", "book-par", "chunk-en", "chunk-par")
EVERYWHERE = frozenset(VIEWS)


@dataclass
class ReaderBlock:
    """A block as the web reader renders it inside one page.

    ``show`` is the set of :data:`VIEWS` that display the block. ``text`` may
    contain page-reference tokens (see :func:`page_ref_token`).
    """

    kind: str
    text: str
    show: frozenset[str]
    notes: list[Note]


# ---------------------------------------------------------------------------
# Inline Markdown
# ---------------------------------------------------------------------------

_REF_OPEN, _REF_CLOSE = "", ""
_REF_TOKEN = re.compile(f"{_REF_OPEN}(\\d+){_REF_CLOSE}")


def page_ref_token(page: int) -> str:
    """A placeholder marking where source page ``page`` begins inside a block."""
    return f"{_REF_OPEN}{page}{_REF_CLOSE}"


def inline_markup(
    text: str,
    *,
    bold: str = "strong",
    italic: str = "em",
    page_ref: Callable[[int], str] | None = None,
) -> str:
    """Convert inline Markdown (``**bold**``, ``*italic*``) to escaped markup.

    Works for HTML and XHTML and for ReportLab's paragraph markup (pass
    ``bold="b", italic="i"``). Page-reference tokens become ``page_ref(n)``,
    or are dropped when no ``page_ref`` is given. Line breaks inside the text
    become ``<br/>``.
    """
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", rf"<{bold}>\1</{bold}>", out, flags=re.S)
    out = re.sub(r"\*(.+?)\*", rf"<{italic}>\1</{italic}>", out, flags=re.S)
    out = _REF_TOKEN.sub(lambda m: page_ref(int(m.group(1))) if page_ref else "", out)
    return out.replace("\n", "<br/>")


def strip_refs(text: str) -> str:
    return _REF_TOKEN.sub("", text)


# ---------------------------------------------------------------------------
# Seams
# ---------------------------------------------------------------------------

_SENTENCE_END = (".", "!", "?", "…")
_CLOSERS = "*_\"”’')]»"
_WHOLLY_EMPHASISED = re.compile(r"^(\*{1,3})[^*].*\1$", re.S)
_DASHES = ("—", "–")


def _opening_char(text: str) -> str:
    """First character that is not an opening quote or emphasis marker."""
    stripped = text.lstrip(" *_\"“‘'«(")
    return stripped[:1]


def continues_onto(last: Block, first: Block) -> bool:
    """True when paragraph ``last`` runs on into paragraph ``first``.

    ``last`` ends one page and ``first`` opens the next. They are one
    paragraph when ``last`` stops without ending a sentence, for example
    ``"... suffering from"`` followed by ``"post-traumatic stress ..."``, or
    when it trails off with an ellipsis and the next page carries on in lower
    case. A colon followed by a quotation or a capital is the book's way of
    introducing a new line of dialogue, so that stays a break. Headings,
    scene breaks and fully emphasised lines (``*End of Chunk 01*``,
    ``**27**``) never join.
    """
    if last.kind != "p" or first.kind != "p":
        return False
    if _WHOLLY_EMPHASISED.match(last.text) or _WHOLLY_EMPHASISED.match(first.text):
        return False
    core = strip_refs(last.text).rstrip().rstrip(_CLOSERS).rstrip()
    if not core:
        return False
    opening = _opening_char(first.text)
    if core.endswith("...") or core.endswith("…"):
        return opening.islower()
    if core.endswith(_SENTENCE_END):
        return False
    if core.endswith(":"):
        starts_new_line = first.text.lstrip()[:1] in "\"“«'‘" or opening.isupper()
        return not starts_new_line
    return True


def join_text(head: str, tail: str) -> str:
    """Join two halves of a paragraph split by a page seam."""
    head, tail = head.rstrip(), tail.lstrip()
    if head.endswith(_DASHES) or strip_refs(tail).startswith(_DASHES):
        return head + tail
    return f"{head} {tail}"


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

_CHUNK_TITLE = re.compile(r"\A\s*#\s+Translation\b[^\n]*\n?")  # either title style
_PAGE_HEADING = re.compile(r"^##\s+Page\s+(\d+)\b([^\n]*)$", re.M)
_SECTION_SUFFIX = re.compile(r"^\s*\(Section\s+(\d+)\)\s*$")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_BREAK = re.compile(r"^(?:\*\s*){3,}$|^(?:-\s*){3,}$|^(?:_\s*){3,}$")


def _warn(message: str) -> None:
    print(f"  warning: {message}", file=sys.stderr)


def parse_blocks(markdown: str) -> list[Block]:
    """Split one page's Markdown into paragraphs, headings and scene breaks.

    Lines of one paragraph are joined with spaces, which is how HTML and the
    PDF have always rendered them.
    """
    blocks: list[Block] = []
    para: list[str] = []

    def flush() -> None:
        if para:
            blocks.append(Block("p", " ".join(para)))
            para.clear()

    for raw in markdown.split("\n"):
        line = raw.strip()
        if not line:
            flush()
            continue
        heading = _HEADING.match(line)
        if heading:
            flush()
            level = min(len(heading.group(1)), 4)
            blocks.append(Block(f"h{level}", heading.group(2)))
        elif _BREAK.match(line):
            flush()
            blocks.append(Block("break", ""))
        else:
            para.append(line)
    flush()
    return blocks


def _sections(chunk: int, path: Path) -> Iterator[tuple[int, str, str]]:
    """Yield ``(page, heading suffix, markdown)`` for each page section."""
    content = _CHUNK_TITLE.sub("", path.read_text(encoding="utf-8"), count=1)
    parts = _PAGE_HEADING.split(content)
    if parts[0].strip():
        _warn(f"{path.name}: text before the first page heading is ignored")
    for i in range(1, len(parts), 3):
        yield int(parts[i]), parts[i + 1], parts[i + 2].strip()


def _suffix_blocks(path: Path, page: int, suffix: str) -> list[Block]:
    """Blocks implied by extra text on a page heading (``## Page 364 (Section 17)``).

    Some chapters are marked only this way. ``(Section N)`` becomes a chapter
    number heading; anything else is dropped with a warning, because the text
    it names is already in the page body.
    """
    suffix = suffix.strip()
    if not suffix:
        return []
    section = _SECTION_SUFFIX.match(suffix)
    if section:
        return [Block("h3", section.group(1))]
    _warn(f"{path.name}: dropped page heading text 'Page {page} {suffix}'")
    return []


def _append(page: Page, blocks: list[Block]) -> None:
    """Add a further section of the same page, joining a mid-sentence seam."""
    if page.blocks and blocks and continues_onto(page.blocks[-1], blocks[0]):
        last = page.blocks[-1]
        last.text = join_text(last.text, blocks[0].text)
        blocks = blocks[1:]
    page.blocks.extend(blocks)


def parse_notes(chunk: int, path: Path) -> list[Note]:
    """Read every ``**Original:**`` entry of an uncertainty file.

    An entry is a run of ``**Label:** value`` lines starting at Original; a
    value may continue on following lines (lists) up to a blank line. Each
    entry belongs to the nearest ``## Page N`` heading above it.
    """
    if not path.exists():
        return []
    notes: list[Note] = []
    page: int | None = None
    fields: list[list[str]] | None = None  # [[label, value], ...]

    def close() -> None:
        nonlocal fields
        if fields:
            values = {label: value.strip() for label, value in fields}
            extra = [
                (label, value.strip())
                for label, value in fields
                if label not in ("Original", "Question", "Current translation")
            ]
            if page is None:
                _warn(f"{path.name}: note before any page heading is ignored")
            else:
                notes.append(
                    Note(
                        page=page,
                        original=values.get("Original", ""),
                        question=values.get("Question", ""),
                        translation=values.get("Current translation", ""),
                        extra=extra,
                    )
                )
        fields = None

    label_line = re.compile(r"^\*\*([^*]+?):\*\*\s*(.*)$")
    for raw in path.read_text(encoding="utf-8").split("\n"):
        line = raw.rstrip()
        heading = re.match(r"^##\s+Page\s+(\d+)", line)
        if heading:
            close()
            page = int(heading.group(1))
            continue
        if line.startswith("#") or not line.strip():
            close()
            continue
        labelled = label_line.match(line)
        if labelled and labelled.group(1) == "Original":
            close()
            fields = [["Original", labelled.group(2)]]
        elif fields is not None and labelled:
            fields.append([labelled.group(1), labelled.group(2)])
        elif fields is not None:
            fields[-1][1] += "\n" + line.strip()
    close()
    return notes


# ---------------------------------------------------------------------------
# Notes to paragraphs
# ---------------------------------------------------------------------------


def _norm(text: str) -> str:
    """Lower case, no quotes or emphasis, single spaces: for loose matching."""
    text = strip_refs(text).lower()
    text = re.sub(r"[\"'“”‘’«»*_]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _needles(note: Note) -> list[str]:
    """Quoted pieces of the note's English translation, longest first.

    ``"forest devil" / "devil-beast"`` gives both phrases; a quotation that
    skips text with an ellipsis is split at it.
    """
    quoted = re.findall(r"[\"“]([^\"”]+)[\"”]", note.translation)
    pieces = [part for q in quoted for part in re.split(r"\.\.\.|…", q)]
    needles = {_norm(p.strip(" .,!?;:")) for p in pieces}
    return sorted((n for n in needles if len(n) >= 3), key=len, reverse=True)


# A note's page label can be a page or two off (some chunks were translated
# with coarse page headings), so look on nearby pages before giving up.
_NOTE_SEARCH_ORDER = (0, 1, -1, 2, -2, 3, -3)


def _place_note(pages: list[Page], index: int, note: Note) -> None:
    """Attach ``note`` after the paragraph it refers to.

    The paragraph is the first one that contains a phrase the note quotes from
    the translation, looked for on the note's own page and then nearby. A
    note that quotes nothing findable follows the last paragraph of its page.
    """
    needles = _needles(note)
    for offset in _NOTE_SEARCH_ORDER if needles else ():
        if not 0 <= index + offset < len(pages):
            continue
        for block in pages[index + offset].blocks:
            text = _norm(block.text)
            if any(needle in text for needle in needles):
                block.notes.append(note)
                return
    candidates = [b for b in pages[index].blocks if b.kind != "break"]
    if candidates:
        candidates[-1].notes.append(note)
    else:
        _warn(f"note for page {note.page} has no text to follow")


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def load_pages(v1_dir: Path = V1_DIR) -> list[Page]:
    """All English pages in reading order, each with its notes placed.

    Consecutive sections with the same page number (a chunk that ran one page
    long, a repeated heading) become one page, so no text is lost. A note
    whose page has no English section goes to the nearest earlier page.
    """
    pages: list[Page] = []
    notes: list[Note] = []
    for chunk in range(1, CHUNK_COUNT + 1):
        path = v1_dir / f"translation_chunk_{chunk:02d}.md"
        if not path.exists():
            _warn(f"{path.name} not found")
            continue
        for number, suffix, markdown in _sections(chunk, path):
            blocks = _suffix_blocks(path, number, suffix) + parse_blocks(markdown)
            if pages and pages[-1].number == number:
                _append(pages[-1], blocks)
                pages[-1].chunk = chunk
                pages[-1].markdown += "\n\n" + markdown
            else:
                pages.append(Page(number, chunk, blocks, markdown))
        notes += parse_notes(
            chunk, v1_dir / f"translation_chunk_{chunk:02d}_uncertainty.md"
        )

    numbers = [p.number for p in pages]
    if numbers != sorted(numbers):
        _warn("page numbers are out of order; notes may land on the wrong page")
    for note in notes:
        index = bisect.bisect_right(numbers, note.page) - 1
        _place_note(pages, max(index, 0), note)
    return pages


def page_notes(page: Page) -> list[Note]:
    return [note for block in page.blocks for note in block.notes]


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------


def reading_stream(pages: list[Page]) -> list[StreamBlock]:
    """The whole book as continuous blocks, paragraphs joined across seams."""
    stream: list[StreamBlock] = []
    pending: StreamBlock | None = None
    for i, page in enumerate(pages):
        following = pages[i + 1].blocks if i + 1 < len(pages) else []
        for j, block in enumerate(page.blocks):
            if j == 0 and pending is not None:
                current = pending
                current.text = join_text(current.text, block.text)
                current.notes += block.notes
                pending = None
            else:
                current = StreamBlock(
                    block.kind, block.text, list(block.notes), page.chunk, page.number
                )
                stream.append(current)
            is_last = j == len(page.blocks) - 1
            if is_last and following and continues_onto(block, following[0]):
                pending = current
    return stream


def _english_seams(
    pages: list[Page], breaks_after: Callable[[int], bool]
) -> list[tuple[tuple[str, list[Note]] | None, bool]]:
    """Continuous English for one view of the reader, page by page.

    For each page: the whole paragraph its first block completes, with that
    paragraph's notes (``None`` unless a paragraph runs on into the page), and
    whether its last paragraph runs on into the next page. ``breaks_after(i)``
    stops paragraphs running on from page ``i``, for a view that ends there.
    """
    seams: list[tuple[tuple[str, list[Note]] | None, bool]] = []
    carry: tuple[str, list[Note]] | None = None
    for i, page in enumerate(pages):
        blocks = page.blocks
        ref = page_ref_token(page.number)
        has_next = i + 1 < len(pages) and not breaks_after(i)
        following = pages[i + 1].blocks if has_next else []
        splits = bool(blocks and following) and continues_onto(blocks[-1], following[0])
        whole = None
        if carry is not None and blocks:
            whole = (
                join_text(carry[0], ref + blocks[0].text),
                carry[1] + blocks[0].notes,
            )
        carry = None
        if splits:
            if len(blocks) == 1:
                carry = whole or (ref + blocks[0].text, list(blocks[0].notes))
            else:
                carry = (blocks[-1].text, list(blocks[-1].notes))
        seams.append((whole, splits))
    return seams


def reader_blocks(
    pages: list[Page], chunk_of: Callable[[Page], int] | None = None
) -> dict[int, list[ReaderBlock]]:
    """Blocks for each page of the web reader, keyed by page number.

    Side by side, every page shows exactly as written. In continuous English
    a paragraph that crosses a seam shows once, whole, at the top of the page
    where it ends, with a reference token where each page begins. The
    whole-book page joins across chunk boundaries; a chunk page cannot, as the
    next page is elsewhere, so there such a paragraph shows as written.
    ``chunk_of`` gives the chunk page a page is shown on (default
    ``page.chunk``). In every view each page's reference token and each note
    appear exactly once.
    """
    chunk = [(chunk_of or (lambda page: page.chunk))(page) for page in pages]
    views = {
        "book": _english_seams(pages, lambda i: False),
        "chunk": _english_seams(pages, lambda i: chunk[i] != chunk[i + 1]),
    }
    result: dict[int, list[ReaderBlock]] = {}
    for i, page in enumerate(pages):
        last = len(page.blocks) - 1
        out: list[ReaderBlock] = []
        for j, block in enumerate(page.blocks):
            if j == 0:
                # The whole paragraph, in the English views that join it here.
                wholes: dict[str, tuple[list[Note], set[str]]] = {}
                for view, seams in views.items():
                    whole, splits = seams[i]
                    if whole is not None and not (last == 0 and splits):
                        wholes.setdefault(whole[0], (whole[1], set()))[1].add(
                            f"{view}-en"
                        )
                for text, (notes, show) in wholes.items():
                    out.append(ReaderBlock(block.kind, text, frozenset(show), notes))

            # The block as written; English views hide it where it is part of
            # a paragraph shown whole on this page or a later one.
            show = {"book-par", "chunk-par"}
            for view, seams in views.items():
                whole, splits = seams[i]
                moved = (j == 0 and whole is not None) or (j == last and splits)
                if not moved:
                    show.add(f"{view}-en")
            text = page_ref_token(page.number) + block.text if j == 0 else block.text
            out.append(
                ReaderBlock(block.kind, text, frozenset(show), list(block.notes))
            )
        result[page.number] = out
    return result
