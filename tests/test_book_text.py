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


def test_reader_blocks_show_each_page_and_note_once_per_mode(
    pages: list[bt.Page],
) -> None:
    blocks = bt.reader_blocks(pages)
    for modes in (("both", "en"), ("both", "parallel")):
        shown = [b for page in blocks.values() for b in page if b.mode in modes]
        assert sum(len(b.notes) for b in shown) == 619
    refs = collections.Counter(
        int(m.group(1))
        for page in blocks.values()
        for b in page
        if b.mode in ("both", "en")
        for m in bt._REF_TOKEN.finditer(b.text)
    )
    assert set(refs) == {page.number for page in pages}
    assert set(refs.values()) == {1}


def test_side_by_side_text_is_unchanged(pages: list[bt.Page]) -> None:
    """Side-by-side mode shows each page's paragraphs exactly as written."""
    blocks = bt.reader_blocks(pages)
    for page in pages:
        shown = [bt.strip_refs(b.text) for b in blocks[page.number] if b.mode != "en"]
        assert shown == [b.text for b in page.blocks]
