"""The sheets of the report as a Word file, built in memory. It reads the same sheets as the web page and the PDF, so the words, figures, links and order are the same in all three."""
from __future__ import annotations

import io
import logging
import re
import zlib
from dataclasses import dataclass, replace
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .charts import picture
from .clean import Node, Piece, parse, words
from .designs import DESIGNS, PHOTOS, DesignName, Palette
from .document import Sheet
from .record import Chart

log = logging.getLogger("finerint")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_ALIGN = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}
_WIDE = 17.4  # Centimetres of text on a page
_SOFT = "555a63"


@dataclass(frozen=True)
class _Style:
    """What a Word file can show of a design: its colours, its kind of headings and a strip of its photo. Word can't draw the covers of the PDF."""
    ink: str
    accent: str
    dark: str
    shade: str
    paper: str
    serif: bool
    photo: Path | None

    @classmethod
    def of(cls, name: DesignName) -> "_Style":
        page, photo = DESIGNS[name].page, PHOTOS / ("dusk-view.jpg" if name == "dusk" else f"{name}.jpg")  # The first photo of Dusk is a whole page
        return cls(page.ink, page.strong, page.head_back if page.head_back and page.head_ink == "#ffffff" else page.title if page.title != "#ffffff" else page.ink, page.shade, page.paper, page.serif, photo if photo.is_file() else None)


@dataclass(frozen=True)
class _Look:
    size: float = 10
    bold: bool = False
    italic: bool = False
    under: bool = False
    colour: str | None = None
    back: str | None = None
    head: bool = False


def _shade(properties, colour: str) -> None:
    made = OxmlElement("w:shd")
    for name, value in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", colour.lstrip("#"))):
        made.set(qn(name), value)
    properties.append(made)


def _bookmark(name: str) -> str:
    return re.sub(r"\W", "_", name)[:40]


class _Maker:
    def __init__(self, document, design: _Style, page: Palette, charts: dict[str, Chart]):
        self.document, self.design, self.page, self.charts = document, design, page, charts
        self.head, self.body = "Georgia" if design.serif else "Calibri", "Calibri"

    # -------------------------------------------------------------- words
    def _run(self, line, text: str, look: _Look):
        run = line.add_run(_CONTROL.sub("", text))
        run.font.size, run.font.bold, run.font.italic, run.font.underline = Pt(look.size), look.bold, look.italic, look.under
        run.font.name = self.head if look.head else self.body
        if look.colour:
            run.font.color.rgb = RGBColor.from_string(look.colour.lstrip("#").upper())
        if look.back:
            _shade(run._r.get_or_add_rPr(), look.back)
        return run

    def words(self, line, pieces: list[Piece], look: _Look) -> None:
        for piece in pieces:
            if isinstance(piece, str):
                self._run(line, piece, look)
                continue
            style = piece.attributes.get("style", "")
            back = style.removeprefix("background-color:") if style.startswith("background-color:") else None
            if piece.tag == "br":
                line.add_run().add_break()
            elif piece.tag in ("b", "strong"):
                self.words(line, piece.children, replace(look, bold=True))
            elif piece.tag in ("i", "em"):
                self.words(line, piece.children, replace(look, italic=True))
            elif piece.tag == "u":
                self.words(line, piece.children, replace(look, under=True))
            elif piece.tag == "span" and piece.attributes.get("class") == "sv":
                self._run(line, f"\u00a0{words(piece).strip()}\u00a0", replace(look, bold=True, colour="#ffffff", back=back))
            elif piece.tag in ("mark", "span"):
                self.words(line, piece.children, replace(look, back=back or ("#ffd9b8" if piece.tag == "mark" else look.back)))
            elif piece.tag == "a":
                self._link(line, piece, look)
            else:
                self.words(line, piece.children, look)

    def _link(self, line, piece: Node, look: _Look) -> None:
        link, address = OxmlElement("w:hyperlink"), piece.attributes["href"]
        if address.startswith("#"):
            link.set(qn("w:anchor"), _bookmark(address[1:]))
        else:
            link.set(qn("r:id"), line.part.relate_to(address, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
        before = len(line.runs)
        self.words(line, piece.children, replace(look, colour=look.colour or ("#8f2d12" if not address.startswith("#") else None)))
        for run in line.runs[before:]:
            link.append(run._r)
        line._p.append(link)

    def _mark(self, line, name: str) -> None:
        number = str(zlib.crc32(name.encode()) % 10**8)
        for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
            made = OxmlElement(tag)
            made.set(qn("w:id"), number)
            if tag == "w:bookmarkStart":
                made.set(qn("w:name"), _bookmark(name))
            line._p.append(made)

    def _line(self, place, pieces: list[Piece], look: _Look, *, after: float = 6, before: float = 0, style: str = "", node: Node | None = None, left: float = 0):
        line = place.add_paragraph(style=style or None)
        shape = line.paragraph_format
        shape.space_after, shape.space_before = Pt(after), Pt(before)
        if left:
            shape.left_indent = Cm(left)
        found = re.search(r"text-align:(\w+)", node.attributes.get("style", "")) if node else None
        if found:
            line.alignment = _ALIGN[found[1]]
        self.words(line, pieces, look)
        return line

    # -------------------------------------------------------------- blocks
    def blocks(self, place, pieces: list[Piece], width: float = _WIDE, *, base: _Look = _Look(), cover: bool = False) -> None:
        """place: the document or one cell."""
        design = self.design
        for piece in pieces:
            if isinstance(piece, str):
                piece = Node("p", {}, [piece])
            kind = piece.attributes.get("class", "")
            if piece.tag == "h1":
                self._line(place, piece.children, _Look(30 if cover else 24, True, colour=design.ink, head=True), after=8, before=10, style="Title" if cover else "", node=piece)
            elif piece.tag == "h2":
                number = piece.children[0] if piece.children and isinstance(piece.children[0], Node) and piece.children[0].tag == "span" and not piece.children[0].attributes else None
                line = self._line(place, [], _Look(), after=6, before=18, style="Heading 1", node=piece)
                if number:
                    self._run(line, f"{words(number).strip()}  ", _Look(17, True, colour=design.accent, head=True))
                rest = piece.children[1:] if number else piece.children
                self.words(line, [rest[0].lstrip(), *rest[1:]] if rest and isinstance(rest[0], str) else rest, _Look(17, True, colour=design.ink, head=True))
                self._rule(line, design.accent)
            elif piece.tag == "h3":
                self._line(place, piece.children, _Look(12, True, colour=design.ink, head=True), after=3, before=10, style="Heading 2", node=piece).paragraph_format.keep_with_next = True
            elif piece.tag == "hr":
                self._rule(self._line(place, [], _Look(4), after=4), design.accent)
            elif piece.tag in ("ul", "ol"):
                self._list(place, piece, base)
            elif piece.tag == "table":
                self._table(place, piece, width)
            elif piece.tag == "div" and kind == "chart":
                self._chart(place, piece, width)
            elif piece.tag == "div" and kind in ("two2", "side"):
                self._columns(place, piece, kind, width)
            elif piece.tag in ("div", "aside"):
                self.blocks(place, piece.children, width, base=base)
            elif kind == "rule":
                box = self._box(place, width, design.accent)
                self._line(box, piece.children, _Look(10, colour="#ffffff"), after=4, before=4, node=piece)
                self._tidy(box, place)
            else:
                look, after = {"lead": (_Look(14, colour=_SOFT, head=True), 8), "call": (_Look(13, True, colour=design.accent, head=True), 8), "num": (_Look(17, True, colour=design.ink, head=True), 2), "cap": (_Look(10, True, colour=design.ink), 4), "note": (_Look(8, colour=_SOFT), 8)}.get(kind, (base, 6))
                line = self._line(place, piece.children, look, after=after, before=8 if kind == "cap" else 0, node=piece)
                line.paragraph_format.keep_with_next = kind == "cap"

    def _rule(self, line, colour: str) -> None:
        """A line above the words of a paragraph."""
        borders, top = OxmlElement("w:pBdr"), OxmlElement("w:top")
        for name, value in (("w:val", "single"), ("w:sz", "16"), ("w:space", "6"), ("w:color", colour.lstrip("#"))):
            top.set(qn(name), value)
        borders.append(top)
        line._p.get_or_add_pPr().append(borders)

    def _list(self, place, piece: Node, base: _Look, level: int = 0) -> None:
        number = 0
        for item in piece.children:
            if not isinstance(item, Node):
                continue
            number += 1
            nested = [part for part in item.children if isinstance(part, Node) and part.tag in ("ul", "ol")]
            line = place.add_paragraph()
            line.paragraph_format.left_indent, line.paragraph_format.first_line_indent, line.paragraph_format.space_after = Cm(0.6 * (level + 1)), Cm(-0.45), Pt(4)
            self._run(line, f"{number}. " if piece.tag == "ol" else "•  ", replace(base, colour=self.design.accent, bold=True))
            self.words(line, [part for part in item.children if part not in nested], base)
            for part in nested:
                self._list(place, part, base, min(level + 1, 5))

    def _grid(self, place, rows: int, widths: list[float]):
        table = place.add_table(rows=rows, cols=len(widths)) if place is self.document else place.add_table(rows, len(widths))
        table.autofit, table.alignment = False, WD_TABLE_ALIGNMENT.LEFT
        for row in table.rows:
            for cell, wide in zip(row.cells, widths):
                cell.width = Cm(wide)
        return table

    def _box(self, place, width: float, colour: str):
        cell = self._grid(place, 1, [width]).rows[0].cells[0]
        _shade(cell._tc.get_or_add_tcPr(), colour)
        return cell

    @staticmethod
    def _tidy(cell, place) -> None:
        """A new cell starts with an empty line, and a table needs one after it."""
        if len(cell.paragraphs) > 1 and not cell.paragraphs[0].text:
            cell._tc.remove(cell.paragraphs[0]._p)
        if place is not None:
            place.add_paragraph().paragraph_format.space_after = Pt(2)

    def _columns(self, place, piece: Node, kind: str, width: float) -> None:
        parts = [part for part in piece.children if isinstance(part, Node)][:4]
        if not parts:
            return
        widths = [width - 4.6, 4.6] if kind == "side" and len(parts) == 2 else [width / len(parts)] * len(parts)
        cells = self._grid(place, 1, widths).rows[0].cells
        for cell, part, wide in zip(cells, parts, widths):
            aside = part.tag == "aside"
            if aside:
                _shade(cell._tc.get_or_add_tcPr(), self.design.shade)
            self.blocks(cell, part.children, wide - 0.5, base=_Look(9, colour=_SOFT) if aside or kind == "two2" else _Look())
            self._tidy(cell, None)
        place.add_paragraph().paragraph_format.space_after = Pt(2)

    def _table(self, place, piece: Node, width: float) -> None:
        parts = {part.tag: [row for row in part.children if isinstance(row, Node)] for part in piece.children if isinstance(part, Node)}
        head, rows = parts.get("thead", []), [*parts.get("thead", []), *parts.get("tbody", [])]
        count = max((len(row.children) for row in rows), default=0)
        if not count:
            return
        given = [float(found[1]) if (found := re.search(r"width:([\d.]+)%", cell.attributes.get("style", ""))) else 100 / count for cell in (*rows[0].children, *[Node("td")] * (count - len(rows[0].children)))]
        table = self._grid(place, len(rows), [width * share / sum(given) for share in given])
        for index, (row, made) in enumerate(zip(rows, table.rows)):
            for place_in_row, (cell, box) in enumerate(zip(row.children, made.cells)):
                top, line = index < len(head), box.paragraphs[0]
                line.paragraph_format.space_after = Pt(2)
                if found := re.search(r"text-align:(\w+)", cell.attributes.get("style", "")):
                    line.alignment = _ALIGN[found[1]]
                if place_in_row == 0 and "id" in row.attributes:
                    self._mark(line, row.attributes["id"])
                self.words(line, cell.children, _Look(8.5, bold=top or cell.tag == "th", colour="#ffffff" if top else None))
                if top:
                    _shade(box._tc.get_or_add_tcPr(), self.design.dark)
            self._under(made)
            if index < len(head):
                repeat = OxmlElement("w:tblHeader")
                repeat.set(qn("w:val"), "true")
                made._tr.get_or_add_trPr().append(repeat)
            whole = OxmlElement("w:cantSplit")
            whole.set(qn("w:val"), "true")
            made._tr.get_or_add_trPr().append(whole)
        place.add_paragraph().paragraph_format.space_after = Pt(2)

    @staticmethod
    def _under(row) -> None:
        for cell in row.cells:
            borders, line = OxmlElement("w:tcBorders"), OxmlElement("w:bottom")
            for name, value in (("w:val", "single"), ("w:sz", "4"), ("w:space", "0"), ("w:color", "B9BCC4")):
                line.set(qn(name), value)
            borders.append(line)
            cell._tc.get_or_add_tcPr().append(borders)

    def _chart(self, place, piece: Node, width: float) -> None:
        chart = self.charts.get(piece.attributes.get("data-chart", ""))
        if chart is None:
            return
        try:
            content, _ = picture(chart, self.page)
            line = place.add_paragraph()
            line.add_run().add_picture(io.BytesIO(content), width=Cm(width))
            line._p.xpath(".//wp:docPr")[0].set("descr", chart.words[:250])  # For people who can't see the picture
        except Exception as error:  # The same figures stand in the table and in words, so a report is never lost for a picture
            log.warning("A chart couldn't be drawn for Word: %s", type(error).__name__)


def make_sheets_docx(sheets: list[Sheet], *, company: str, kind: str, verdict: str, day: str, footnote: str, charts: list[Chart] | None = None, design: DesignName = "house") -> bytes:
    chosen = _Style.of(design)
    document = docx.Document()
    page = document.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(1.8)
    page.top_margin = page.bottom_margin = Cm(1.9)
    page.different_first_page_header_footer = True
    make = _Maker(document, chosen, DESIGNS[design].page, {chart.id: chart for chart in charts or []})
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size = make.body, Pt(10)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "PMingLiU")  # So Chinese words show in Word
    for name in ("Title", "Heading 1", "Heading 2"):
        style = document.styles[name]
        style.font.name, style.font.color.rgb = make.head, RGBColor.from_string(chosen.ink.lstrip("#").upper())
        for border in style.element.xpath("./w:pPr/w:pBdr"):  # Word's own line under a title
            border.getparent().remove(border)
    if chosen.paper != "#ffffff":
        back = OxmlElement("w:background")
        back.set(qn("w:color"), chosen.paper.lstrip("#"))
        document.element.insert(0, back)
        shown = OxmlElement("w:displayBackgroundShape")
        document.settings.element.insert(0, shown)

    label, _, decision = verdict.partition(": ") if ": " in verdict.split(" (")[0] else ("Decision", "", verdict)
    for place in (page.footer, page.first_page_footer):
        line = place.paragraphs[0]
        make._run(line, "Draft recommendation. Not advice. ", _Look(7.5, True, colour=_SOFT))
        make._run(line, footnote, _Look(7.5, colour=_SOFT))
    make._run(page.header.paragraphs[0], company, _Look(8, True, colour=chosen.ink))
    make._run(page.header.paragraphs[0], f"   {kind}", _Look(8, colour=_SOFT))  # Without the decision: Word has one header for every page, and "Our view" starts with it (R11)
    document.core_properties.title, document.core_properties.author = _CONTROL.sub("", f"{company}: {kind}")[:255], "Fine Print"
    document.core_properties.subject = footnote[:255]  # Word's own limit

    line = document.add_paragraph()
    make._run(line, kind, _Look(11, True, colour=chosen.ink))
    make._run(line, f"    {day}", _Look(11, colour=_SOFT))
    if chosen.photo:
        try:
            content = _cropped(chosen.photo)
            document.add_paragraph().add_run().add_picture(content, width=Cm(_WIDE))
        except Exception as error:  # A missing or broken photo never fails a report
            log.warning("The cover photo can't be used in Word: %s", type(error).__name__)
    box = make._box(document, 9.5, chosen.accent)
    make._run(box.paragraphs[0], label, _Look(9, colour="#ffffff"))
    make._line(box, [decision], _Look(20, True, colour="#ffffff", head=True), after=6)
    document.add_paragraph().paragraph_format.space_after = Pt(4)
    for index, sheet in enumerate(sheets):
        if index in (1, 2) or sheet.id == "appendix":
            document.add_page_break()
        make.blocks(document, parse(sheet.html), cover=index == 0)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _cropped(photo) -> io.BytesIO:
    """A wide strip of the photo, so the name of the company still fits on the cover."""
    from PIL import Image

    with Image.open(photo) as picture_:
        wide, tall = picture_.size
        most = round(wide * 0.5)
        top = max(0, (tall - most) // 3)
        made = io.BytesIO()
        picture_.crop((0, top, wide, min(tall, top + most))).save(made, format="JPEG", quality=82)
    made.seek(0)
    return made
