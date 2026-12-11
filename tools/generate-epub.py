#!/usr/bin/env python3
"""
Generate EPUB from English translation.

Usage:
    python3 scripts/generate-epub.py --output translation.epub
    python3 scripts/generate-epub.py --output translation.epub --include-uncertainties
"""

import argparse
from pathlib import Path

try:
    from ebooklib import epub
    EBOOKLIB_AVAILABLE = True
except ImportError:
    EBOOKLIB_AVAILABLE = False
    print("⚠ Warning: ebooklib not installed. Install with: pip install ebooklib")

import book_text
from book_text import Note, StreamBlock, inline_markup

REPO_ROOT = Path(__file__).parent.parent


def note_html(note: Note) -> str:
    """A translator's note as an XHTML box."""

    def field(label: str, text: str) -> str:
        return f"<p><strong>{label}:</strong> {inline_markup(text)}</p>"

    parts = [
        f"<p><strong>Translator's Note (page {note.page}):</strong></p>",
        field("Original", note.original),
        field("Question", note.question),
        field("Translation", note.translation),
    ]
    parts += [field(label, text) for label, text in note.extra]
    return '<div class="uncertainty-box">\n' + "\n".join(parts) + "\n</div>"


def block_html(block: StreamBlock, include_uncertainties: bool) -> str:
    """XHTML for one block of the reading stream, then its notes if wanted."""
    if block.kind == "break":
        html = '<p class="scene-break">* * *</p>'
    elif block.kind.startswith("h"):
        html = f"<{block.kind}>{inline_markup(block.text)}</{block.kind}>"
    else:
        html = f"<p>{inline_markup(block.text)}</p>"
    if include_uncertainties:
        html += "".join("\n" + note_html(note) for note in block.notes)
    return html


def generate_epub(output_path: Path, include_uncertainties: bool = False):
    """Generate EPUB from English translation."""
    if not EBOOKLIB_AVAILABLE:
        print("❌ Error: ebooklib is required for EPUB generation")
        print("   Install with: pip install ebooklib")
        return

    print(f"📖 Generating EPUB: {output_path}")
    print(f"   Include uncertainties: {include_uncertainties}")

    # Load translation data: continuous text, paragraphs joined across page seams
    print("   Loading translation...")
    stream = book_text.reading_stream(book_text.load_pages())
    chunk_numbers = sorted({block.chunk for block in stream})
    note_count = sum(len(block.notes) for block in stream)
    print(f"   Loaded {len(stream)} blocks from {len(chunk_numbers)} chunks, {note_count} notes")

    # Create EPUB book
    book = epub.EpubBook()

    # Metadata
    book.set_identifier('dance-of-the-fool-translation')
    book.set_title('The Dance of the Fool')
    book.add_author('Illarion Pavliuk')
    book.set_language('en')

    # Add description
    if include_uncertainties:
        description = 'English translation of "Танець недоумка" by Ілларіон Павлюк, including translator notes and uncertainties.'
    else:
        description = 'English translation of "Танець недоумка" by Ілларіон Павлюк.'

    book.add_metadata('DC', 'description', description)

    # CSS for styling - font stack with Cyrillic support
    style = '''
    @namespace epub "http://www.idpf.org/2007/ops";

    body {
        font-family: "DejaVu Serif", "Liberation Serif", Georgia, "Times New Roman", serif;
        font-size: 1em;
        line-height: 1.6;
        margin: 1em;
        page-break-before: always;
    }

    h1 {
        font-size: 2em;
        margin-top: 1em;
        margin-bottom: 0.5em;
        text-align: center;
    }

    h2 {
        font-size: 1.5em;
        margin-top: 1em;
        margin-bottom: 0.5em;
        color: #2563EB;
    }

    h3 {
        font-size: 1.2em;
        margin-top: 0.8em;
        margin-bottom: 0.4em;
        color: #4B5563;
    }

    h4 {
        font-size: 1.1em;
        margin-top: 0.6em;
        margin-bottom: 0.3em;
    }

    p {
        margin-bottom: 1em;
        text-align: justify;
    }

    .uncertainty-box {
        background-color: #FEF3C7;
        border-left: 4px solid #F59E0B;
        padding: 1em;
        margin: 1em 0;
        font-size: 0.9em;
    }

    .uncertainty-box strong {
        color: #92400E;
    }

    .scene-break {
        text-align: center;
        letter-spacing: 0.5em;
    }

    .page-break {
        page-break-after: always;
    }

    .chunk-header {
        margin-top: 2em;
        border-bottom: 2px solid #2563EB;
        padding-bottom: 0.3em;
    }
    '''

    nav_css = epub.EpubItem(
        uid="style_nav",
        file_name="style/nav.css",
        media_type="text/css",
        content=style
    )
    book.add_item(nav_css)

    # Add cover image from webui
    cover_path = REPO_ROOT / "webui" / "public" / "book-cover.png"
    has_cover = False
    if cover_path.exists():
        with open(cover_path, 'rb') as f:
            cover_content = f.read()
        # Add cover image as a regular item for use in title page
        cover_image = epub.EpubImage(
            uid="cover_image",
            file_name="images/cover.png",
            media_type="image/png",
            content=cover_content
        )
        book.add_item(cover_image)
        has_cover = True

    # Create title page
    title_page = epub.EpubHtml(
        title='Title Page',
        file_name='title.xhtml',
        lang='en'
    )

    # Include cover image in title page if it exists
    cover_img_html = ''
    if has_cover:
        cover_img_html = '<img src="images/cover.png" alt="Book Cover" style="max-width: 80%; height: auto; margin-bottom: 2em;"/>'

    title_content = f'''
    <html>
    <head>
        <title>The Dance of the Fool</title>
        <link href="style/nav.css" rel="stylesheet" type="text/css"/>
    </head>
    <body>
        <div style="text-align: center; margin-top: 3em;">
            {cover_img_html}
            <h1>The Dance of the Fool</h1>
            <h1 style="font-style: italic;">Танець недоумка</h1>
            <p style="margin-top: 2em; font-size: 1.2em;">by</p>
            <p style="font-size: 1.5em;">Illarion Pavliuk</p>
            <p style="font-size: 1.2em; font-style: italic;">Ілларіон Павлюк</p>
            <p style="margin-top: 3em; color: #666;">English Translation</p>
            {'<p style="font-size: 0.9em; color: #666;">(with translator notes)</p>' if include_uncertainties else ''}
        </div>
    </body>
    </html>
    '''
    title_page.content = title_content
    book.add_item(title_page)

    # Track all chapters for spine and TOC
    all_chapters = [title_page]
    toc = []

    # Group into larger chapters (every 7 chunks). A paragraph that crosses a
    # chunk boundary belongs to the chunk it starts in.
    chapter_size = 7
    groups = [chunk_numbers[i:i + chapter_size] for i in range(0, len(chunk_numbers), chapter_size)]

    for chapter_num, group in enumerate(groups, start=1):
        print(f"   Creating chapter {chapter_num} (chunks {group[0]:02d}-{group[-1]:02d})...")

        # Create chapter
        chapter = epub.EpubHtml(
            title=f'Chapter {chapter_num}',
            file_name=f'chapter_{chapter_num:02d}.xhtml',
            lang='en'
        )

        all_content = [
            block_html(block, include_uncertainties) for block in stream if block.chunk in group
        ]

        # Build the complete HTML
        body_content = '\n'.join(all_content)
        chapter_html = f'''<html xmlns="http://www.w3.org/1999/xhtml">
<head>
<title>Chapter {chapter_num}</title>
<link href="style/nav.css" rel="stylesheet" type="text/css"/>
</head>
<body>
{body_content}
</body>
</html>'''

        chapter.content = chapter_html
        print(f"      Chapter has {len(all_content)} content sections, {len(body_content)} chars")
        book.add_item(chapter)
        all_chapters.append(chapter)

        # Add to TOC
        toc.append(epub.Link(f'chapter_{chapter_num:02d}.xhtml', f'Chapter {chapter_num}', f'chapter{chapter_num}'))

    # Define TOC
    book.toc = tuple(toc)

    # Add NCX and Nav files
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    # Define spine (reading order)
    book.spine = all_chapters

    # Build EPUB
    print("   Building EPUB...")
    epub.write_epub(str(output_path), book)

    print(f"✓ EPUB generated: {output_path}")
    print(f"  File size: {output_path.stat().st_size / 1024 / 1024:.2f} MB")


def main():
    parser = argparse.ArgumentParser(
        description='Generate EPUB from English translation'
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=REPO_ROOT / 'translation_english.epub',
        help='Output EPUB file path'
    )
    parser.add_argument(
        '--include-uncertainties',
        action='store_true',
        help='Include translator notes/uncertainties in the EPUB'
    )

    args = parser.parse_args()

    generate_epub(args.output, args.include_uncertainties)


if __name__ == '__main__':
    main()
