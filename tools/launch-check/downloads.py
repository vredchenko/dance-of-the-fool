#!/usr/bin/env python3
"""Launch check for the downloadable books. See docs/LAUNCH_CHECK.md.

    uv run --extra pdf-tools python tools/launch-check/downloads.py [--tag latest|vX.Y.Z]
        [--dir DIR] [--epubcheck PATH/TO/epubcheck.jar] [--out DIR]

Fetches the four release files (or reads them from --dir), then checks:
EPUB: zip layout, EPUBCheck (when given the jar), metadata, declared cover,
contents, compression, size against the Send to Kindle limit, well-formed XHTML.
PDF: opens, metadata, bookmarks, page size, embedded fonts.
Both: leftover working text such as "End of Chunk".
Writes downloads-report.md to --out and exits 1 if anything FAILs.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import subprocess
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

REPO = "vredchenko/dance-of-the-fool"
FILES = [
    "dance-of-the-fool.epub",
    "dance-of-the-fool-annotated.epub",
    "dance-of-the-fool.pdf",
    "dance-of-the-fool-annotated.pdf",
]
# Send to Kindle accepts documents up to 50 MB by e-mail (200 MB in the app).
KINDLE_EMAIL_LIMIT = 50 * 1024 * 1024
# Working text that should never reach a reader.
SCAFFOLDING = {
    "cover placeholder": re.compile(r"\(Cover page - no text\)"),
    "End of Chunk": re.compile(r"End of Chunk \d+"),
    "page continuation marker": re.compile(r"Page \d+ \(continued\)"),
}
BASE14 = ("Helvetica", "Times", "Courier", "Symbol", "ZapfDingbats")
NS = {
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "c": "urn:oasis:names:tc:opendocument:xmlns:container",
    "x": "http://www.w3.org/1999/xhtml",
}

results: list[tuple[str, str, str, str]] = []


def record(area: str, check: str, status: str, detail: str = "") -> None:
    results.append((status, area, check, detail))
    print(f"{status:<4} {area} · {check}" + (f" · {detail}" if detail else ""))


def mb(n: int) -> str:
    return f"{n / 1024 / 1024:.2f} MB"


def fetch(tag: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    prefix = "latest/download" if tag == "latest" else f"download/{tag}"
    for name in FILES:
        url = f"https://github.com/{REPO}/releases/{prefix}/{name}"
        print(f"fetching {url}")
        with urllib.request.urlopen(url, timeout=120) as r:
            (dest / name).write_bytes(r.read())


def scaffolding_hits(text: str) -> list[str]:
    return [
        f"{label} ×{len(p.findall(text))}"
        for label, p in SCAFFOLDING.items()
        if p.search(text)
    ]


def check_epub(path: Path, epubcheck: Path | None) -> None:
    area = path.name
    size = path.stat().st_size
    if size > KINDLE_EMAIL_LIMIT:
        record(
            area, "size", "FAIL", f"{mb(size)} is over the Send to Kindle e-mail limit"
        )
    else:
        record(area, "size", "PASS", mb(size))

    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        record(area, "opens as EPUB", "FAIL", str(e))
        return
    first = z.infolist()[0]
    if (
        first.filename != "mimetype"
        or z.read("mimetype") != b"application/epub+zip"
        or first.compress_type
    ):
        record(
            area,
            "zip layout",
            "FAIL",
            "the first entry must be an uncompressed 'mimetype'",
        )
    stored = [
        i.filename
        for i in z.infolist()[1:]
        if i.compress_type == zipfile.ZIP_STORED and i.file_size > 10_000
    ]
    if stored:
        record(
            area,
            "compression",
            "WARN",
            f"{len(stored)} large entries stored uncompressed, e.g. {stored[0]}",
        )

    if epubcheck:
        out = subprocess.run(
            ["java", "-jar", str(epubcheck), str(path)], capture_output=True, text=True
        )
        summary = re.search(
            r"Messages: (\d+) fatals? / (\d+) errors? / (\d+) warnings?",
            out.stdout + out.stderr,
        )
        if not summary:
            record(
                area,
                "EPUBCheck",
                "FAIL",
                "could not run: " + (out.stderr.strip().splitlines() or ["?"])[-1],
            )
        else:
            fatals, errors, warnings = map(int, summary.groups())
            status = "FAIL" if fatals or errors else "WARN" if warnings else "PASS"
            record(area, "EPUBCheck", status, summary.group(0))
    else:
        record(area, "EPUBCheck", "SKIP", "pass --epubcheck path/to/epubcheck.jar")

    container = ET.fromstring(z.read("META-INF/container.xml"))
    opf_path = container.find(".//c:rootfile", NS).get("full-path")
    opf = ET.fromstring(z.read(opf_path))
    opf_dir = posixpath.dirname(opf_path)
    meta = {
        k: (opf.findtext(f".//dc:{k}", namespaces=NS) or "").strip()
        for k in ("title", "creator", "language")
    }
    missing = [k for k, v in meta.items() if not v]
    if missing:
        record(area, "metadata", "FAIL", f"missing {', '.join(missing)}")
    else:
        record(
            area,
            "metadata",
            "PASS",
            f"{meta['title']} · {meta['creator']} · {meta['language']}",
        )

    items = opf.findall(".//opf:manifest/opf:item", NS)
    cover3 = any("cover-image" in (i.get("properties") or "").split() for i in items)
    cover2 = any(m.get("name") == "cover" for m in opf.findall(".//opf:meta", NS))
    if cover3 and cover2:
        record(area, "cover declared", "PASS")
    elif cover3 or cover2:
        record(
            area,
            "cover declared",
            "WARN",
            "declared for EPUB " + ("3 only" if cover3 else "2 only"),
        )
    else:
        record(
            area,
            "cover declared",
            "FAIL",
            "no cover-image; library views in Apple Books and Kindle show no cover",
        )

    nav_item = next(
        (i for i in items if "nav" in (i.get("properties") or "").split()), None
    )
    if nav_item is None:
        record(area, "contents", "FAIL", "no EPUB 3 navigation document")
    else:
        nav = ET.fromstring(z.read(posixpath.join(opf_dir, nav_item.get("href"))))
        toc = next(
            (
                n
                for n in nav.iter(f"{{{NS['x']}}}nav")
                if "toc" in (n.get("{http://www.idpf.org/2007/ops}type") or "")
            ),
            None,
        )
        labels = [
            "".join(a.itertext()).strip()
            for a in (toc.iter(f"{{{NS['x']}}}a") if toc is not None else [])
        ]
        if not labels:
            record(area, "contents", "FAIL", "the table of contents is empty")
        elif all(re.fullmatch(r"Chapter \d+", label) for label in labels):
            record(
                area,
                "contents",
                "WARN",
                f"{len(labels)} entries, all named 'Chapter N' (file splits, not the book's parts and chapters)",
            )
        else:
            record(
                area,
                "contents",
                "PASS",
                f"{len(labels)} entries: {', '.join(labels[:4])}{', …' if len(labels) > 4 else ''}",
            )

    text, broken = [], []
    for info in z.infolist():
        if info.filename.endswith((".xhtml", ".html", ".htm")):
            raw = z.read(info)
            try:
                ET.fromstring(raw)
            except ET.ParseError as e:
                broken.append(f"{info.filename}: {e}")
            text.append(raw.decode("utf-8", "replace"))
    if broken:
        record(area, "well-formed XHTML", "FAIL", "; ".join(broken[:3]))
    else:
        record(area, "well-formed XHTML", "PASS")
    hits = scaffolding_hits("\n".join(text))
    record(area, "no working text", "WARN" if hits else "PASS", ", ".join(hits))


def check_pdf(path: Path) -> None:
    area = path.name
    try:
        import pymupdf
    except ImportError:
        record(area, "checks", "SKIP", "needs PyMuPDF: uv run --extra pdf-tools ...")
        return
    try:
        doc = pymupdf.open(path)
    except Exception as e:  # noqa: BLE001 - any failure to open is the finding
        record(area, "opens", "FAIL", str(e))
        return
    if doc.needs_pass:
        record(area, "opens", "FAIL", "password protected")
        return
    w, h = doc[0].rect.width, doc[0].rect.height
    record(
        area,
        "opens",
        "PASS",
        f"{doc.page_count} pages, {w / 72 * 25.4:.0f}×{h / 72 * 25.4:.0f} mm, {mb(path.stat().st_size)}",
    )

    title, author = (doc.metadata or {}).get("title", ""), (doc.metadata or {}).get(
        "author", ""
    )
    if not title or title.startswith("(") or not author or author.startswith("("):
        record(
            area,
            "metadata",
            "WARN",
            f"title '{title}', author '{author}'; phone readers show this or the file name",
        )
    else:
        record(area, "metadata", "PASS", f"{title} · {author}")

    toc = doc.get_toc()
    record(
        area,
        "bookmarks",
        "PASS" if toc else "WARN",
        f"{len(toc)} entries" if toc else "none; no chapter navigation in readers",
    )

    unembedded = set()
    text = []
    for page in doc:
        for font in page.get_fonts():
            name = font[3].split("+")[-1]
            if font[1] in ("n/a", "") and not name.startswith(BASE14):
                unembedded.add(name)
        text.append(page.get_text())
    if unembedded:
        record(area, "fonts embedded", "FAIL", ", ".join(sorted(unembedded)))
    else:
        record(area, "fonts embedded", "PASS")
    hits = scaffolding_hits("\n".join(text))
    record(area, "no working text", "WARN" if hits else "PASS", ", ".join(hits))


def report(source: str) -> str:
    count = {
        s: sum(1 for r in results if r[0] == s)
        for s in ("FAIL", "WARN", "PASS", "SKIP")
    }
    rows = [f"| {s} | {a} | {c} | {d.replace('|', '/')} |" for s, a, c, d in results]
    return "\n".join(
        [
            "# Launch check: downloads",
            "",
            f"Source: {source}  ",
            f"Run: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
            "",
            f"**{count['FAIL']} fail · {count['WARN']} warn · {count['PASS']} pass · {count['SKIP']} skipped**",
            "",
            "| | File | Check | Detail |",
            "|---|---|---|---|",
            *rows,
            "",
        ]
    )


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--tag", default="latest", help="release tag to fetch (default: latest)"
    )
    parser.add_argument(
        "--dir", type=Path, help="check files in this folder instead of fetching"
    )
    parser.add_argument("--epubcheck", type=Path, help="path to epubcheck.jar")
    parser.add_argument("--out", type=Path, default=repo_root / "dist" / "launch-check")
    args = parser.parse_args()

    folder = args.dir or args.out / "files"
    if not args.dir:
        fetch(args.tag, folder)
    source = str(args.dir) if args.dir else f"release {args.tag} of {REPO}"
    for name in FILES:
        path = folder / name
        if not path.exists():
            record(name, "present", "FAIL", f"not found in {folder}")
        elif name.endswith(".epub"):
            check_epub(path, args.epubcheck)
        else:
            check_pdf(path)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "downloads-report.md").write_text(report(source), encoding="utf-8")
    print(f"\nReport: {args.out / 'downloads-report.md'}")
    return 1 if any(r[0] == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
