"""Word export with python-docx, built in memory."""
from __future__ import annotations

import io
import re

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .content import Content, Table

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _clean(text: str) -> str:
    return _CONTROL.sub("", text)


def make_docx(content: Content) -> bytes:
    document = docx.Document()
    page = document.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Cm(1.9)
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(10)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "PMingLiU")  # So Chinese quotes show in Word

    if content.mark:
        line = page.header.paragraphs[0]
        line.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = line.add_run(content.mark)
        run.bold, run.font.color.rgb = True, RGBColor(0xB4, 0x23, 0x18)
    page.footer.paragraphs[0].add_run(content.footer).font.size = Pt(8)
    document.core_properties.title, document.core_properties.author = _clean(f"{content.company}: {content.title}"), "Goal-Based Due Diligence Agent"
    document.core_properties.subject = content.mark or "Reviewed"

    document.add_heading(_clean(content.company), 0)
    document.add_paragraph(content.title)
    document.add_heading(f"Draft verdict: {content.verdict}", 1)
    for name, value in content.facts:
        line = document.add_paragraph()
        line.add_run(f"{name}: ").bold = True
        line.add_run(_clean(value))
        line.paragraph_format.space_after = Pt(2)
    for block in content.blocks:
        document.add_heading(block.title, 1)
        for text, note in block.paragraphs:
            line = document.add_paragraph(_clean(text))
            line.paragraph_format.space_after = Pt(0 if note else 4)
            if note:
                small = document.add_paragraph()
                run = small.add_run(_clean(note))
                run.font.size, run.font.color.rgb = Pt(8), RGBColor(0x5B, 0x67, 0x70)
        for name, source in block.tables:
            if name:
                document.add_paragraph().add_run(_clean(name)).bold = True
            if source.rows:
                _table(document, source)
            else:
                document.add_paragraph("Nothing to show.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _table(document, source: Table) -> None:
    table = document.add_table(rows=1, cols=len(source.heading), style="Light Grid Accent 1")
    table.autofit = False
    total, width = sum(source.widths), 17.2
    for cells, row in [(table.rows[0].cells, source.heading), *((table.add_row().cells, row) for row in source.rows)]:
        for cell, text, part in zip(cells, row, source.widths):
            cell.width = Cm(width * part / total)
            cell.text = _clean(text)
            for line in cell.paragraphs:
                for run in line.runs:
                    run.font.size = Pt(8)
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    table.rows[0]._tr.get_or_add_trPr().append(repeat)
    document.add_paragraph()
