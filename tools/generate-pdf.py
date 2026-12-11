#!/usr/bin/env python3
"""
Generate PDF from English translation.

Usage:
    python3 scripts/generate-pdf.py --output translation.pdf
    python3 scripts/generate-pdf.py --output translation.pdf --include-uncertainties
"""

import argparse
from pathlib import Path
from typing import List

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, PageBreak,
        Table, TableStyle, KeepTogether, Image
    )
    from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("⚠ Warning: reportlab not installed. Install with: pip install reportlab")

import book_text
from book_text import Note, StreamBlock, inline_markup

REPO_ROOT = Path(__file__).parent.parent


def note_markup(note: Note) -> str:
    """A translator's note as ReportLab paragraph markup."""

    def field(label: str, text: str) -> str:
        return f"<b>{label}:</b> {inline_markup(text, bold='b', italic='i')}"

    lines = [
        f"<b>Translator's Note (page {note.page}):</b>",
        field("Original", note.original),
        field("Question", note.question),
        field("Translation", note.translation),
    ]
    lines += [field(label, text) for label, text in note.extra]
    return "<br/>".join(lines)


def block_flowables(block: StreamBlock, styles, include_uncertainties: bool) -> List:
    """Flowables for one block of the reading stream, then its notes if wanted."""
    flowables: List = []
    if block.kind == "break":
        flowables.append(Paragraph("* * *", styles["SceneBreak"]))
    elif block.kind.startswith("h"):
        level = int(block.kind[1])
        text = inline_markup(block.text, bold="b", italic="i")
        flowables.append(Paragraph(text, styles[f"Heading{level}"]))
    else:
        text = inline_markup(block.text, bold="b", italic="i")
        flowables.append(Paragraph(text, styles["BookBody"]))
    flowables.append(Spacer(1, 0.1 * inch))

    if include_uncertainties:
        for note in block.notes:
            flowables.append(Paragraph(note_markup(note), styles["UncertaintyNote"]))
            flowables.append(Spacer(1, 0.1 * inch))
    return flowables


def register_unicode_fonts():
    """Register TrueType fonts with Unicode (Cyrillic) support."""
    try:
        # Register DejaVu Serif fonts (excellent Unicode support including Cyrillic)
        pdfmetrics.registerFont(TTFont('DejaVuSerif', '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'))
        pdfmetrics.registerFont(TTFont('DejaVuSerif-Bold', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'))

        # Register DejaVu Sans for headers
        pdfmetrics.registerFont(TTFont('DejaVuSans', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
        pdfmetrics.registerFont(TTFont('DejaVuSans-Bold', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))

        print("   ✓ Registered Unicode fonts (DejaVu) with Cyrillic support")
        return True
    except Exception as e:
        print(f"   ⚠ Warning: Could not register Unicode fonts: {e}")
        print("   Ukrainian characters may not display correctly")
        return False


def generate_pdf(output_path: Path, include_uncertainties: bool = False):
    """Generate PDF from English translation."""
    if not REPORTLAB_AVAILABLE:
        print("❌ Error: reportlab is required for PDF generation")
        print("   Install with: pip install reportlab")
        return

    print(f"📄 Generating PDF: {output_path}")
    print(f"   Include uncertainties: {include_uncertainties}")

    # Register Unicode fonts
    register_unicode_fonts()

    # Load translation data: continuous text, paragraphs joined across page seams
    print("   Loading translation...")
    stream = book_text.reading_stream(book_text.load_pages())
    chunk_numbers = sorted({block.chunk for block in stream})
    note_count = sum(len(block.notes) for block in stream)
    print(f"   Loaded {len(stream)} blocks from {len(chunk_numbers)} chunks, {note_count} notes")

    # Create PDF
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.75*inch,
        leftMargin=0.75*inch,
        topMargin=1*inch,
        bottomMargin=0.75*inch,
        title="The Dance of the Fool",
        author="Illarion Pavliuk",
    )

    # Styles
    styles = getSampleStyleSheet()

    # Custom styles with Unicode font support
    styles.add(ParagraphStyle(
        name='BookTitle',
        parent=styles['Heading1'],
        fontName='DejaVuSans-Bold',
        fontSize=24,
        alignment=TA_CENTER,
        spaceAfter=12
    ))

    styles.add(ParagraphStyle(
        name='BookSubtitle',
        parent=styles['Normal'],
        fontName='DejaVuSans',
        fontSize=14,
        alignment=TA_CENTER,
        spaceAfter=24,
        textColor=colors.grey
    ))

    styles.add(ParagraphStyle(
        name='ChunkHeader',
        parent=styles['Heading2'],
        fontName='DejaVuSans-Bold',
        fontSize=16,
        spaceAfter=12,
        textColor=colors.HexColor('#2563EB')
    ))

    styles.add(ParagraphStyle(
        name='PageHeader',
        parent=styles['Heading3'],
        fontName='DejaVuSans-Bold',
        fontSize=12,
        spaceAfter=8,
        textColor=colors.HexColor('#4B5563')
    ))

    styles.add(ParagraphStyle(
        name='BookBody',
        parent=styles['Normal'],
        fontName='DejaVuSerif',
        fontSize=11,
        alignment=TA_JUSTIFY,
        spaceAfter=8
    ))

    styles.add(ParagraphStyle(
        name='SceneBreak',
        parent=styles['Normal'],
        fontName='DejaVuSerif',
        fontSize=11,
        alignment=TA_CENTER,
        spaceBefore=6,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name='UncertaintyNote',
        parent=styles['Normal'],
        fontName='DejaVuSerif',
        fontSize=9,
        leftIndent=20,
        rightIndent=20,
        spaceAfter=8,
        textColor=colors.HexColor('#92400E'),
        backColor=colors.HexColor('#FEF3C7')
    ))

    # Build document
    story = []

    # Title page with cover image
    # Add cover image from first page of original PDF
    cover_path = REPO_ROOT / "webui" / "public" / "book-cover.png"
    if cover_path.exists():
        # Size the image to fit nicely on the page (about 4 inches wide)
        img = Image(str(cover_path), width=4*inch, height=4*inch, kind='proportional')
        story.append(Spacer(1, 0.5*inch))
        story.append(img)
        story.append(Spacer(1, 0.5*inch))
    else:
        story.append(Spacer(1, 2*inch))

    story.append(Paragraph("The Dance of the Fool", styles['BookTitle']))
    story.append(Paragraph("Танець недоумка", styles['BookTitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("by Illarion Pavliuk", styles['BookSubtitle']))
    story.append(Paragraph("Ілларіон Павлюк", styles['BookSubtitle']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("English Translation", styles['BookSubtitle']))
    if include_uncertainties:
        story.append(Paragraph("(with translator notes)", styles['BookSubtitle']))
    story.append(PageBreak())

    # Group into larger chapters (every 7 chunks, same as EPUB). A paragraph that
    # crosses a chunk boundary belongs to the chunk it starts in.
    chapter_size = 7
    groups = [chunk_numbers[i:i + chapter_size] for i in range(0, len(chunk_numbers), chapter_size)]

    for chapter_num, group in enumerate(groups, start=1):
        print(f"   Creating chapter {chapter_num} (chunks {group[0]:02d}-{group[-1]:02d})...")
        for block in stream:
            if block.chunk in group:
                story.extend(block_flowables(block, styles, include_uncertainties))

        # Page break between chapters (but not after the last one)
        if chapter_num < len(groups):
            story.append(PageBreak())

    # Build PDF
    print("   Building PDF...")
    doc.build(story)
    print(f"✓ PDF generated: {output_path}")
    print(f"  File size: {output_path.stat().st_size / 1024 / 1024:.2f} MB")


def main():
    parser = argparse.ArgumentParser(
        description='Generate PDF from English translation'
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=REPO_ROOT / 'translation_english.pdf',
        help='Output PDF file path'
    )
    parser.add_argument(
        '--include-uncertainties',
        action='store_true',
        help='Include translator notes/uncertainties in the PDF'
    )

    args = parser.parse_args()

    generate_pdf(args.output, args.include_uncertainties)


if __name__ == '__main__':
    main()
