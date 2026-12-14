#!/usr/bin/env python3
"""
Aggregate translation data into structured JSON for the web UI.

This script reads:
- original_chunk_*.md files (Ukrainian source text in markdown)
- translation_chunk_*.md files (English translation, one section per page)
- translation_chunk_*_uncertainty.md files (translator's notes)

And outputs:
- webui/src/data/translation-data.json (structured data for Astro)

The data is organised the way the book is: front matter, four parts with
their numbered chapters, and the closing disclaimer. Parts and chapters come
from the markup convention (tools/README.md, tools/book_markup.py). A page
that holds the end of one chapter and the start of the next is split between
the two, in the Ukrainian at the matching inline chapter number.

English text comes from tools/book_text.py, which joins paragraphs across page
seams for continuous reading and places each note after its paragraph. Every
page carries `blocks` for the reader (see `reader_block_json`) and the raw
`english_text` for search. A paragraph never runs on across a heading, so a
chapter page holds every paragraph that ends in it.
"""

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import book_text
from book_markup import CHAPTER, DISCLAIMER, PART
from book_text import Note, ReaderBlock, inline_markup

# Paths
REPO_ROOT = Path(__file__).parent.parent
OUTPUT_FILE = REPO_ROOT / "webui" / "src" / "data" / "translation-data.json"

TOTAL_PAGES = 468
PAGES_PER_CHUNK = 12
EXPECTED_PARTS = 4

FRONT_MATTER = ("opening", "Annotation and dedication")
PAGE_REF = re.compile(r'<span class="page-ref"[^>]*></span>')
BACK_MATTER = ("disclaimer", "Disclaimer")

# Source files, by language, for the reader's feedback reports: the path
# (with {nn} for the two-digit chunk) and the heading that opens each page.
SOURCE_FILES = {
    "en": ("book/translations/v1/translation_chunk_{nn}.md", r"Page"),
    "uk": ("book/translations/v1/original_chunk_{nn}.md", r"Сторінка"),
}


def parse_ukrainian_md(chunk_num: int) -> List[Dict[str, Any]]:
    """Parse Ukrainian source from original_chunk_XX.md"""
    path = (
        REPO_ROOT
        / "book"
        / "translations"
        / "v1"
        / f"original_chunk_{chunk_num:02d}.md"
    )

    if not path.exists():
        print(f"⚠ Warning: {path} not found")
        return []

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # Extract page sections
    # Pattern: ## Сторінка N followed by content until next ## Сторінка
    pages = []

    # Split by ## Сторінка markers
    page_splits = re.split(r"^##\s+Сторінка\s+(\d+)", content, flags=re.MULTILINE)

    # Skip the header (before first page)
    for i in range(1, len(page_splits), 2):
        if i + 1 >= len(page_splits):
            break

        page_num = int(page_splits[i])
        page_content = page_splits[i + 1].strip()

        pages.append(
            {
                "page_number": page_num,
                "ukrainian_text": page_content,
                "char_count": len(page_content),
                "word_count": len(page_content.split()) if page_content else 0,
            }
        )

    return pages


def source_lines(lang: str) -> Dict[int, Dict[str, Any]]:
    """Where each page is written in one language's source files.

    Maps page number -> {"chunk": n, "lines": [first, last]}: the page's
    heading line and its last non-blank line (1-based), so a feedback report
    can link straight to them. A page heading repeated in the same file
    extends the range; one in a later file is ignored, as the text is joined
    to the first.
    """
    template, word = SOURCE_FILES[lang]
    heading = re.compile(rf"^##\s+{word}\s+(\d+)\b")
    found: Dict[int, Dict[str, Any]] = {}
    for chunk in range(1, book_text.CHUNK_COUNT + 1):
        path = REPO_ROOT / template.format(nn=f"{chunk:02d}")
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        starts = [
            (i + 1, int(m.group(1)))
            for i, line in enumerate(lines)
            if (m := heading.match(line))
        ]
        for index, (start, page_num) in enumerate(starts):
            end = starts[index + 1][0] - 1 if index + 1 < len(starts) else len(lines)
            while end > start and not lines[end - 1].strip():
                end -= 1
            if page_num not in found:
                found[page_num] = {"chunk": chunk, "lines": [start, end]}
            elif found[page_num]["chunk"] == chunk:
                found[page_num]["lines"][1] = end
    return found


def page_ref_html(page: int) -> str:
    """Margin reference for the start of a source page (English mode only)."""
    return f'<span class="page-ref" data-page="{page}" aria-hidden="true"></span>'


def note_json(note: Note) -> Dict[str, Any]:
    """A translator's note with its fields as safe inline HTML."""
    return {
        "page": note.page,
        "original": inline_markup(note.original),
        "question": inline_markup(note.question),
        "translation": inline_markup(note.translation),
        "extra": [
            {"label": label, "text": inline_markup(text)} for label, text in note.extra
        ],
    }


# The reader shows each chapter as one continuous page, so it uses the reading
# model's whole-book views: "en" (continuous English) and "par" (side by side).
READER_VIEWS = {"book-en": "en", "book-par": "par"}


def reader_block_json(block: ReaderBlock) -> Optional[Dict[str, Any]]:
    """One block of a page: tag, the views that show it, HTML, notes after it.

    `show` is empty when both views show the block; None means neither does.
    A scene break's HTML is the page reference it may carry; the reader draws
    the break itself.
    """
    show = sorted(READER_VIEWS[v] for v in block.show if v in READER_VIEWS)
    if not show:
        return None
    return {
        "tag": block.kind,
        "show": [] if len(show) == len(READER_VIEWS) else show,
        "html": inline_markup(block.text, page_ref=page_ref_html),
        "notes": [note_json(note) for note in block.notes],
    }


# --------------------------------------------------------------------------
# Book structure
# --------------------------------------------------------------------------


@dataclass
class Stop:
    """One page of the reader: the front matter, a chapter or the disclaimer."""

    slug: str
    title: str = ""
    part: Optional[int] = None
    number: Optional[int] = None
    pages: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class Part:
    number: int
    title: str
    chapters: List[Stop] = field(default_factory=list)


def heading_kind(block: Union[ReaderBlock, book_text.Block]) -> Optional[tuple]:
    """("part", n, title), ("chapter", n) or ("back",) for a structure heading."""
    text = book_text.strip_refs(block.text).strip()
    line = f"{'#' * int(block.kind[1])} {text}" if block.kind[:1] == "h" else ""
    if m := PART.match(line):
        return ("part", int(m.group(1)), m.group(2).strip())
    if m := CHAPTER.match(line):
        return ("chapter", int(m.group(1)))
    if line == DISCLAIMER:
        return ("back",)
    return None


def split_markdown(markdown: str) -> List[str]:
    """A page's Markdown cut before each part, chapter or disclaimer heading."""
    pieces = [""]
    for line in markdown.split("\n"):
        if PART.match(line) or CHAPTER.match(line) or line == DISCLAIMER:
            pieces.append("")
        pieces[-1] += line + "\n"
    # Merge a piece with nothing but headings into the next one, as the
    # segments are merged in build_structure, so the two lists stay aligned.
    merged: List[str] = []
    for piece in pieces:
        if merged and not markdown_body(merged[-1]):
            merged[-1] += piece
        else:
            merged.append(piece)
    return merged


def markdown_body(markdown: str) -> str:
    """Markdown without its part, chapter and disclaimer headings."""
    return "\n".join(
        line
        for line in markdown.strip().split("\n")
        if not (PART.match(line) or CHAPTER.match(line) or line == DISCLAIMER)
    ).strip()


def find_uk_marker(text: str, kind: tuple) -> Optional[re.Match]:
    """Where a part, chapter or the disclaimer starts in a Ukrainian page.

    The source carries the markers inline: 'Частина 2 Дівчина з кроликом… 1 Коли…'
    for a part, '…кінець речення. 14 Кричали…' for a chapter.
    """
    if kind[0] == "part":
        return re.search(rf"Частина\s+{kind[1]}\b", text)
    if kind[0] == "chapter":
        return re.search(
            rf"(?:^|(?<=\s)){kind[1]}(?:\s+(?=[^\d\s.,:;])|\s*\Z)", text, re.M
        )
    return re.search(r"DISCLAIMER|Дисклеймер", text, re.I)


def cut_uk_marker(text: str, kind: tuple) -> Optional[tuple]:
    """(text before the marker, text after the heading it starts), or None.

    A part heading runs on to its first chapter's number; when that is found
    the part's title goes with the heading, as the chapter page draws both.
    """
    found = find_uk_marker(text, kind)
    if not found:
        return None
    after = text[found.end() :]
    if kind[0] == "part":
        first = find_uk_marker(after, ("chapter", 1))
        after = after[first.end() :] if first else text[found.start() :]
    return text[: found.start()], after


@dataclass
class Segment:
    """The part of one page that belongs to one stop."""

    stop: Stop
    opened_by: Optional[tuple]  # the heading this segment starts after
    blocks: List[ReaderBlock] = field(default_factory=list)
    written: List[book_text.Block] = field(default_factory=list)  # for note counts
    lead: List[ReaderBlock] = field(default_factory=list)  # stripped headings


def cut_at_headings(blocks: list) -> tuple:
    """Blocks split at structure headings: (groups, heading kinds, headings)."""
    groups: List[list] = [[]]
    kinds: List[tuple] = []
    headings: list = []
    for block in blocks:
        kind = heading_kind(block)
        if kind is None:
            groups[-1].append(block)
        else:
            groups.append([])
            kinds.append(kind)
            headings.append(block)
    return groups, kinds, headings


def build_structure(
    english_pages: List[book_text.Page], uk_pages: Dict[int, Dict[str, Any]]
) -> tuple:
    reader_blocks = book_text.reader_blocks(english_pages)
    english_by_number = {p.number: p for p in english_pages}

    front = Stop(slug=FRONT_MATTER[0], title=FRONT_MATTER[1])
    back = Stop(slug=BACK_MATTER[0], title=BACK_MATTER[1])
    parts: List[Part] = []
    problems: List[str] = []
    current = front
    fallbacks: List[int] = []

    for page_num in sorted(set(english_by_number) | set(uk_pages)):
        page = english_by_number.get(page_num)
        uk = uk_pages.get(page_num, {}).get("ukrainian_text", "")

        # Cut the page at each structure heading. The chapter page draws the
        # heading itself, so it is dropped here; its page reference and notes
        # move to the block after it.
        groups, kinds, headings = cut_at_headings(reader_blocks.get(page_num, []))
        written, written_kinds, _ = cut_at_headings(page.blocks if page else [])
        if written_kinds != kinds:
            problems.append(f"page {page_num}: headings differ between views")
            continue

        segments = [Segment(current, None, groups[0], written[0])]
        for kind, heading, group, written_group in zip(
            kinds, headings, groups[1:], written[1:]
        ):
            if kind[0] == "part":
                parts.append(Part(kind[1], kind[2]))
            elif kind[0] == "chapter":
                if not parts:
                    problems.append(f"page {page_num}: chapter before any part")
                    continue
                current = Stop(
                    slug=f"part-{parts[-1].number}/chapter-{kind[1]}",
                    part=parts[-1].number,
                    number=kind[1],
                )
                parts[-1].chapters.append(current)
            else:
                current = back
            previous = segments[-1]
            if not previous.blocks and not previous.written:
                # Nothing before this heading since the last one (a part
                # heading before its first chapter, or the top of the page)
                segments.pop()
                segment = Segment(current, previous.opened_by or kind)
                segment.lead = previous.lead
            else:
                segment = Segment(current, kind)
            segment.lead = segment.lead + [heading]
            segment.blocks, segment.written = group, written_group
            segments.append(segment)

        # Ukrainian per segment, cut at the inline markers
        uk_slices: List[str] = []
        elsewhere: Dict[int, str] = {}
        rest = uk
        for index, segment in enumerate(segments):
            kind = segment.opened_by
            if kind is None:
                continue
            cut = cut_uk_marker(rest, kind)
            if index == 0:
                if cut and not cut[0].strip():
                    rest = cut[1]
                continue
            if cut:
                uk_slices.append(cut[0])
                rest = cut[1]
                continue
            fallbacks.append(page_num)
            previous_uk = uk_pages.get(page_num - 1, {}).get("ukrainian_text", "")
            if find_uk_marker(previous_uk, kind):
                uk_slices.append("")
                elsewhere[index - 1] = "next"
            else:
                uk_slices.append(rest)
                rest = ""
                elsewhere[index] = "previous"
        uk_slices.append(rest)

        markdown_pieces = split_markdown(page.markdown if page else "")
        if page and len(markdown_pieces) != len(segments):
            problems.append(
                f"page {page_num}: {len(markdown_pieces)} Markdown pieces"
                f" for {len(segments)} segments"
            )
        for index, (segment, uk_text) in enumerate(zip(segments, uk_slices)):
            uk_text = uk_text.strip()
            blocks = [b for b in map(reader_block_json, segment.blocks) if b]
            lead_refs = "".join(
                ref
                for h in segment.lead
                for ref in PAGE_REF.findall(
                    inline_markup(h.text, page_ref=page_ref_html)
                )
            )
            lead_notes = [note_json(n) for h in segment.lead for n in h.notes]
            if blocks:
                blocks[0]["html"] = lead_refs + blocks[0]["html"]
                blocks[0]["notes"] = lead_notes + blocks[0]["notes"]
            if not blocks and not uk_text:
                continue  # nothing to show (the cover, or a heading at a page end)
            notes = [h.notes for h in segment.lead] + [b.notes for b in segment.written]
            english = markdown_pieces[index] if index < len(markdown_pieces) else ""
            entry = {
                "page_number": page_num,
                "ukrainian_text": uk_text,
                "char_count": len(uk_text),
                "word_count": len(uk_text.split()),
                "english_text": markdown_body(english),
                "blocks": blocks,
                "uncertainties": [note_json(n) for group in notes for n in group],
            }
            if index in elsewhere:
                entry["ukrainian_with"] = elsewhere[index]
            segment.stop.pages.append(entry)

    if fallbacks:
        print(f"  Ukrainian split by page (no inline marker found): pages {fallbacks}")

    if len(parts) != EXPECTED_PARTS:
        problems.append(f"expected {EXPECTED_PARTS} parts, found {len(parts)}")
    for index, part in enumerate(parts, start=1):
        if part.number != index:
            problems.append(f"part {part.number} found where part {index} was expected")
        chapter_numbers = [c.number for c in part.chapters]
        if chapter_numbers != list(range(1, len(chapter_numbers) + 1)):
            problems.append(
                f"part {part.number}: chapters out of sequence: {chapter_numbers}"
            )
    return front, parts, back, problems


def stop_json(stop: Stop) -> Dict[str, Any]:
    numbers = [p["page_number"] for p in stop.pages]
    data: Dict[str, Any] = {"slug": stop.slug}
    if stop.title:
        data["title"] = stop.title
    if stop.part is not None:
        data["part"] = stop.part
        data["number"] = stop.number
    data.update(
        {
            "start_page": min(numbers) if numbers else 0,
            "end_page": max(numbers) if numbers else 0,
            "uncertainty_count": sum(len(p["uncertainties"]) for p in stop.pages),
            "pages": stop.pages,
        }
    )
    return data


def main():
    """Main entry point"""
    print("=" * 60)
    print("Building translation data for web UI...")
    print("=" * 60)

    english_pages = book_text.load_pages()
    uk_pages: Dict[int, Dict[str, Any]] = {}
    for chunk_num in range(1, book_text.CHUNK_COUNT + 1):
        for page in parse_ukrainian_md(chunk_num):
            uk_pages[page["page_number"]] = page

    front, parts, back, problems = build_structure(english_pages, uk_pages)
    if problems:
        print("✗ Book structure problems (see tools/README.md, Markup convention):")
        for problem in problems:
            print(f"  - {problem}")
        sys.exit(1)

    stops = [front] + [c for p in parts for c in p.chapters] + [back]

    # Where each page is written, for the reader's feedback reports
    sources = {lang: source_lines(lang) for lang in SOURCE_FILES}
    for stop in stops:
        for page in stop.pages:
            page["source"] = {
                lang: found.get(page["page_number"]) for lang, found in sources.items()
            }

    # First place each page appears with English text, for resolving page
    # numbers and old page links (the English view hides pages without it)
    page_index: List[List[Any]] = []
    seen = set()
    for stop in stops:
        for page in stop.pages:
            if page["page_number"] not in seen and page["blocks"]:
                seen.add(page["page_number"])
                page_index.append([page["page_number"], stop.slug])

    parts_json = []
    for part in parts:
        chapters = [stop_json(c) for c in part.chapters]
        parts_json.append(
            {
                "number": part.number,
                "title": part.title,
                "start_page": chapters[0]["start_page"],
                "end_page": chapters[-1]["end_page"],
                "chapters": chapters,
            }
        )

    pages_with_content = len({p["page_number"] for s in stops for p in s.pages})
    total_uncertainties = sum(len(p["uncertainties"]) for s in stops for p in s.pages)
    chapter_count = sum(len(p.chapters) for p in parts)

    output_data = {
        "book_title": "Танець недоумка / The Dance of the Fool",
        "author": "Ілларіон Павлюк / Illarion Pavliuk",
        "total_pages": TOTAL_PAGES,
        "actual_pages_with_content": pages_with_content,
        "total_parts": len(parts),
        "total_chapters": chapter_count,
        "total_uncertainties": total_uncertainties,
        "front_matter": stop_json(front),
        "parts": parts_json,
        "back_matter": stop_json(back),
        "page_index": page_index,
        # Source file paths by language, {nn} standing for the chunk number
        "sources": {lang: template for lang, (template, _) in SOURCE_FILES.items()},
        # The retired per-chunk pages, for redirecting their old addresses
        "chunks": [
            {
                "chunk_number": n,
                "start_page": (n - 1) * PAGES_PER_CHUNK + 1,
                "end_page": n * PAGES_PER_CHUNK,
            }
            for n in range(1, book_text.CHUNK_COUNT + 1)
        ],
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print()
    print("=" * 60)
    print(f"✓ {len(parts)} parts, {chapter_count} chapters")
    for part in parts:
        print(f"  Part {part.number}: {part.title} — {len(part.chapters)} chapters")
    print(f"  Pages: {pages_with_content} ({len(seen)} with English)")
    print(f"  Uncertainties: {total_uncertainties}")
    print(f"  Output: {OUTPUT_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    main()
