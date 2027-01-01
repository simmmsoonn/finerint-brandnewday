"""The sheets of the report as a PDF, with reportlab only, in the design that the person chose. The editor page shows the same look.

Nothing here may fail on an edited report: long text flows on, a row taller than a page is split, and a lost link becomes plain words.
"""
from __future__ import annotations

import io
import logging
import os
import re
import unicodedata
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, HRFlowable, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

from .charts import draw as draw_chart
from .charts import height_of
from .clean import Node, Piece, parse, words
from .designs import Design, design_of
from .document import Sheet
from .record import Chart

log = logging.getLogger("finerint")
# Letters outside Western Europe. A font on this computer is put into the file, so every reader shows it. Without one, the reader's own East Asian fonts are named.
# MSung-Light isn't used: macOS shows other characters for it, and Chrome leaves many out.
_WIDE_FONTS = ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf", "C:/Windows/Fonts/ARIALUNI.TTF", "C:/Windows/Fonts/msyh.ttc", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "/usr/share/fonts/truetype/arphic/uming.ttc")
_HAN, _CHINESE, _KOREAN, _OTHER, _OTHER_BOLD, _WIDEST = "HeiseiMin-W3", "STSong-Light", "HYSMyeongJo-Medium", "ReportOther", "ReportOther-Bold", "ReportWide"
for _name in (_HAN, _CHINESE, _KOREAN):
    pdfmetrics.registerFont(UnicodeCIDFont(_name))
pdfmetrics.registerFont(TTFont(_OTHER, "Vera.ttf"))
pdfmetrics.registerFont(TTFont(_OTHER_BOLD, "VeraBd.ttf"))
# (bold, italic) -> font. Headings have serifs, like the design. Its slab serif isn't in the repo.
_BODY = {(False, False): "Helvetica", (True, False): "Helvetica-Bold", (False, True): "Helvetica-Oblique", (True, True): "Helvetica-BoldOblique"}
_HEAD = {(False, False): "Times-Roman", (True, False): "Times-Bold", (False, True): "Times-Italic", (True, True): "Times-BoldItalic"}

_SOFT, _LINE = colors.HexColor("#555a63"), colors.HexColor("#b9bcc4")
_PLAIN = str.maketrans({"\u2011": "-", "\u2010": "-", "\u2212": "-", "\u202f": " ", "\u2009": " ", "\u2002": " ", "\u2003": " ", "\u200c": "", "\u200d": "", "\ufe0f": "", "\t": " "})
_CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\uac00-\ud7a3]")
_SYMBOLS = set("≥≤≠≈→←↑↓∞√∑πΔΩμ")  # In the Symbol font, which reportlab finds by itself

_WIDTH, _HEIGHT = A4
_LEFT, _WIDE = 18 * mm, _WIDTH - 36 * mm
_TOP, _BOTTOM = 27 * mm, 24 * mm
_TALL = _HEIGHT - _TOP - _BOTTOM  # One page of text
_SKY = _WIDTH * 470 / 760  # The cover picture keeps the design's proportions


# ------------------------------------------------------------------ words
@dataclass(frozen=True)
class _Look:
    bold: bool = False
    italic: bool = False
    under: bool = False
    back: str | None = None
    ink: str | None = None
    link: str | None = None
    pill: bool = False


@lru_cache(maxsize=1)
def _letters() -> frozenset[int]:
    """The letters of the first wide font on this computer. It is large, so it is only read when a report needs it."""
    for path in _WIDE_FONTS:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(_WIDEST, path))
                return frozenset(pdfmetrics.getFont(_WIDEST).face.charToGlyph)
            except Exception:  # A font of a kind that reportlab can't read
                log.warning("The font %s can't be used in a PDF", path)
    return frozenset()


def _font(character: str, faces: dict, bold: bool, italic: bool) -> str | None:
    """The first font that has this letter. None if there isn't one."""
    try:
        character.encode("cp1252")
        return faces[bold, italic]
    except UnicodeEncodeError:
        pass
    if character in _SYMBOLS:
        return faces[bold, italic]
    if ord(character) in pdfmetrics.getFont(_OTHER).face.charToGlyph:
        return _OTHER_BOLD if bold else _OTHER
    if ord(character) in _letters():
        return _WIDEST
    if not _CJK.match(character):
        return None
    if "\uac00" <= character <= "\ud7a3":
        return _KOREAN
    try:
        character.encode("euc_jis_2004")
        return _HAN
    except UnicodeEncodeError:
        return _CHINESE


def _runs(text: str, faces: dict, bold: bool, italic: bool) -> list[tuple[str, str]]:
    """The text, cut where the font has to change. A letter that no font has loses its accent, or becomes a question mark."""
    made: list[tuple[str, str]] = []
    for character in text.translate(_PLAIN):
        if not character.isprintable() and character != "\u00a0":
            continue
        font = _font(character, faces, bold, italic)
        if font is None:
            character = unicodedata.normalize("NFKD", character)[0]
            font = _font(character, faces, bold, italic)
            if font is None:
                character, font = "?", faces[bold, italic]
        if made and (made[-1][0] == font or character == " " and font != made[-1][0]):
            made[-1] = (made[-1][0], made[-1][1] + character)
        else:
            made.append((font, character))
    return made


class _Words:
    """Turns clean HTML into reportlab markup. Each run carries its whole look, so tags never cross."""

    def __init__(self, places: set[str]):
        self.places = places

    def markup(self, pieces: list[Piece], faces: dict, look: _Look = _Look(), lead: str | None = None) -> str:
        """lead: the colour of bold words, as in the points of a list."""
        made = []
        for piece in pieces:
            if isinstance(piece, str):
                made.append(self._run(piece, faces, look))
                continue
            if piece.tag == "br":
                made.append("<br/>")
                continue
            now, style = look, piece.attributes.get("style", "")
            back = style.removeprefix("background-color:") if style.startswith("background-color:") else None
            if piece.tag in ("b", "strong"):
                now = replace(look, bold=True, ink=look.ink or lead)
            elif piece.tag in ("i", "em"):
                now = replace(look, italic=True)
            elif piece.tag == "u":
                now = replace(look, under=True)
            elif piece.tag == "mark":
                now = replace(look, back=back or "#ffd9b8")
            elif piece.tag == "span" and piece.attributes.get("class") == "sv":
                made.append(self._run(f"\u00a0{words(piece).strip()}\u00a0", faces, replace(look, bold=True, back=back, ink="#ffffff", pill=True)))
                continue
            elif piece.tag == "span":
                now = replace(look, back=back or look.back)
            elif piece.tag == "a":
                now = replace(look, link=piece.attributes["href"])
            made.append(self.markup(piece.children, faces, now, lead))
        return "".join(made)

    def _run(self, text: str, faces: dict, look: _Look) -> str:
        made = []
        for font, run in _runs(text, faces, look.bold, look.italic):
            given = f'name="{font}"' + (f' color="{look.ink}"' if look.ink else "") + (f' backColor="{look.back}"' if look.back else "")
            run = f"<font {given}>{escape(run)}</font>"
            made.append(f"<u>{run}</u>" if look.under else run)
        whole = "".join(made)
        if look.link and (not look.link.startswith("#") or look.link[1:] in self.places):  # A place that was deleted can't be opened
            outside = not look.link.startswith("#")
            whole = f'<a href={quoteattr(look.link)}{" color=" + chr(34) + "#8f2d12" + chr(34) if outside and not look.ink else ""}>{whole}</a>'
        return whole


# ------------------------------------------------------------------ blocks
_ALIGN = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT, "justify": TA_JUSTIFY}


class _Theme:
    """A design as reportlab colours, fonts and paragraph styles."""

    def __init__(self, design: Design):
        self.design = design
        self.ink, self.accent, self.dark, self.shade, self.page = (colors.HexColor(value) for value in (design.ink, design.accent, design.dark, design.shade, design.page))
        self.accent_text, self.ink_text = design.accent, design.ink
        self.head, self.body = _HEAD if design.serif_head else _BODY, _HEAD if design.serif_body else _BODY
        made = self._style
        self.text = made(10, 14.2, spaceAfter=7)
        self.cell = made(8.8, 11.8)
        self.side = made(8.6, 11.8, ink=_SOFT, spaceAfter=5)
        self.two = made(9, 12.5, ink=_SOFT, spaceAfter=2)
        self.classes = {
            "lead": made(15, 20, head=True, ink=_SOFT, spaceAfter=8), "call": made(13.5, 18, head=True, ink=self.accent, bold=True, spaceAfter=8), "num": made(19, 23, head=True, bold=True, spaceAfter=3),
            "cap": made(10, 13, bold=True, spaceBefore=9, spaceAfter=5), "note": made(8.2, 11, ink=_SOFT, spaceBefore=1, spaceAfter=8),
            "rule": made(10, 14.2, ink=colors.white, backColor=self.accent, borderPadding=(12, 13, 13, 13), leftIndent=13, rightIndent=13, spaceBefore=24, spaceAfter=22),
        }
        self.h1, self.cover, self.h2, self.h3 = (made(size, leading, head=True, bold=True, spaceAfter=after) for size, leading, after in ((29, 33, 6), (34, 38, 8), (19, 23, 8), (13, 16.5, 5)))

    def _style(self, size: float, leading: float, *, head: bool = False, ink=None, bold: bool = False, **rest) -> ParagraphStyle:
        return ParagraphStyle("head" if head else "words", fontName=(self.head if head else self.body)[bold, False], fontSize=size, leading=leading, textColor=ink or self.ink, splitLongWords=1, allowWidows=0, allowOrphans=0, **rest)


class _ChartBox(Flowable):
    """A chart as a drawing of its own, in the colours of the design."""

    def __init__(self, chart: Chart, width: float, design: Design):
        super().__init__()
        self.chart, self.width, self.height, self.design = chart, width, height_of(chart), design
        self.spaceBefore, self.spaceAfter = 4, 6

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        draw_chart(self.canv, self.chart, self.width, self.design)


class _Columns(Flowable):
    """Columns side by side that go on over the next page. reportlab's own tables can't split a cell well."""

    def __init__(self, columns: list[tuple[float, float, list[Flowable], bool]], shade=None):
        super().__init__()
        self.columns, self.shade = columns, shade  # (left, width, content, shaded)
        self.spaceAfter = 8

    @staticmethod
    def _inside(width: float, shaded: bool) -> float:
        return width - (24 if shaded else 0)

    def _placed(self, column) -> tuple[list[tuple[Flowable, float, float]], float]:
        """Each part with its top and height, and the height of all."""
        _, width, content, shaded = column
        top, after, made = 12.0 if shaded else 0.0, 0.0, []
        for part in content:
            _, height = part.wrapOn(getattr(self, "canv", None), self._inside(width, shaded), 10**6)
            top += max(after, part.getSpaceBefore()) if made else 0
            made.append((part, top, height))
            top, after = top + height, part.getSpaceAfter()
        return made, top + (12 if shaded else 0)

    def wrap(self, available, _):
        self.width, self.height = available, max((self._placed(column)[1] for column in self.columns), default=0)
        return self.width, self.height

    def split(self, _, tall):
        now, later = [], []
        for column in self.columns:
            left, width, content, shaded = column
            room, kept, rest = tall - (12 if shaded else 0), [], []
            for index, (part, top, height) in enumerate(self._placed(column)[0]):
                if top + height <= room:
                    kept.append(part)
                    continue
                pieces = part.splitOn(getattr(self, "canv", None), self._inside(width, shaded), room - top) if room > top else []
                kept, rest = [*kept, *pieces[:1]], [*(pieces[1:] or [part]), *content[index + 1:]]
                break
            while rest and kept and getattr(kept[-1], "leads", False):  # A heading stays with its text
                rest.insert(0, kept.pop())
            now.append((left, width, kept, shaded))
            later.append((left, width, rest, shaded))
        if not any(kept for _, _, kept, _ in now):
            return []
        return [_Columns(part, self.shade) for part in (now, later) if any(content for _, _, content, _ in part)]

    def draw(self):
        for column in self.columns:
            left, width, content, shaded = column
            placed, height = self._placed(column)
            if shaded and content:
                self.canv.setFillColor(self.shade)
                self.canv.rect(left, self.height - height, width, height, stroke=0, fill=1)
            for part, top, tall in placed:
                part.drawOn(self.canv, left + (12 if shaded else 0), self.height - top - tall)


class _Maker:
    def __init__(self, places: set[str], theme: _Theme, charts: dict[str, Chart]):
        self.text, self.theme, self.charts = _Words(places), theme, charts

    def _paragraph(self, pieces: list[Piece], style: ParagraphStyle, *, align: str = "", lead: str | None = None, before: str = "", **rest) -> Paragraph:
        faces = self.theme.head if style.name == "head" else self.theme.body
        chosen = {**rest, **({"alignment": _ALIGN[align]} if align in _ALIGN else {})}
        plain = "".join(map(words, pieces))
        if len(_CJK.findall(plain)) * 3 > len(plain):
            chosen["wordWrap"] = "CJK"
        bold = chosen.get("fontName", style.fontName).endswith("Bold")
        return Paragraph(before + self.text.markup(pieces, faces, _Look(bold=bold), lead), ParagraphStyle(style.name, parent=style, **chosen) if chosen else style)

    def blocks(self, pieces: list[Piece], width: float, base: ParagraphStyle | None = None, *, cover: bool = False, inside: bool = False) -> list[Flowable]:
        """inside: in a column, where a page can't be asked for."""
        theme = self.theme
        base = base or theme.text
        made: list[Flowable] = []
        for index, piece in enumerate(pieces):
            if isinstance(piece, str):
                piece = Node("p", {}, [piece])
            follows = pieces[index + 1] if index + 1 < len(pieces) else None
            align = found[1] if (found := re.search(r"text-align:(\w+)", piece.attributes.get("style", ""))) else ""
            kind = piece.attributes.get("class", "")
            under = index and isinstance(pieces[index - 1], Node) and pieces[index - 1].tag in ("h1", "h2")  # The heading above has asked for room already
            room = [] if inside or under else [CondPageBreak((58 if isinstance(follows, Node) and (follows.tag in ("h3", "table") or "class" in follows.attributes) else 34) * mm)]
            if piece.tag == "h1":
                made.append(self._paragraph(piece.children, theme.cover if cover else theme.h1, align=align))
            elif piece.tag == "h2":
                number = piece.children[0] if piece.children and isinstance(piece.children[0], Node) and piece.children[0].tag == "span" and not piece.children[0].attributes else None
                rest = piece.children[1:] if number else piece.children
                if number and rest and isinstance(rest[0], str):
                    rest = [rest[0].lstrip(), *rest[1:]]
                before = f'<bullet bulletIndent="0" bulletFontName="{theme.head[True, False]}" bulletFontSize="{theme.h2.fontSize}" bulletColor="{theme.accent_text}">{escape(words(number).strip())}</bullet>' if number else ""
                made += [*room, _Line(theme.accent, 2.2, 17, 7), self._paragraph(rest, theme.h2, align=align, before=before, **({"leftIndent": 30} if number else {}))]
                made[-1].leads = True
            elif piece.tag == "h3":
                made += [*room, _Line(theme.ink, 1, 9, 4), self._paragraph(piece.children, theme.h3, align=align)]
                made[-1].leads = True
            elif piece.tag == "hr":
                made.append(_Line(_LINE, 0.7, 4, 7) if base is theme.side else _Line(theme.accent, 2.2, 8, 12))
            elif piece.tag in ("ul", "ol"):
                made += self._list(piece, base)
            elif piece.tag == "table":
                tables = self._table(piece, width)
                asked = next((part for part in reversed(made[-5:]) if isinstance(part, CondPageBreak)), None)
                if asked and tables and isinstance(tables[0], Table):  # The title waits for the next page together with the first row
                    first = sum(tables[0]._rowHeights[:tables[0].repeatRows + 1])
                    asked.height = max(asked.height, min(first + 26 * mm, _TALL * 0.7))
                made += tables
            elif piece.tag == "div" and kind == "chart":
                if chart := self.charts.get(piece.attributes.get("data-chart", "")):  # A chart that this report doesn't have is left out
                    asked = next((part for part in reversed(made[-4:]) if isinstance(part, CondPageBreak)), None)
                    if asked:
                        asked.height = max(asked.height, height_of(chart) + 20 * mm)
                    made.append(_ChartBox(chart, width, theme.design))
            elif piece.tag == "div" and kind == "side":
                made += self._side(piece, width)
            elif piece.tag == "div" and kind == "two2":
                parts = [part for part in piece.children if isinstance(part, Node)][:4]
                beside = len(parts) if width > 105 * len(parts) else 2  # Four numbers don't fit beside a tall photo
                each = (width - 20 * (beside - 1)) / max(beside, 1)
                for start in range(0, len(parts), max(beside, 1)):
                    made.append(_Columns([(index * (each + 20), each, self.blocks(part.children, each, theme.two, inside=True), False) for index, part in enumerate(parts[start:start + beside])]))
            elif piece.tag in ("div", "aside"):
                made += self.blocks(piece.children, width, base, inside=inside)
            else:
                style = theme.classes.get(kind, base)
                if kind == "cap":
                    made += room
                made.append(self._paragraph(piece.children, style, align=align, **({"textColor": theme.ink} if kind == "" and base is theme.side and _bold(piece) else {})))
        return made

    def _list(self, piece: Node, base: ParagraphStyle, level: int = 0) -> list[Flowable]:
        """Round bullets or numbers, about 36 px in, as on every page of the app."""
        made: list[Flowable] = []
        number = 0
        for item in piece.children:
            if not isinstance(item, Node):
                continue
            number += 1
            nested = [part for part in item.children if isinstance(part, Node) and part.tag in ("ul", "ol")]
            own = [part for part in item.children if part not in nested]
            align = found[1] if (found := re.search(r"text-align:(\w+)", item.attributes.get("style", ""))) else ""
            left = 27 * (min(level, 5) + 1)
            mark = f"{number}." if piece.tag == "ol" else "•"
            bullet = f'<bullet bulletIndent="{left - 12 - (stringWidth(mark, "Helvetica", base.fontSize) - 4 if piece.tag == "ol" else 0)}" bulletFontName="Helvetica" bulletFontSize="{base.fontSize}">{mark}</bullet>'
            if "".join(map(words, own)).strip():
                made.append(self._paragraph(own, base, align=align, lead=self.theme.accent_text, before=bullet, leftIndent=left, spaceAfter=5))
            for part in nested:
                made += self._list(part, base, level + 1)
        return made

    def _side(self, piece: Node, width: float) -> list[Flowable]:
        """The text with the grey box beside it. A box that is too tall for the page goes under the text, at full width."""
        parts = [part for part in piece.children if isinstance(part, Node)]
        box = next((part for part in parts if part.tag == "aside"), None)
        main = [child for part in parts if part is not box for child in part.children]
        if box is None or not any(words(child).strip() for child in main):
            return self.blocks([*main, *(box.children if box else [])], width)
        narrow = 142.0
        beside = _Columns([(0, width - narrow - 20, self.blocks(main, width - narrow - 20, inside=True), False), (width - narrow, narrow, self.blocks(box.children, narrow - 24, self.theme.side, inside=True), True)], self.theme.shade)
        if beside._placed(beside.columns[1])[1] < _TALL * 0.75:
            return [beside]
        return [*self.blocks(main, width), Spacer(1, 6), _Columns([(0, width, self.blocks(box.children, width - 24, self.theme.side, inside=True), True)], self.theme.shade)]

    def _table(self, piece: Node, width: float) -> list[Flowable]:
        parts = {part.tag: [row for row in part.children if isinstance(row, Node)] for part in piece.children if isinstance(part, Node)}
        head, body = parts.get("thead", []), parts.get("tbody", [])
        rows = [*head, *body]
        count = max((len(row.children) for row in rows), default=0)
        if not count:
            return []
        if count > 12:  # Too narrow for columns. Each row becomes a line of its own
            return [self._paragraph([text for cell in row.children for text in (words(cell), "  |  ")][:-1], self.theme.text) for row in rows]
        given = [found and float(found[1]) for cell in (*rows[0].children, *[Node("td")] * (count - len(rows[0].children))) for found in [re.search(r"width:([\d.]+)%", cell.attributes.get("style", ""))]]
        left = max(100 - sum(filter(None, given)), 0) / max(given.count(None), 1)
        shares = [max(share or left, 60 / count) for share in given]
        widths = [width * share / sum(shares) for share in shares]
        cells = []
        for index, row in enumerate(rows):
            line: list[Any] = []
            for cell in row.children:
                align = found[1] if (found := re.search(r"text-align:(\w+)", cell.attributes.get("style", ""))) else ""
                place = row.attributes.get("id") if not line else None
                named = index < len(head) or cell.tag == "th"
                line.append(self._paragraph(cell.children, self.theme.cell, align=align, before=f'<a name="{place}"/>' if place else "", **({"fontName": self.theme.body[True, False]} if named else {}), **({"textColor": colors.white} if index < len(head) else {})))
            cells.append(line + [""] * (count - len(line)))
        repeat = len(head) if len(head) < len(rows) and len(head) <= 3 else 0

        def made(lines: list[list[Any]], top: int) -> Table:
            table = Table(lines, colWidths=widths, repeatRows=top, splitInRow=0, spaceAfter=10, hAlign="LEFT")
            first = len(head) if lines[0] is cells[0] else 0
            table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5), ("LINEBELOW", (0, first), (-1, -1), 0.6, _LINE),
                                       *([("BACKGROUND", (0, 0), (-1, first - 1), self.theme.dark)] if first else [])]))
            table.wrap(width, _TALL)
            return table

        whole = made(cells, repeat)
        tops = sum(whole._rowHeights[:repeat])
        if tops > _TALL / 3:  # A heading this tall would leave no room under it on the next page
            whole.repeatRows = repeat = 0
            tops = 0
        tall = [index >= repeat and height + tops > _TALL - 12 for index, height in enumerate(whole._rowHeights)]
        if not any(tall):
            return [whole]  # A row moves to the next page whole
        if not repeat or len(cells) == repeat + 1:
            whole.splitInRow = 1
            return [whole]
        # Only a row that is taller than a page is cut. In one table with the others, they could be cut too
        groups: list[tuple[bool, list[list[Any]]]] = []
        for index in range(repeat, len(cells)):
            if not groups or tall[index] or groups[-1][0]:
                groups.append((tall[index], []))
            groups[-1][1].append(cells[index])
        tables = [made([*cells[:repeat], *lines], repeat) for _, lines in groups]
        for (cut, _), table in zip(groups, tables):
            table.splitInRow, table.spaceAfter = int(cut), 0
        tables[-1].spaceAfter = 10
        return tables


class _Line(HRFlowable):
    """A rule that stays with the heading under it."""
    leads = True

    def __init__(self, colour, thick: float, before: float, after: float):
        super().__init__(width="100%", thickness=thick, color=colour, spaceBefore=before, spaceAfter=after, lineCap="butt")


def _bold(piece: Node) -> bool:
    return any(isinstance(child, Node) and child.tag in ("b", "strong") for child in piece.children)


# ------------------------------------------------------------------ the page around the text
_TOWERS = "h50 V240 h46 v90 h30 V200 h52 v130 h26 v-60 h40 v60 h22 V130 l24,-26 l24,26 v200 h30 v-90 h58 v90 h24 V180 h44 v150 h34 v-74 h48 v74 h26 V214 h50 v116 h40 v-50 h44 v50 h52 v140 H0"


def _towers() -> list[tuple[float, float]]:
    x, y = 0.0, 330.0
    points = [(x, y)]
    for step in _TOWERS.split():
        kind, values = step[0], [float(value) for value in step[1:].split(",")]
        x, y = {"h": (x + values[0], y), "H": (values[0], y), "v": (x, y + values[0]), "V": (x, values[0]), "l": (x + values[0], y + values[-1])}[kind]
        points.append((x, y))
    return points


def _fit(text: str, width: float, size: float, most: int, bold: bool = True, faces: dict = _HEAD) -> list[str]:
    """Lines of at most this width. What doesn't fit ends with a mark."""
    lines, now = [], ""
    for word in text.split():
        trial = f"{now} {word}".strip()
        if now and _wide(trial, size, faces, bold) > width:
            lines.append(now)
            now = word
        else:
            now = trial
    lines = [*lines, now]
    if len(lines) > most:
        lines = [*lines[:most - 1], f"{lines[most - 1]} …"]
    for index, line in enumerate(lines):
        while len(line) > 2 and _wide(line, size, faces, bold) > width:
            line = line[:-2].rstrip() + "…"
        lines[index] = line
    return lines


def _wide(text: str, size: float, faces: dict, bold: bool) -> float:
    return sum(stringWidth(run, font, size) for font, run in _runs(text, faces, bold, False))


def _write(canvas, x: float, y: float, text: str, size: float, *, bold: bool = False, faces: dict = _BODY, right: bool = False) -> float:
    """One line of any script. Returns its width."""
    wide = _wide(text, size, faces, bold)
    at = x - wide if right else x
    for font, run in _runs(text, faces, bold, False):
        canvas.setFont(font, size)
        canvas.drawString(at, y, run)
        at += stringWidth(run, font, size)
    return wide


def _photo(canvas, photo, left: float, low: float, width: float, height: float) -> bool:
    """Fills the box and cuts off what stands over. False if the picture can't be read: a plain background then stays."""
    try:
        picture = ImageReader(str(photo))
        wide, tall = picture.getSize()
        scale = max(width / wide, height / tall)
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(left, low, width, height)
        canvas.clipPath(clip, stroke=0, fill=0)
        canvas.drawImage(picture, left + (width - wide * scale) / 2, low + (height - tall * scale) / 2, wide * scale, tall * scale)
        canvas.restoreState()
        return True
    except Exception as error:  # A missing or broken photo never fails a report
        log.warning("The cover photo can't be used: %s", type(error).__name__)
        return False


def _skyline(canvas, theme: _Theme) -> None:
    canvas.saveState()
    scale = _WIDTH / 760
    clip = canvas.beginPath()
    clip.rect(0, _HEIGHT - _SKY, _WIDTH, _SKY)
    canvas.clipPath(clip, stroke=0, fill=0)
    canvas.setFillColor(theme.accent)
    canvas.circle(560 * scale, _HEIGHT - 250 * scale, 82 * scale, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor("#3a4049"))
    city = canvas.beginPath()
    for index, (x, y) in enumerate(_towers()):
        (city.lineTo if index else city.moveTo)(x * scale, _HEIGHT - y * scale)
    city.close()
    canvas.drawPath(city, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor("#262b32"))
    canvas.rect(0, _HEIGHT - _SKY, _WIDTH, 98 * scale, stroke=0, fill=1)
    canvas.restoreState()


_PANEL = _WIDTH * 0.56  # The colour panel of a cover with a tall photo beside it


def make_sheets_pdf(sheets: list[Sheet], *, company: str, kind: str, verdict: str, day: str, footnote: str, review_status: str, charts: list[Chart] | None = None, design: str | None = None) -> bytes:
    chosen = design_of(design)
    theme = _Theme(chosen)
    pages = [parse(sheet.html) for sheet in sheets]
    places = {found for page in pages for found in _places(page)}
    make = _Maker(places, theme, {chart.id: chart for chart in charts or []})
    if not any(review_status.casefold() in words(piece).casefold() for page in pages for piece in page):
        footnote = f"{footnote} {review_status}."  # Someone deleted it beside the ratios
    label, _, decision = verdict.partition(": ") if ": " in verdict.split(" (")[0] else ("Decision", "", verdict)
    decision, _, scope = decision.removesuffix(")").partition(" (")  # "Analysis result: Lend (covers the borrower only, …)"

    # White words stand on a dark cover. If they don't fit there, they would go on, unseen, on a white page: that cover then gets its photo on top
    cover, dark = chosen.cover, None
    if cover in ("full", "side"):
        dark = _Theme(chosen)
        for style in (dark.text, dark.two, dark.cover, dark.classes["lead"], dark.classes["num"], dark.classes["cap"], dark.classes["note"], dark.h3, dark.side):
            style.textColor = colors.white
        wide, tall = (_WIDE, _HEIGHT * 0.47) if cover == "full" else (_PANEL - _LEFT - 10 * mm, _HEIGHT - 105 * mm)
        front = _Maker(places, dark, make.charts).blocks(pages[0], wide, cover=True, inside=True) if pages else []
        if sum(part.wrap(wide, 10**6)[1] + part.getSpaceAfter() + part.getSpaceBefore() for part in front) > tall - 6:
            cover, dark = "top", None

    def foot(canvas, document, width: float = _WIDE) -> None:
        canvas.setFillColor(_SOFT if document.page > 1 or dark is None else colors.white)
        _write(canvas, _LEFT, 14.5 * mm, "Draft recommendation. Not advice.", 7.8, bold=True)
        for index, line in enumerate(_fit(footnote, width, 7.8, 2, False, _BODY)):
            _write(canvas, _LEFT, 11 * mm - index * 9, line, 7.8)
        canvas.setFillColor(_SOFT if document.page > 1 or cover != "full" else colors.white)
        if document.page > 1 or cover != "side":
            _write(canvas, _LEFT + _WIDE, 14.5 * mm, str(document.page), 7.8, right=True)
        else:
            canvas.setFillColor(colors.white)
            _write(canvas, _LEFT + width, 14.5 * mm, str(document.page), 7.8, right=True)

    def stamp(canvas, left: float, low: float, most: float) -> None:
        """The decision, large. It is a word, so no colour is needed to read it."""
        big, small = _fit(decision, most - 48, 24, 2, True, theme.head), _fit(scope[:1].upper() + scope[1:], most - 48, 10, 2, False, _BODY) if scope else []
        wide = max([*(_wide(line, 24, theme.head, True) for line in big), *(_wide(line, 10, _BODY, False) for line in small), 90]) + 48
        tall = 44 + 28 * len(big) + (14 * len(small) + 3 if small else 0)
        canvas.setFillColor(theme.accent)
        canvas.rect(left, low, wide, tall, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        y = low + tall - 27
        _write(canvas, left + 24, y, label, 10)
        for line in big:
            y -= 28
            _write(canvas, left + 24, y, line, 24, bold=True, faces=theme.head)
        for index, line in enumerate(small):
            y -= 14 if index else 17
            _write(canvas, left + 24, y, line, 10)

    def first(canvas, document) -> None:
        canvas.saveState()
        canvas.setFillColor(theme.page)
        canvas.rect(0, 0, _WIDTH, _HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(theme.dark)
        if cover == "full":
            canvas.rect(0, 0, _WIDTH, _HEIGHT, stroke=0, fill=1)
            if chosen.photo and _photo(canvas, chosen.photo, 0, 0, _WIDTH, _HEIGHT):  # Darker below, where the words stand
                canvas.setFillColor(theme.dark)
                canvas.setFillAlpha(0.72)
                canvas.rect(0, 0, _WIDTH, _HEIGHT * 0.52, stroke=0, fill=1)
                canvas.setFillAlpha(1)
            stamp(canvas, _LEFT, _HEIGHT * 0.55, _WIDE)
        elif cover == "side":
            canvas.rect(0, 0, _PANEL, _HEIGHT, stroke=0, fill=1)
            if not (chosen.photo and _photo(canvas, chosen.photo, _PANEL, 0, _WIDTH - _PANEL, _HEIGHT)):
                canvas.setFillColor(theme.shade)
                canvas.rect(_PANEL, 0, _WIDTH - _PANEL, _HEIGHT, stroke=0, fill=1)
            stamp(canvas, _LEFT, _HEIGHT - 72 * mm, _WIDE * 0.9)
        else:
            canvas.rect(0, _HEIGHT - _SKY, _WIDTH, _SKY, stroke=0, fill=1)
            if cover == "skyline" or chosen.photo is None:
                _skyline(canvas, theme)
            elif _photo(canvas, chosen.photo, 0, _HEIGHT - _SKY, _WIDTH, _SKY):
                canvas.setFillColor(theme.dark)
                canvas.setFillAlpha(0.55)
                canvas.rect(0, _HEIGHT - 26 * mm, _WIDTH, 26 * mm, stroke=0, fill=1)  # So the white words on top can be read
                canvas.setFillAlpha(1)
            stamp(canvas, _LEFT, _HEIGHT - _SKY - 27, _WIDE)
        canvas.setFillColor(colors.white)
        edge = _PANEL - 10 * mm if cover == "side" else _LEFT + _WIDE
        _write(canvas, _LEFT, _HEIGHT - 17 * mm, kind, 11, bold=True)
        if cover == "side":
            _write(canvas, _LEFT, _HEIGHT - 23 * mm, day, 11)
        else:
            _write(canvas, edge, _HEIGHT - 17 * mm, day, 11, right=True)
        foot(canvas, document, edge - _LEFT - (0 if cover == "side" else 20))
        canvas.restoreState()

    def later(canvas, document) -> None:
        canvas.saveState()
        if chosen.page != "#ffffff":
            canvas.setFillColor(theme.page)
            canvas.rect(0, 0, _WIDTH, _HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(theme.accent)
        canvas.rect(0, _HEIGHT - 4.2 * mm, _WIDTH, 4.2 * mm, stroke=0, fill=1)
        canvas.setFillColor(theme.ink)
        side = _WIDE - _wide(kind, 8.4, _BODY, False) - 20
        name = _fit(company, side * 0.6, 8.4, 1, True, _BODY)[0]
        wide = _write(canvas, _LEFT, _HEIGHT - 13.5 * mm, name, 8.4, bold=True)
        canvas.setFillColor(_SOFT)
        _write(canvas, _LEFT + wide + 7, _HEIGHT - 13.5 * mm, _fit(decision, side - wide, 8.4, 1, False, _BODY)[0], 8.4)
        _write(canvas, _LEFT + _WIDE, _HEIGHT - 13.5 * mm, kind, 8.4, right=True)
        foot(canvas, document, _WIDE - 20)
        canvas.restoreState()

    frame = lambda name, low, width, tall: Frame(_LEFT, low, width, tall, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id=name)  # noqa: E731
    text = frame("text", _BOTTOM, _WIDE, _HEIGHT - _TOP - _BOTTOM)
    if cover == "full":
        opening, width = frame("cover", _BOTTOM, _WIDE, _HEIGHT * 0.53 - _BOTTOM), _WIDE
    elif cover == "side":
        width = _PANEL - _LEFT - 10 * mm
        opening = frame("cover", _BOTTOM, width, _HEIGHT - 80 * mm - _BOTTOM)
    else:
        opening, width = frame("cover", _BOTTOM, _WIDE, _HEIGHT - (_SKY + 27 + 11 * mm) - _BOTTOM), _WIDE
    story: list[Flowable] = [NextPageTemplate("text")]
    for index, page in enumerate(pages):
        painter = _Maker(places, dark, make.charts) if index == 0 and dark else make
        blocks = painter.blocks(page, width if index == 0 else _WIDE, cover=index == 0)
        if index == 1:
            story.append(PageBreak())
        elif index == 2:  # Our view stands alone, unless its last lines leave most of a page empty
            story.append(CondPageBreak(_TALL * 0.5))
        elif index > 2 and sheets[index].id == "appendix":
            story.append(PageBreak())
        story += blocks
    buffer = io.BytesIO()
    document = BaseDocTemplate(buffer, pagesize=A4, title=f"{company}: {kind}", author="Fine Print", subject=footnote)
    document.addPageTemplates([PageTemplate("cover", [opening], onPage=first), PageTemplate("text", [text], onPage=later)])
    document.build(story)
    return buffer.getvalue()


def _places(pieces: list[Piece]) -> list[str]:
    return [found for piece in pieces if isinstance(piece, Node) for found in [*([piece.attributes["id"]] if "id" in piece.attributes else []), *_places(piece.children)]]
