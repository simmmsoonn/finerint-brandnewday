"""Word export with python-docx, built in memory."""
from __future__ import annotations

import io
import re
import zlib

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.shared import Cm, Pt, RGBColor

from .content import Content, Link, Place, Table, Words

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _clean(text: str) -> str:
    return _CONTROL.sub("", text)


def _write(line, words: Words, size: float, colour: RGBColor | None = None) -> None:
    """Adds words to a paragraph. A link keeps the full source as its tooltip."""
    def look(run) -> None:
        run.font.size = Pt(size)
        if colour is not None:
            run.font.color.rgb = colour

    for piece in [words] if isinstance(words, str) else words:
        if isinstance(piece, str):
            look(line.add_run(_clean(piece)))
        elif isinstance(piece, Place):
            number = str(zlib.crc32(piece.name.encode()) % 10**8)
            for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
                mark = OxmlElement(tag)
                mark.set(qn("w:id"), number)
                if tag == "w:bookmarkStart":
                    mark.set(qn("w:name"), _bookmark(piece.name))
                line._p.append(mark)
        else:
            link = OxmlElement("w:hyperlink")
            if piece.href.startswith("#"):
                link.set(qn("w:anchor"), _bookmark(piece.href[1:]))
            else:
                link.set(qn("r:id"), line.part.relate_to(piece.href, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
            if piece.detail:
                link.set(qn("w:tooltip"), _clean(piece.detail)[:255])
            run = line.add_run(_clean(piece.text))
            run.font.size, run.font.color.rgb, run.font.underline = Pt(size), RGBColor(0x1A, 0x56, 0xDB), True
            link.append(run._r)
            line._p.append(link)


def _bookmark(name: str) -> str:
    return re.sub(r"\W", "_", name)[:40]


def make_docx(content: Content) -> bytes:
    document = docx.Document()
    page = document.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Cm(1.9)
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(10)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "PMingLiU")  # So Chinese quotes show in Word

    line = page.header.paragraphs[0]
    line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = line.add_run(content.note)
    run.font.size, run.font.color.rgb = Pt(8), RGBColor(0xB4, 0x23, 0x18)
    page.footer.paragraphs[0].add_run(content.footer).font.size = Pt(8)
    document.core_properties.title, document.core_properties.author = _clean(f"{content.company}: {content.title}")[:255], "Goal-Based Due Diligence Agent"
    document.core_properties.subject = content.note[:255]  # Word's own limit

    document.add_heading(_clean(content.company), 0)
    document.add_paragraph(content.title)
    document.add_heading(content.verdict, 1)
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
                _write(small, note, 8, RGBColor(0x5B, 0x67, 0x70))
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
            _write(cell.paragraphs[0], text, 8)
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    table.rows[0]._tr.get_or_add_trPr().append(repeat)
    document.add_paragraph()
