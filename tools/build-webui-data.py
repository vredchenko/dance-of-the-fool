#!/usr/bin/env python3
"""
Aggregate translation data into structured JSON for the web UI.

This script reads:
- original_chunk_*.md files (Ukrainian source text in markdown)
- translation_chunk_*.md files (English translation, one section per page)
- translation_chunk_*_uncertainty.md files (translator's notes)

And outputs:
- webui/src/data/translation-data.json (structured data for Astro)

English text comes from tools/book_text.py, which joins paragraphs across page
seams for continuous reading and places each note after its paragraph. Every
page carries `blocks` for the reader (see `reader_block_json`) and the raw
`english_text` for search.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

import book_text
from book_text import Note, ReaderBlock, inline_markup

# Paths
REPO_ROOT = Path(__file__).parent.parent
OUTPUT_FILE = REPO_ROOT / "webui" / "src" / "data" / "translation-data.json"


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


def reader_block_json(block: ReaderBlock) -> Dict[str, Any]:
    """One block of a page: tag, the views that show it, HTML, notes after it.

    `show` is empty when every view shows the block. A scene break's HTML is
    the page reference it may carry; the reader draws the break itself.
    """
    show = [] if block.show == book_text.EVERYWHERE else sorted(block.show)
    return {
        "tag": block.kind,
        "show": show,
        "html": inline_markup(block.text, page_ref=page_ref_html),
        "notes": [note_json(note) for note in block.notes],
    }


def empty_page(page_num: int) -> Dict[str, Any]:
    return {
        "page_number": page_num,
        "ukrainian_text": "",
        "char_count": 0,
        "word_count": 0,
        "english_text": "",
        "blocks": [],
        "uncertainties": [],
    }


def build_complete_data() -> List[Dict[str, Any]]:
    """Build complete translation dataset"""
    english_pages = book_text.load_pages()

    # Ukrainian pages define which chunk a page belongs to.
    chunk_pages: Dict[int, Dict[int, Dict[str, Any]]] = {}
    chunk_of_page: Dict[int, int] = {}
    for chunk_num in range(1, book_text.CHUNK_COUNT + 1):
        page_map = chunk_pages.setdefault(chunk_num, {})
        for page in parse_ukrainian_md(chunk_num):
            page_num = page["page_number"]
            page_map[page_num] = {**empty_page(page_num), **page}
            chunk_of_page[page_num] = chunk_num

    def chunk_of(page: book_text.Page) -> int:
        return chunk_of_page.get(page.number, page.chunk)

    reader_blocks = book_text.reader_blocks(english_pages, chunk_of)

    for page in english_pages:
        chunk_num = chunk_of(page)
        entry = chunk_pages[chunk_num].setdefault(page.number, empty_page(page.number))
        entry["english_text"] = page.markdown
        entry["blocks"] = [reader_block_json(b) for b in reader_blocks[page.number]]
        entry["uncertainties"] = [note_json(n) for n in book_text.page_notes(page)]

    chunks = []
    for chunk_num in range(1, book_text.CHUNK_COUNT + 1):
        print(f"Processing chunk {chunk_num:02d}...")
        page_map = chunk_pages[chunk_num]
        # Pages with no text in either language (the cover) are not part of the reading flow
        page_numbers = sorted(
            pn
            for pn, pg in page_map.items()
            if pg["english_text"].strip() or pg["ukrainian_text"].strip()
        )
        start_page = page_numbers[0] if page_numbers else 0
        end_page = page_numbers[-1] if page_numbers else 0
        total_uncertainties = sum(
            len(page_map[pn]["uncertainties"]) for pn in page_numbers
        )

        chunks.append(
            {
                "chunk_number": chunk_num,
                "page_range": f"{start_page}-{end_page}",
                "start_page": start_page,
                "end_page": end_page,
                "page_count": len(page_numbers),
                "uncertainty_count": total_uncertainties,
                "pages": [page_map[pn] for pn in page_numbers],
            }
        )

    return chunks


def main():
    """Main entry point"""
    print("=" * 60)
    print("Building translation data for web UI...")
    print("=" * 60)

    chunks = build_complete_data()

    # Calculate statistics
    total_pages = sum(len(c["pages"]) for c in chunks)
    total_uncertainties = sum(c["uncertainty_count"] for c in chunks)

    # Create output directory
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Write JSON
    output_data = {
        "book_title": "Танець недоумка / The Dance of the Fool",
        "author": "Ілларіон Павлюк / Illarion Pavliuk",
        "total_chunks": len(chunks),
        "total_pages": 468,
        "actual_pages_with_content": total_pages,
        "total_uncertainties": total_uncertainties,
        "chunks": chunks,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print()
    print("=" * 60)
    print(f"✓ Successfully processed {len(chunks)} chunks")
    print(f"  Pages: {total_pages}")
    print(f"  Uncertainties: {total_uncertainties}")
    print(f"  Output: {OUTPUT_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    main()
