"""Tests for tools/book_text.py: seam joining and note placement."""

import collections
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import book_text as bt  # noqa: E402
from book_text import Block  # noqa: E402


def p(text: str) -> Block:
    return Block("p", text)


@pytest.mark.parametrize(
    "last, first",
    [
        (
            "In the deepest depression, suffering from",
            "post-traumatic stress disorder, I",
        ),
        ('"We need to manage to run to that', 'entrance."'),
        ("If I had lived in some ancient times,", "I might have thought"),
        ("by one wall, by another—", "a drywall covered with film."),
        (
            "the smell of chemicals and...",
            "cold surfaces testified this wasn't a dream.",
        ),
    ],
)
def test_joins_mid_sentence(last: str, first: str) -> None:
    assert bt.continues_onto(p(last), p(first))


@pytest.mark.parametrize(
    "last, first",
    [
        ("I hugged her.", '"She walked again?"'),
        ('"Come on! You really decided I want to sleep with you?"', "I realized"),
        ("afraid he'd notice my agitation:", '"The medical exam results—so fast?"'),
        # an ellipsis followed by a capital is a pause, not a run-on
        ("And then...", "Nothing happened."),
        ("*End of Chunk 04*", "its smell of money."),
        ("**27**", "Something happened to my vision"),
    ],
)
def test_keeps_real_breaks(last: str, first: str) -> None:
    assert not bt.continues_onto(p(last), p(first))


def test_headings_and_scene_breaks_never_join() -> None:
    assert not bt.continues_onto(Block("break", ""), p("and then"))
    assert not bt.continues_onto(p("suffering from"), Block("h3", "2"))


def test_join_text_spacing() -> None:
    assert (
        bt.join_text("suffering from", "post-traumatic")
        == "suffering from post-traumatic"
    )
    assert bt.join_text("And not to go", "—to put") == "And not to go—to put"
    assert bt.join_text("temperament—", "everything!") == "temperament—everything!"


def test_inline_markup_escapes_and_converts() -> None:
    assert bt.inline_markup("a & *b* **c**") == "a &amp; <em>b</em> <strong>c</strong>"
    assert bt.inline_markup("*x*", bold="b", italic="i") == "<i>x</i>"
    marked = "from " + bt.page_ref_token(14) + "post"
    assert bt.inline_markup(marked, page_ref=lambda n: f"[{n}]") == "from [14]post"
    assert bt.inline_markup(marked) == "from post"


# --- The real book -----------------------------------------------------------


@pytest.fixture(scope="module")
def pages() -> list[bt.Page]:
    return bt.load_pages()


def test_every_note_is_placed_once(pages: list[bt.Page]) -> None:
    assert sum(len(bt.page_notes(page)) for page in pages) == 619


def test_page_13_to_14_reads_as_one_sentence(pages: list[bt.Page]) -> None:
    stream = bt.reading_stream(pages)
    joined = [
        b for b in stream if "suffering from post-traumatic stress disorder" in b.text
    ]
    assert len(joined) == 1 and joined[0].page == 13


def test_stream_keeps_all_notes(pages: list[bt.Page]) -> None:
    assert sum(len(b.notes) for b in bt.reading_stream(pages)) == 619


def _shown(blocks: dict[int, list[bt.ReaderBlock]], view: str, numbers) -> list:
    return [b for n in numbers for b in blocks[n] if view in b.show]


def _squash(texts) -> str:
    """Text with page references and all whitespace removed, for comparison."""
    return "".join("".join(bt.strip_refs(t).split()) for t in texts)


@pytest.fixture(scope="module")
def reader(pages: list[bt.Page]) -> dict[int, list[bt.ReaderBlock]]:
    return bt.reader_blocks(pages)


def test_each_view_shows_every_note_and_page_ref_once(
    pages: list[bt.Page], reader: dict[int, list[bt.ReaderBlock]]
) -> None:
    for chunk in sorted({p.chunk for p in pages}):
        numbers = [p.number for p in pages if p.chunk == chunk]
        notes = sum(len(bt.page_notes(p)) for p in pages if p.chunk == chunk)
        for view in ("chunk-en", "chunk-par"):
            shown = _shown(reader, view, numbers)
            assert sum(len(b.notes) for b in shown) == notes, (chunk, view)
    every = [p.number for p in pages]
    for view in ("book-en", "book-par"):
        assert sum(len(b.notes) for b in _shown(reader, view, every)) == 619
    # A page with no English text (the cover, empty page markers) has no
    # paragraph to carry its number.
    with_text = {p.number for p in pages if p.blocks}
    for view in ("book-en", "chunk-en"):
        refs = collections.Counter(
            int(m.group(1))
            for b in _shown(reader, view, every)
            for m in bt._REF_TOKEN.finditer(b.text)
        )
        assert set(refs) == with_text and set(refs.values()) == {1}, view


def test_english_views_cover_their_own_text(
    pages: list[bt.Page], reader: dict[int, list[bt.ReaderBlock]]
) -> None:
    """Each chunk page, and the whole-book page, shows exactly its own text."""
    for chunk in sorted({p.chunk for p in pages}):
        own = [p for p in pages if p.chunk == chunk]
        shown = _shown(reader, "chunk-en", [p.number for p in own])
        written = [b.text for p in own for b in p.blocks]
        assert _squash(b.text for b in shown) == _squash(written), chunk
    shown = _shown(reader, "book-en", [p.number for p in pages])
    assert _squash(b.text for b in shown) == _squash(
        b.text for p in pages for b in p.blocks
    )


def test_side_by_side_text_is_unchanged(
    pages: list[bt.Page], reader: dict[int, list[bt.ReaderBlock]]
) -> None:
    """Side-by-side views show each page's paragraphs exactly as written."""
    for page in pages:
        for view in ("book-par", "chunk-par"):
            shown = [
                bt.strip_refs(b.text) for b in reader[page.number] if view in b.show
            ]
            assert shown == [b.text for b in page.blocks]


def _page(number: int, chunk: int, *blocks: Block) -> bt.Page:
    return bt.Page(number, chunk, list(blocks), "")


def test_seam_at_chunk_boundary_joins_on_book_page_only() -> None:
    pages = [
        _page(1, 1, p("First."), p("In the deepest depression, suffering from")),
        _page(2, 2, p("post-traumatic stress disorder."), p("Next.")),
    ]
    reader = bt.reader_blocks(pages)
    book = [
        bt.strip_refs(b.text) for n in (1, 2) for b in reader[n] if "book-en" in b.show
    ]
    chunk1 = [bt.strip_refs(b.text) for b in reader[1] if "chunk-en" in b.show]
    chunk2 = [bt.strip_refs(b.text) for b in reader[2] if "chunk-en" in b.show]
    assert book == [
        "First.",
        "In the deepest depression, suffering from post-traumatic stress disorder.",
        "Next.",
    ]
    assert chunk1 == ["First.", "In the deepest depression, suffering from"]
    assert chunk2 == ["post-traumatic stress disorder.", "Next."]


def test_page_ref_survives_a_leading_scene_break() -> None:
    reader = bt.reader_blocks([_page(7, 1, Block("break", ""), p("Later."))])
    first = reader[7][0]
    assert first.kind == "break" and bt.page_ref_token(7) in first.text
    assert first.show == bt.EVERYWHERE


def test_note_on_an_empty_page_follows_the_last_text_before_it() -> None:
    pages = [_page(74, 7, p("She smiled."), p("Dimples.")), _page(75, 7)]
    note = bt.Note(80, "x", "y", "nothing quoted")
    bt._place_note(pages, 1, note)
    assert pages[0].blocks[-1].notes == [note]
