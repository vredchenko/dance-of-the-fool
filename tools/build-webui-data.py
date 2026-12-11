#!/usr/bin/env python3
"""
Aggregate translation data into structured JSON for the web UI.

This script reads:
- original_chunk_*.md files (Ukrainian source text in markdown)
- translation_chunk_*.md files (English translations)
- translation_chunk_*_uncertainty.md files (translation notes)

And outputs:
- webui/src/data/translation-data.json (structured data for Astro)
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Any

# Paths
REPO_ROOT = Path(__file__).parent.parent
OUTPUT_FILE = REPO_ROOT / "webui" / "src" / "data" / "translation-data.json"

def parse_ukrainian_md(chunk_num: int) -> List[Dict[str, Any]]:
    """Parse Ukrainian source from original_chunk_XX.md"""
    path = REPO_ROOT / "book" / "translations" / "v1" / f"original_chunk_{chunk_num:02d}.md"

    if not path.exists():
        print(f"⚠ Warning: {path} not found")
        return []

    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extract page sections
    # Pattern: ## Сторінка N followed by content until next ## Сторінка
    pages = []

    # Split by ## Сторінка markers
    page_splits = re.split(r'^##\s+Сторінка\s+(\d+)', content, flags=re.MULTILINE)

    # Skip the header (before first page)
    for i in range(1, len(page_splits), 2):
        if i + 1 >= len(page_splits):
            break

        page_num = int(page_splits[i])
        page_content = page_splits[i + 1]

        # Clean up the content
        page_content = page_content.strip()

        # Calculate stats
        char_count = len(page_content)
        word_count = len(page_content.split()) if page_content else 0

        pages.append({
            "page_number": page_num,
            "ukrainian_text": page_content,
            "char_count": char_count,
            "word_count": word_count
        })

    return pages

def parse_translation_md(chunk_num: int) -> List[Dict[str, Any]]:
    """Parse English translation from markdown"""
    path = REPO_ROOT / "book" / "translations" / "v1" / f"translation_chunk_{chunk_num:02d}.md"

    if not path.exists():
        print(f"⚠ Warning: {path} not found")
        return []

    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extract page sections
    # Pattern: ## Page N followed by content until next ## Page
    pages = []

    # Split by ## Page markers
    page_splits = re.split(r'^##\s+Page\s+(\d+)', content, flags=re.MULTILINE)

    # Skip the header (before first page)
    for i in range(1, len(page_splits), 2):
        if i + 1 >= len(page_splits):
            break

        page_num = int(page_splits[i])
        page_content = page_splits[i + 1]

        # Clean up the content
        page_content = page_content.strip()

        pages.append({
            "page_number": page_num,
            "english_text": page_content
        })

    return pages

def parse_uncertainty_md(chunk_num: int) -> List[Dict[str, Any]]:
    """Parse uncertainty notes from markdown"""
    path = REPO_ROOT / "book" / "translations" / "v1" / f"translation_chunk_{chunk_num:02d}_uncertainty.md"

    if not path.exists():
        return []

    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    # If file is empty or only has headers, return empty
    if len(content.strip()) < 50:
        return []

    uncertainties = []

    # Pattern: ## Page N ... **Original:** ... **Question:** ... **Current translation:**
    # Using a more flexible pattern to handle multiline content
    page_sections = re.split(r'## Page (\d+)', content)

    for i in range(1, len(page_sections), 2):
        if i + 1 >= len(page_sections):
            break

        page_num = int(page_sections[i])
        section_content = page_sections[i + 1]

        # Extract individual uncertainty entries within this page
        # Each entry has **Original:** **Question:** **Current translation:**
        entries = re.finditer(
            r'\*\*Original:\*\* ["\"](.+?)["\"]\s*\n\*\*Question:\*\* (.+?)\s*\n\*\*Current translation:\*\* ["\"](.+?)["\"]',
            section_content,
            re.DOTALL
        )

        for match in entries:
            uncertainties.append({
                "page_number": page_num,
                "original_text": match.group(1).strip(),
                "question": match.group(2).strip(),
                "current_translation": match.group(3).strip()
            })

    return uncertainties

SOURCE_DIR = "book/translations/v1"
EN_SOURCE = SOURCE_DIR + "/translation_chunk_{nn}.md"
UK_SOURCE = SOURCE_DIR + "/original_chunk_{nn}.md"

# A part or chapter marker on a line of its own: "**Part 1**", "## Part 2",
# "#### 1", "### 1", "**26**". The reader's feedback script counts the same
# markers in the rendered English text, so the two rules must stay in step.
MARKER_RE = re.compile(
    r"^(?:#{1,4}[ \t]*(?P<h>Part[ \t]+\d+|\d{1,2})|\*\*(?P<b>Part[ \t]+\d+|\d{1,2})\*\*)[ \t]*$"
)


def page_line_ranges(path: Path, header: str) -> Dict[int, List[int]]:
    """Map page number -> [first line, last line] (1-based) of its section in a source file.

    The range starts at the page's own header line and ends at the last
    non-blank line before the next page header.
    """
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    # Same prefix match as the page parsers above, so "## Page 364 (continued)"
    # and "## Page 263 - Part 3: …" count as headers for their page.
    header_re = re.compile(rf"^##\s+{header}\s+(\d+)")
    starts = [
        (i + 1, int(m.group(1)))
        for i, line in enumerate(lines)
        if (m := header_re.match(line))
    ]
    ranges: Dict[int, List[int]] = {}
    for idx, (start, page_num) in enumerate(starts):
        end = starts[idx + 1][0] - 1 if idx + 1 < len(starts) else len(lines)
        while end > start and not lines[end - 1].strip():
            end -= 1
        if page_num in ranges:  # a page split by a "(continued)" header
            ranges[page_num] = [ranges[page_num][0], end]
        else:
            ranges[page_num] = [start, end]
    return ranges


def chapter_labels() -> Dict[int, List[str]]:
    """Map page number -> chapter labels in effect on that page.

    The first label applies from the top of the page; each later one applies
    after the next part or chapter marker on the page. A label of "" means the
    position is not inside a known chapter (front matter, or a stretch whose
    chapter headings are missing from the markup).
    """
    markers = []  # (page, kind, value) in reading order
    page_start = set()  # indexes of markers that sit in a page header
    for chunk_num in range(1, 40):
        path = REPO_ROOT / EN_SOURCE.format(nn=f"{chunk_num:02d}")
        if not path.exists():
            continue
        page = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if m := re.match(r"^##\s+Page\s+(\d+)", line):
                if int(m.group(1)) == page:
                    # A repeated header ("## Page 371 (Section 1)" after
                    # "## Page 371"): the reader shows only the last block, so
                    # markers in the earlier one take effect from the top.
                    page_start.update(
                        i for i, mk in enumerate(markers) if mk[0] == page
                    )
                page = int(m.group(1))
                # Some chapters are marked only in the page header:
                # "## Page 371 (Section 1)". Those apply from the top of the page.
                if s := re.search(r"\(Section (\d+)\)", line):
                    page_start.add(len(markers))
                    markers.append((page, "chapter", int(s.group(1))))
                continue
            m = MARKER_RE.match(line)
            if m and page is not None:
                value = m.group("h") or m.group("b")
                if value.startswith("Part"):
                    markers.append((page, "part", int(value.split()[-1])))
                else:
                    markers.append((page, "chapter", int(value)))

    # Label after each marker, and whether that label carries on past the
    # marker's own page. A chapter heading followed by a jump in numbering
    # (e.g. 10 -> 26) means the headings in between are missing, so the
    # chapter is only known on the page where its heading appears.
    after = []
    part = None
    for i, (page, kind, value) in enumerate(markers):
        if kind == "part":
            part = value
            after.append((f"Part {part}", True))
            continue
        nxt = markers[i + 1] if i + 1 < len(markers) else None
        carries = nxt is None or nxt[1] == "part" or nxt[2] == value + 1
        prefix = f"Part {part}, " if part else ""
        after.append((f"{prefix}chapter {value}", carries))

    def carried(label: str) -> str:
        m = re.match(r"Part \d+", label)
        return m.group(0) if m else ""

    by_page: Dict[int, List[int]] = {}
    for i, (page, _kind, _value) in enumerate(markers):
        by_page.setdefault(page, []).append(i)

    labels: Dict[int, List[str]] = {}
    current = ""
    for page in range(1, 469):
        in_text = []  # markers the reader can see in the rendered text
        for i in by_page.get(page, []):
            if i in page_start:
                current = after[i][0]
            else:
                in_text.append(i)
        labels[page] = [current] + [after[i][0] for i in in_text]
        if page in by_page:
            label, carries = after[by_page[page][-1]]
            current = label if carries else carried(label)
    return labels


def build_complete_data() -> List[Dict[str, Any]]:
    """Build complete translation dataset"""
    chunks = []
    chapters = chapter_labels()

    for chunk_num in range(1, 40):  # 1-39
        print(f"Processing chunk {chunk_num:02d}...")

        # Get Ukrainian source (from markdown)
        ukrainian_pages = parse_ukrainian_md(chunk_num)

        # Get English translation
        english_pages = parse_translation_md(chunk_num)

        # Get uncertainties
        uncertainties = parse_uncertainty_md(chunk_num)

        # Merge data by page number
        page_map = {}

        # Add Ukrainian text
        for page in ukrainian_pages:
            page_num = page["page_number"]
            page_map[page_num] = {
                "page_number": page_num,
                "ukrainian_text": page["ukrainian_text"],
                "char_count": page["char_count"],
                "word_count": page["word_count"],
                "english_text": "",
                "uncertainties": []
            }

        # Add English text
        for page in english_pages:
            page_num = page["page_number"]
            if page_num in page_map:
                page_map[page_num]["english_text"] = page["english_text"]
            else:
                # Page exists in translation but not in source
                page_map[page_num] = {
                    "page_number": page_num,
                    "ukrainian_text": "",
                    "char_count": 0,
                    "word_count": 0,
                    "english_text": page["english_text"],
                    "uncertainties": []
                }

        # Add uncertainties
        for unc in uncertainties:
            page_num = unc["page_number"]
            if page_num in page_map:
                page_map[page_num]["uncertainties"].append({
                    "original": unc["original_text"],
                    "question": unc["question"],
                    "translation": unc["current_translation"]
                })

        # Where each page lives in the source files, and which chapter it is in
        # (used by the reader's feedback reports).
        nn = f"{chunk_num:02d}"
        en_lines = page_line_ranges(REPO_ROOT / EN_SOURCE.format(nn=nn), "Page")
        uk_lines = page_line_ranges(REPO_ROOT / UK_SOURCE.format(nn=nn), "Сторінка")
        for page_num, page in page_map.items():
            page["chunk_number"] = chunk_num
            page["source_lines"] = {
                "en": en_lines.get(page_num),
                "uk": uk_lines.get(page_num),
            }
            page["chapters"] = chapters.get(page_num, [""])

        # Calculate page range
        page_numbers = sorted(page_map.keys())
        start_page = page_numbers[0] if page_numbers else 0
        end_page = page_numbers[-1] if page_numbers else 0

        # Count uncertainties
        total_uncertainties = sum(len(page_map[pn]["uncertainties"]) for pn in page_numbers)

        chunks.append({
            "chunk_number": chunk_num,
            "page_range": f"{start_page}-{end_page}",
            "start_page": start_page,
            "end_page": end_page,
            "page_count": len(page_numbers),
            "uncertainty_count": total_uncertainties,
            "pages": [page_map[pn] for pn in page_numbers]
        })

    return chunks

def main():
    """Main entry point"""
    print("=" * 60)
    print("Building translation data for web UI...")
    print("=" * 60)

    chunks = build_complete_data()

    # Calculate statistics
    total_pages = sum(len(c['pages']) for c in chunks)
    total_uncertainties = sum(c['uncertainty_count'] for c in chunks)

    # Create output directory
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Write JSON
    output_data = {
        "book_title": "Танець недоумка / The Dance of the Fool",
        "author": "Ілларіон Павлюк / Illarion Pavlyuk",
        "total_chunks": len(chunks),
        "total_pages": 468,
        "actual_pages_with_content": total_pages,
        "total_uncertainties": total_uncertainties,
        "sources": {"en": EN_SOURCE, "uk": UK_SOURCE},
        "chunks": chunks
    }

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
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
