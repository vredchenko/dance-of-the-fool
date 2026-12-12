#!/usr/bin/env python3
"""Check the translation's structure against the markup convention and the source.

Reads book/translations/v1/translation_chunk_*.md and the source EPUB, and fails
(exit 1) unless:

- every heading line is one the convention allows (tools/README.md);
- page markers are unique and in order;
- no known production leftovers remain;
- there are exactly four parts, numbered 1-4;
- each part's chapters run 1..n with no gaps, and n matches the source EPUB.

Usage:
    python3 tools/check-structure.py          # summary
    python3 tools/check-structure.py --toc    # every chapter with its page
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import zipfile
from collections import OrderedDict

from book_markup import (
    ANNOTATION,
    CHAPTER,
    CHUNK_COUNT,
    DISCLAIMER,
    FILE_HEADER,
    PAGE,
    PART,
    SOURCE_EPUB,
    TITLE,
    chunk_path,
    iter_headings,
)

LEFTOVERS = [
    (re.compile(r"^\*\*\d{1,2}\*\*$"), "chapter number in bold"),
    (re.compile(r"^(\*\*\*|---|\* \* \*)$"), "section break (the source has none)"),
    (re.compile(r"Cover page - no text"), "cover placeholder"),
    (re.compile(r"End of Chunk"), "end-of-chunk line"),
]


def source_chapter_counts() -> OrderedDict[int, int]:
    """Chapters per part in the source EPUB (headings and bare-number paragraphs)."""
    counts: OrderedDict[int, int] = OrderedDict()
    part = 0
    with zipfile.ZipFile(SOURCE_EPUB) as z:
        for name in sorted(n for n in z.namelist() if re.match(r"index_split_\d+\.xhtml$", n)):
            doc = z.read(name).decode("utf-8")
            for m in re.finditer(r"<(h1|h5|p)\b[^>]*>(.*?)</\1>", doc, re.DOTALL):
                text = " ".join(html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).split())
                if m.group(1) == "h1":
                    pm = re.fullmatch(r"Частина (\d+)", text)
                    part = int(pm.group(1)) if pm else 0
                    if part:
                        counts[part] = 0
                elif part and re.fullmatch(r"\d{1,2}", text):
                    counts[part] = max(counts[part], int(text))
    return counts


def check_lines() -> list[str]:
    errors = []
    last_page = 0
    allowed = (PAGE, PART, CHAPTER)
    fixed = {ANNOTATION, TITLE, DISCLAIMER}
    for chunk in range(1, CHUNK_COUNT + 1):
        path = chunk_path(chunk)
        lines = path.read_text(encoding="utf-8").split("\n")
        where = lambda n, p=path: f"{p.name}:{n}"
        header = FILE_HEADER.match(lines[0])
        if not header or int(header.group(3)) != chunk:
            errors.append(f"{where(1)}: file header should read "
                          f"'# Translation: Pages A-B (Chunk {chunk:02d}/39)'")
        for n, line in enumerate(lines[1:], 2):
            if m := PAGE.match(line):
                page = int(m.group(1))
                if page <= last_page:
                    errors.append(f"{where(n)}: page {page} after page {last_page}")
                last_page = page
            elif line.startswith("#") and line not in fixed and not any(p.match(line) for p in allowed):
                errors.append(f"{where(n)}: heading outside the convention: {line[:60]!r}")
            for pattern, label in LEFTOVERS:
                if pattern.search(line):
                    errors.append(f"{where(n)}: {label}: {line[:60]!r}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--toc", action="store_true", help="list every chapter with its page")
    args = parser.parse_args()

    errors = check_lines()
    headings = list(iter_headings())
    parts = [h for h in headings if h.kind == "part"]
    expected = source_chapter_counts()

    if [p.number for p in parts] != [1, 2, 3, 4]:
        errors.append(f"expected parts 1-4 in order, found {[p.number for p in parts]}")
    for p in parts:
        chapters = [h.number for h in headings if h.kind == "chapter" and h.part == p.number]
        want = list(range(1, expected.get(p.number, 0) + 1))
        if chapters != want:
            missing = sorted(set(want) - set(chapters))
            extra = [c for c in chapters if c not in want]
            errors.append(f"Part {p.number}: chapters {chapters[:3]}...{chapters[-3:]} "
                          f"(source has {len(want)}; missing {missing}, unexpected {extra})")
        print(f"Part {p.number}: {p.title}  ·  {len(chapters)} chapters  ·  from page {p.page}")
        if args.toc:
            for h in headings:
                if h.kind == "chapter" and h.part == p.number:
                    print(f"    {h.number:>2}  p. {h.page:<4} {chunk_path(h.chunk).name}:{h.line}")
    stray = [h for h in headings if h.kind == "chapter" and h.part == 0]
    if stray:
        errors.append(f"{len(stray)} chapter heading(s) before Part 1")

    total = sum(1 for h in headings if h.kind == "chapter")
    print(f"{len(parts)} parts, {total} chapters (source: {len(expected)} parts, "
          f"{sum(expected.values())} chapters)")
    if errors:
        print(f"\n{len(errors)} problem(s):", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1
    print("Structure OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
