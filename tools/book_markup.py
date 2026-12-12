"""The markup convention of the translation files, in one place.

The rules are written up in tools/README.md ("Markup convention"). The builds and
tools/check-structure.py read the chunk files through these patterns, so a change
here is a change to the convention. Standard library only.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TRANSLATION_DIR = REPO_ROOT / "book" / "translations" / "v1"
SOURCE_EPUB = REPO_ROOT / "book" / "originals" / "pavlyuk_tanets_nedoumka_e27087_470337.epub"
CHUNK_COUNT = 39

FILE_HEADER = re.compile(r"^# Translation: Pages (\d+)-(\d+) \(Chunk (\d\d)/39\)$")
PAGE = re.compile(r"^## Page (\d+)$")
PART = re.compile(r"^# Part (\d+): (.+)$")
CHAPTER = re.compile(r"^### (\d+)$")
ANNOTATION = "# Annotation"
TITLE = "# The Dance of the Fool"
DISCLAIMER = "# DISCLAIMER"


def chunk_path(chunk: int) -> Path:
    return TRANSLATION_DIR / f"translation_chunk_{chunk:02d}.md"


@dataclass
class Heading:
    kind: str  # "part" or "chapter"
    number: int
    title: str  # part title; "" for chapters
    part: int
    chunk: int
    page: int
    line: int


def iter_headings() -> Iterator[Heading]:
    """Every part and chapter heading in reading order, with where it sits."""
    part = 0
    for chunk in range(1, CHUNK_COUNT + 1):
        page = 0
        lines = chunk_path(chunk).read_text(encoding="utf-8").split("\n")
        for lineno, line in enumerate(lines, 1):
            if m := PAGE.match(line):
                page = int(m.group(1))
            elif m := PART.match(line):
                part = int(m.group(1))
                yield Heading("part", part, m.group(2), part, chunk, page, lineno)
            elif m := CHAPTER.match(line):
                yield Heading("chapter", int(m.group(1)), "", part, chunk, page, lineno)
