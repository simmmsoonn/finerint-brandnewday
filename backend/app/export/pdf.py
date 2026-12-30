"""PDF export with reportlab, built in memory."""
from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.platypus import Table as PdfTable
from reportlab.platypus import TableStyle

from .content import Content, Table, short

_CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]+")
_CHINESE = "MSung-Light"
pdfmetrics.registerFont(UnicodeCIDFont(_CHINESE))
_INK, _LINE, _RED = colors.HexColor("#1f2933"), colors.HexColor("#c5ced6"), colors.HexColor("#b42318")
_PLAIN = str.maketrans({"\u2011": "-", "\u2010": "-", "\u2212": "-", "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200b": ""})


def _words(text: str) -> str:
    """Safe markup, with Chinese in a font that has it."""
    text = escape("".join(character for character in text.translate(_PLAIN) if character == "\n" or character.isprintable()))
    return _CJK.sub(lambda match: f'<font name="{_CHINESE}">{match.group(0)}</font>', text).replace("\n", "<br/>")


def make_pdf(content: Content) -> bytes:
    base = getSampleStyleSheet()["Normal"]
    style = lambda name, **rest: ParagraphStyle(name, parent=base, textColor=_INK, **rest)  # noqa: E731
    body, small, cell = style("body", fontSize=9.5, leading=13.5, spaceAfter=1), style("small", fontSize=7.5, leading=10, spaceAfter=6), style("cell", fontSize=7.5, leading=9.5, wordWrap="CJK")
    small.textColor = colors.HexColor("#5b6770")
    head = style("head", fontSize=7.5, leading=9.5, fontName="Helvetica-Bold")
    title, heading, caption = style("title", fontSize=19, leading=24, fontName="Helvetica-Bold"), style("heading", fontSize=13, leading=17, fontName="Helvetica-Bold", spaceBefore=12, spaceAfter=6, keepWithNext=1), style("caption", fontSize=9, leading=12, fontName="Helvetica-Bold", spaceBefore=6, spaceAfter=3, keepWithNext=1)
    width, page_height = A4[0] - 36 * mm - 12, A4[1] - 36 * mm - 12  # The frame's own padding

    def table(source: Table) -> PdfTable:
        total = sum(source.widths)
        rows = [[Paragraph(_words(text), head) for text in source.heading]] + [[Paragraph(_words(short(text, 1800)), cell) for text in row] for row in source.rows]
        made = PdfTable(rows, colWidths=[width * part / total for part in source.widths], repeatRows=1, splitInRow=0)
        made.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, _LINE), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f5")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                                  ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        # A row moves to the next page whole. Only one that is taller than a page has to be split.
        made.wrap(width, page_height)
        made.splitInRow = int(max(made._rowHeights[1:], default=0) + made._rowHeights[0] > page_height)
        return made

    story = [Paragraph(_words(content.company), title), Paragraph(_words(content.title), body), Spacer(1, 6), Paragraph(_words(f"Draft verdict: {content.verdict}"), heading), *(Paragraph(f"<b>{_words(name)}:</b> {_words(value)}", body) for name, value in content.facts)]
    for block in content.blocks:
        story.append(Paragraph(_words(block.title), heading))
        for text, note in block.paragraphs:
            story.append(Paragraph(_words(text), body))
            story.append(Paragraph(_words(note), small) if note else Spacer(1, 4))
        for name, source in block.tables:
            if name:
                story.append(Paragraph(_words(name), caption))
            if source.rows:
                story += [table(source), Spacer(1, 6)]
            else:
                story.append(Paragraph("Nothing to show.", small))

    def decorate(canvas, document) -> None:
        canvas.saveState()
        if content.mark:
            canvas.setFillColor(_RED)
            canvas.setFont("Helvetica-Bold", 10)
            canvas.drawCentredString(A4[0] / 2, A4[1] - 11 * mm, content.mark)
            canvas.setFillAlpha(0.07)
            canvas.setFont("Helvetica-Bold", 96)
            canvas.translate(A4[0] / 2, A4[1] / 2)
            canvas.rotate(52)
            canvas.drawCentredString(0, -30, "DRAFT")
        canvas.restoreState()
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#5b6770"))
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(18 * mm, 10 * mm, content.footer)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title=f"{content.company}: {content.title}", author="Goal-Based Due Diligence Agent", subject=content.mark or "Reviewed").build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buffer.getvalue()
