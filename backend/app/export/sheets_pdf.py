"""The sheets of the report as a PDF, with reportlab only. The looks are those of the editor: see designs.py. The pages around the text are in covers.py.

Nothing here may fail on an edited report: long text flows on, a row taller than a page is split, and a lost link becomes plain words.
"""
from __future__ import annotations

import io
import logging
import os
import re
import unicodedata
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, FrameBreak, HRFlowable, KeepInFrame, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

from .charts import draw as draw_chart
from .charts import height_of
from .clean import Node, Piece, parse, words
from .designs import DESIGNS, DesignName, Palette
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

_PLAIN = str.maketrans({"\u2011": "-", "\u2010": "-", "\u2212": "-", "\u202f": " ", "\u2009": " ", "\u2002": " ", "\u2003": " ", "\u200c": "", "\u200d": "", "\ufe0f": "", "\t": " "})
_CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\uac00-\ud7a3]")
_SYMBOLS = set("≥≤≠≈→←↑↓∞√∑πΔΩμ")  # In the Symbol font, which reportlab finds by itself

_LEFT, _TOP, _BOTTOM = 18 * mm, 27 * mm, 24 * mm
_GAP = 10 * mm  # Between two columns of text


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

    def __init__(self, places: set[str], palette: Palette):
        self.places, self.palette = places, palette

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
        if look.back and not look.pill:  # A highlight is always light, and the words around it can be white
            look = replace(look, ink="#1a1d22")
        for font, run in _runs(text, faces, look.bold, look.italic):
            given = f'name="{font}"' + (f' color="{look.ink}"' if look.ink else "") + (f' backColor="{look.back}"' if look.back else "")
            run = f"<font {given}>{escape(run)}</font>"
            made.append(f"<u>{run}</u>" if look.under else run)
        whole = "".join(made)
        if look.link and (not look.link.startswith("#") or look.link[1:] in self.places):  # A place that was deleted can't be opened
            outside = not look.link.startswith("#")
            whole = f'<a href={quoteattr(look.link)}{f' color="{self.palette.link}"' if outside and not look.ink else ""}>{whole}</a>'
        return whole


# ------------------------------------------------------------------ blocks
_ALIGN = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT, "justify": TA_JUSTIFY}


class _Type:
    """The text styles of one kind of page."""

    def __init__(self, palette: Palette, cover_title: float):
        ink, soft, strong = (colors.HexColor(value) for value in (palette.ink, palette.soft, palette.strong))
        self.head = _HEAD if palette.serif else _BODY

        def style(size: float, leading: float, *, head: bool = False, ink=ink, bold: bool = False, **rest) -> ParagraphStyle:
            return ParagraphStyle("words", fontName=(self.head if head else _BODY)[bold, False], fontSize=size, leading=leading, textColor=ink, splitLongWords=1, allowWidows=0, allowOrphans=0, **rest)

        self.text = style(10, 14.2, spaceAfter=7)
        self.cell = style(9, 12.2)
        self.side = style(8.6, 11.8, ink=soft, spaceAfter=5)
        self.column = style(9, 12.5, ink=soft, spaceAfter=2)
        self.classes = {
            "lead": style(15, 20, head=True, ink=soft, spaceAfter=8), "call": style(13.5, 18, head=True, ink=strong, bold=True, spaceAfter=8), "num": style(24, 28, head=True, bold=palette.bold, spaceAfter=3),
            "cap": style(10, 13, bold=True, spaceBefore=9, spaceAfter=5), "note": style(8.2, 11, ink=soft, spaceBefore=1, spaceAfter=8), "rule": style(10, 14.2, ink=colors.HexColor(palette.rule_ink), backColor=colors.HexColor(palette.rule_back), borderPadding=(12, 13, 13, 13), leftIndent=13, rightIndent=13, spaceBefore=24, spaceAfter=22),
        }
        self.small_num = style(14.5, 18, head=True, bold=palette.bold, spaceAfter=2)  # Three or four numbers beside each other on the cover
        title = colors.HexColor(palette.title)
        self.h1, self.cover, self.h2, self.h3 = (style(size, leading, head=True, ink=title, bold=palette.bold, spaceAfter=after) for size, leading, after in ((29, 33, 6), (cover_title, cover_title * 41 / 37, 8), (20, 24, 8), (13.5, 17, 5)))


class _Heading(Paragraph):
    """A heading whose number can stand in a filled square."""
    badge = None  # Only on the first part, if a long heading is cut
    bar = None  # A fill behind the whole heading
    wide = 25.0

    def draw(self):
        if self.bar:
            self.canv.saveState()
            self.canv.setFillColor(colors.HexColor(self.bar))
            self.canv.rect(0, 0, self.width, self.height, stroke=0, fill=1)
            self.canv.restoreState()
        if self.badge:
            self.canv.saveState()
            self.canv.setFillColor(colors.HexColor(self.badge))
            self.canv.rect(0, self.height - 25, self.wide, 25, stroke=0, fill=1)
            self.canv.restoreState()
        super().draw()


class _Columns(Flowable):
    """Columns side by side that go on over the next page. reportlab's own tables can't split a cell well."""

    def __init__(self, columns: list[tuple[float, float, list[Flowable], bool]], shade: str):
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
                self.canv.setFillColor(colors.HexColor(self.shade))
                self.canv.rect(left, self.height - height, width, height, stroke=0, fill=1)
            for part, top, tall in placed:
                part.drawOn(self.canv, left + (12 if shaded else 0), self.height - top - tall)


class _ChartBox(Flowable):
    """A chart in the colours of its page."""

    def __init__(self, chart: Chart, width: float, palette: Palette):
        super().__init__()
        self.chart, self.width, self.height, self.palette = chart, width, height_of(chart), palette
        self.spaceBefore, self.spaceAfter = 4, 6

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        draw_chart(self.canv, self.chart, self.width, self.palette)


class _Maker:
    def __init__(self, places: set[str], palette: Palette, cover_title: float, tall: float, charts: dict[str, Chart] | None = None):
        self.charts = charts or {}
        self.text, self.palette, self.type, self.tall = _Words(places, palette), palette, _Type(palette, cover_title), tall

    def _paragraph(self, pieces: list[Piece], style: ParagraphStyle, *, align: str = "", lead: str | None = None, before: str = "", kind: type[Paragraph] = Paragraph, **rest) -> Paragraph:
        faces = _HEAD if style.fontName in _HEAD.values() else _BODY
        chosen = {**rest, **({"alignment": _ALIGN[align]} if align in _ALIGN else {})}
        plain = "".join(map(words, pieces))
        if len(_CJK.findall(plain)) * 3 > len(plain):
            chosen["wordWrap"] = "CJK"
        bold = chosen.get("fontName", style.fontName).endswith("Bold")
        return kind(before + self.text.markup(pieces, faces, _Look(bold=bold), lead), ParagraphStyle("made", parent=style, **chosen) if chosen else style)

    def blocks(self, pieces: list[Piece], width: float, base: ParagraphStyle | None = None, *, cover: bool = False, inside: bool = False) -> list[Flowable]:
        """inside: in a column, where a page can't be asked for."""
        made: list[Flowable] = []
        look, base = self.palette, base or self.type.text
        for index, piece in enumerate(pieces):
            if isinstance(piece, str):
                piece = Node("p", {}, [piece])
            follows = pieces[index + 1] if index + 1 < len(pieces) else None
            align = found[1] if (found := re.search(r"text-align:(\w+)", piece.attributes.get("style", ""))) else ""
            kind = piece.attributes.get("class", "")
            under = index and isinstance(pieces[index - 1], Node) and pieces[index - 1].tag in ("h1", "h2")  # The heading above has asked for room already
            room = [] if inside or under else [CondPageBreak((58 if isinstance(follows, Node) and (follows.tag in ("h3", "table") or "class" in follows.attributes) else 34) * mm)]
            if piece.tag == "h1":
                made.append(self._paragraph(piece.children, self.type.cover if cover else self.type.h1, align=align))
            elif piece.tag == "h2":
                number = piece.children[0] if piece.children and isinstance(piece.children[0], Node) and piece.children[0].tag == "span" and not piece.children[0].attributes else None
                rest = piece.children[1:] if number else piece.children
                if number and rest and isinstance(rest[0], str):
                    rest = [rest[0].lstrip(), *rest[1:]]
                badge = max(25.0, stringWidth(words(number).strip(), self.type.h2.fontName, self.type.h2.fontSize) + 14) if number else 0
                before = f'<bullet bulletIndent="{7 if look.badge else 0}" bulletFontName="{self.type.h2.fontName}" bulletFontSize="{self.type.h2.fontSize}" bulletColor="{look.ink if look.badge else look.strong}">{escape(words(number).strip())}</bullet>' if number else ""
                made += [*room, *([Spacer(1, 15)] if look.bar else [_Line(look.accent, look.thick, 17, 7)]), self._paragraph(rest, self.type.h2, align=align, before=before, kind=_Heading, **({"leftIndent": badge + 9 if look.badge else 26} if number else {"leftIndent": 9} if look.bar else {}), **({"textColor": colors.HexColor(look.bar_ink)} if look.bar else {}))]
                if number:
                    made[-1].badge, made[-1].wide = look.badge, badge
                made[-1].bar = look.bar
                made[-1].leads = True
            elif piece.tag == "h3":
                made += [*room, _Line(look.ink, 1, 9, 4), self._paragraph(piece.children, self.type.h3, align=align)]
                made[-1].leads = True
            elif piece.tag == "hr":
                made.append(_Line(look.line, 0.7, 4, 7) if base is self.type.side else _Line(look.accent, look.thick, 8, 12))
            elif piece.tag in ("ul", "ol"):
                made += self._list(piece, base)
            elif piece.tag == "table":
                tables = self._table(piece, width)
                asked = next((part for part in reversed(made[-5:]) if isinstance(part, CondPageBreak)), None)
                if asked and tables and isinstance(tables[0], Table):  # The title waits for the next page together with the first row
                    first = sum(tables[0]._rowHeights[:tables[0].repeatRows + 1])
                    asked.height = max(asked.height, min(first + 26 * mm, self.tall * 0.7))
                made += tables
            elif piece.tag == "div" and kind == "chart":
                if chart := self.charts.get(piece.attributes.get("data-chart", "")):  # A chart that this report doesn't have is left out
                    asked = next((part for part in reversed(made[-4:]) if isinstance(part, CondPageBreak)), None)
                    if asked:
                        asked.height = max(asked.height, height_of(chart) + 20 * mm)
                    made.append(_ChartBox(chart, width, look))
            elif piece.tag == "div" and kind == "side":
                made += self._side(piece, width)
            elif piece.tag == "div" and kind == "two2":
                parts = [part for part in piece.children if isinstance(part, Node)][:4]
                if width < 260 and len(parts) < 3:  # Too narrow for two columns
                    made += [block for part in parts for block in (*self.blocks(part.children, width, self.type.column, inside=True), Spacer(1, 9))]
                    continue
                beside = len(parts) if width >= 108 * len(parts) else 2 if width >= 200 else 1  # A narrow cover has one number on each row
                each, large = (width - 20 * (beside - 1)) / max(beside, 1), self.type.classes["num"]
                if len(parts) > 2:
                    self.type.classes["num"] = self.type.small_num
                for start in range(0, len(parts), max(beside, 1)):
                    made.append(_Columns([(index * (each + 20), each, self.blocks(part.children, each, self.type.column, inside=True), False) for index, part in enumerate(parts[start:start + beside])], look.shade))
                self.type.classes["num"] = large
            elif piece.tag in ("div", "aside"):
                made += self.blocks(piece.children, width, base, inside=inside)
            else:
                style = self.type.classes.get(kind, base)
                if kind == "cap":
                    made += room
                made.append(self._paragraph(piece.children, style, align=align, **({"textColor": colors.HexColor(look.ink)} if kind == "" and base is self.type.side and _bold(piece) else {})))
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
                made.append(self._paragraph(own, base, align=align, lead=self.palette.strong, before=bullet, leftIndent=left, spaceAfter=5))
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
        beside = _Columns([(0, width - narrow - 20, self.blocks(main, width - narrow - 20, inside=True), False), (width - narrow, narrow, self.blocks(box.children, narrow - 24, self.type.side, inside=True), True)], self.palette.shade)
        if beside._placed(beside.columns[1])[1] < self.tall * 0.75:
            return [beside]
        return [*self.blocks(main, width), Spacer(1, 6), _Columns([(0, width, self.blocks(box.children, width - 24, self.type.side, inside=True), True)], self.palette.shade)]

    def _table(self, piece: Node, width: float) -> list[Flowable]:
        look = self.palette
        parts = {part.tag: [row for row in part.children if isinstance(row, Node)] for part in piece.children if isinstance(part, Node)}
        head, body = parts.get("thead", []), parts.get("tbody", [])
        rows = [*head, *body]
        count = max((len(row.children) for row in rows), default=0)
        if not count:
            return []
        if count > 12:  # Too narrow for columns. Each row becomes a line of its own
            return [self._paragraph([text for cell in row.children for text in (words(cell), "  |  ")][:-1], self.type.text) for row in rows]
        given = [found and float(found[1]) for cell in (*rows[0].children, *[Node("td")] * (count - len(rows[0].children))) for found in [re.search(r"width:([\d.]+)%", cell.attributes.get("style", ""))]]
        left = max(100 - sum(filter(None, given)), 0) / max(given.count(None), 1)
        shares = [max(share or left, 60 / count) for share in given]
        widths = [width * share / sum(shares) for share in shares]
        small, side = self.type.cell, 6.0
        if width < 400:  # Half a landscape page: a narrow column is widened to its longest word, so that words and numbers aren't cut
            parts_of = [{word for row in rows for cell in row.children[index:index + 1] for word in words(cell).split()} for index in range(count)]
            need_of = lambda size, room: [max((stringWidth(word, "Helvetica-Bold", size) for word in found), default=0) + 2 * room + 1 for found in parts_of]  # noqa: E731
            size = small.fontSize
            while size > 6.4 and sum(need_of(size, side)) > width:  # Many columns: smaller letters, closer together
                size, side = size - 0.4, 3.0
            if size < small.fontSize:
                small = ParagraphStyle("small", parent=small, fontSize=size, leading=size * 1.3)
            least = [min(need, width * 0.4) for need in need_of(size, side)]
            spare = sum(max(now - need, 0) for now, need in zip(widths, least))
            lacking = sum(max(need - now, 0) for now, need in zip(widths, least))
            if lacking and spare >= lacking:
                widths = [need if now < need else now - (now - need) * lacking / spare for now, need in zip(widths, least)]
        cells = []
        for index, row in enumerate(rows):
            line: list[Any] = []
            for cell in row.children:
                align = found[1] if (found := re.search(r"text-align:(\w+)", cell.attributes.get("style", ""))) else ""
                place = row.attributes.get("id") if not line else None
                named = index < len(head) or cell.tag == "th"
                line.append(self._paragraph(cell.children, small, align=align, before=f'<a name="{place}"/>' if place else "", **({"fontName": "Helvetica-Bold"} if named else {}), **({"textColor": colors.HexColor(look.head_ink)} if index < len(head) else {})))
            cells.append(line + [""] * (count - len(line)))
        repeat = len(head) if len(head) < len(rows) and len(head) <= 3 else 0

        def made(lines: list[list[Any]], top: int) -> Table:
            table = Table(lines, colWidths=widths, repeatRows=top, splitInRow=0, spaceAfter=10, hAlign="LEFT")
            first = len(head) if lines[0] is cells[0] else 0
            table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), side), ("RIGHTPADDING", (0, 0), (-1, -1), side), ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5), ("LINEBELOW", (0, first), (-1, -1), 0.6, colors.HexColor(look.line)),
                                      *([("ROWBACKGROUNDS", (0, first), (-1, -1), [None, colors.HexColor(look.zebra)])] if look.zebra and len(lines) > first else []),
                                      *([("BACKGROUND", (0, 0), (-1, first - 1), colors.HexColor(look.head_back)) if look.head_back else ("LINEBELOW", (0, first - 1), (-1, first - 1), 1.5, colors.HexColor(look.ink))] if first else [])]))
            table.wrap(width, self.tall)
            return table

        whole = made(cells, repeat)
        tops = sum(whole._rowHeights[:repeat])
        if tops > self.tall / 3:  # A heading this tall would leave no room under it on the next page
            whole.repeatRows = repeat = 0
            tops = 0
        large = [index >= repeat and height + tops > self.tall - 12 for index, height in enumerate(whole._rowHeights)]
        if not any(large):
            return [whole]  # A row moves to the next page whole
        if not repeat or len(cells) == repeat + 1:
            whole.splitInRow = 1
            return [whole]
        # Only a row that is taller than a page is cut. In one table with the others, they could be cut too
        groups: list[tuple[bool, list[list[Any]]]] = []
        for index in range(repeat, len(cells)):
            if not groups or large[index] or groups[-1][0]:
                groups.append((large[index], []))
            groups[-1][1].append(cells[index])
        tables = [made([*cells[:repeat], *lines], repeat) for _, lines in groups]
        for (cut, _), table in zip(groups, tables):
            table.splitInRow, table.spaceAfter = int(cut), 0
        tables[-1].spaceAfter = 10
        return tables


class _Line(HRFlowable):
    """A rule that stays with the heading under it."""
    leads = True

    def __init__(self, colour: str, thick: float, before: float, after: float):
        super().__init__(width="100%", thickness=thick, color=colors.HexColor(colour), spaceBefore=before, spaceAfter=after, lineCap="butt")


def _bold(piece: Node) -> bool:
    return any(isinstance(child, Node) and child.tag in ("b", "strong") for child in piece.children)


# ------------------------------------------------------------------ single lines, for the page around the text
def fit(text: str, width: float, size: float, most: int, bold: bool = True, faces: dict = _HEAD) -> list[str]:
    """Lines of at most this width. What doesn't fit ends with a mark."""
    lines, now = [], ""
    for word in text.split():
        trial = f"{now} {word}".strip()
        if now and wide_of(trial, size, faces, bold) > width:
            lines.append(now)
            now = word
        else:
            now = trial
    lines = [*lines, now]
    if len(lines) > most:
        lines = [*lines[:most - 1], f"{lines[most - 1]} …"]
    for index, line in enumerate(lines):
        while len(line) > 2 and wide_of(line, size, faces, bold) > width:
            line = line[:-2].rstrip() + "…"
        lines[index] = line
    return lines


def wide_of(text: str, size: float, faces: dict, bold: bool) -> float:
    return sum(stringWidth(run, font, size) for font, run in _runs(text, faces, bold, False))


def write(canvas, x: float, y: float, text: str, size: float, *, bold: bool = False, faces: dict = _BODY, right: bool = False) -> float:
    """One line of any script. Returns its width."""
    wide = wide_of(text, size, faces, bold)
    at = x - wide if right else x
    for font, run in _runs(text, faces, bold, False):
        canvas.setFont(font, size)
        canvas.drawString(at, y, run)
        at += stringWidth(run, font, size)
    return wide


def make_sheets_pdf(sheets: list[Sheet], *, company: str, kind: str, verdict: str, day: str, footnote: str, review_status: str, design: DesignName = "house", charts: list[Chart] | None = None) -> bytes:
    from .covers import Around  # It uses the helpers above

    look, pages = DESIGNS[design], [parse(sheet.html) for sheet in sheets]
    width, height = look.size
    wide, tall = width - 2 * _LEFT, height - _TOP - _BOTTOM  # One page of text
    places = {found for page in pages for found in _places(page)}
    make = partial(_Maker, places, cover_title=look.cover_title, tall=tall, charts={chart.id: chart for chart in charts or []})
    on_cover, on_view, on_text = make(look.cover), make(look.view or look.page), make(look.page)
    if not any(review_status.casefold() in words(piece).casefold() for page in pages for piece in page):
        footnote = f"{footnote} {review_status}."  # Someone deleted it beside the ratios
    around = Around(design, company=company, kind=kind, verdict=verdict, day=day, footnote=footnote)

    def frame(left: float, top: float, across: float, end: float | None = None) -> Frame:
        low = _BOTTOM if end is None else height - end
        return Frame(left, low, across, height - top - low, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    half = (wide - _GAP) / 2 if look.wide else wide  # A landscape page has two columns
    left, top, across = around.room
    story: list[Flowable] = [NextPageTemplate("more")]  # A very long name or decision goes on over the next page
    for index, page in enumerate(pages):
        if index == 1:
            story += [NextPageTemplate("view"), PageBreak(), NextPageTemplate("view_more")]
            if look.picture:
                story += _pictured_view(on_view, page, around, tall, height)
                continue
        elif index == 2:  # Our view stands alone, unless its last lines leave most of a page empty
            story += [NextPageTemplate("text"), PageBreak() if look.view or look.wide or (look.picture and not around.goes_on) else CondPageBreak(tall * 0.5)]
        elif index > 2 and sheets[index].id == "appendix":
            story.append(PageBreak())
        if index == 1 and (look.view or look.wide) and (fitted := _on_one_page(on_view.blocks(page, wide, inside=True), wide, tall)):
            story.append(fitted)
            continue
        if index == 0 and around.numbers and (at := max((place for place, piece in enumerate(page) if isinstance(piece, Node) and piece.tag == "hr"), default=0)):
            story += [*on_cover.blocks(page[:at], across, cover=True, inside=True), FrameBreak(), *make(look.numbers).blocks(page[at:], around.numbers[2], cover=True, inside=True)]
            continue
        story += (on_cover if index == 0 else on_view if index == 1 else on_text).blocks(page, across if index == 0 else wide if index == 1 else half, cover=index == 0)
    buffer = io.BytesIO()
    document = BaseDocTemplate(buffer, pagesize=look.size, title=f"{company}: {kind}", author="Fine Print", subject=footnote)
    document.addPageTemplates([
        PageTemplate("cover", [frame(left, top, across, around.upper_end), *([frame(around.numbers[0], around.numbers[1], around.numbers[2])] if around.numbers else [])], onPage=around.cover),
        PageTemplate("more", [frame(left, _TOP, across)], onPage=around.more),
        PageTemplate("view", [frame(*around.view_room)], onPage=around.view),
        PageTemplate("view_more", [frame(_LEFT, _TOP, wide)], onPage=around.view_more),
        PageTemplate("text", [frame(_LEFT, _TOP, half), *([frame(_LEFT + half + _GAP, _TOP, half)] if look.wide else [])], onPage=around.text),
    ])
    document.build(story)
    return buffer.getvalue()


def _pictured_view(make: _Maker, page: list[Piece], around: Any, tall: float, height: float) -> list[Flowable]:
    """Our view under or beside a photo. The photo gets smaller first, then the text a little. If that isn't enough, the text goes on over the next page."""
    wide = around.view_sizes[3]
    content = make.blocks(page, wide, inside=True)
    title = content[:1] if page and isinstance(page[0], Node) and page[0].tag == "h1" else []
    rest = content[len(title):]
    high = title[0].wrap(wide, 10**6)[1] if title else 0.0
    left, top, _, gap = around.fit_view(high, _tall_of(rest, wide))
    around.view_room = (left, top, wide)
    room = height - top - _BOTTOM - (high + gap if title else 0)
    if title:
        title[0].style = ParagraphStyle("title", parent=title[0].style, spaceAfter=gap)
    needed = _tall_of(rest, wide)
    if room < needed <= room * 1.2:
        return [*title, KeepInFrame(wide, room - 1, rest, mode="shrink")]
    around.goes_on = needed > room
    return [*title, *make.blocks(page[len(title):], wide)] if around.goes_on else content


def _tall_of(content: list[Flowable], wide: float) -> float:
    needed = after = 0.0
    for index, part in enumerate(content):
        needed += max(after, part.getSpaceBefore() if index else 0) + part.wrap(wide, 10**6)[1]
        after = part.getSpaceAfter()
    return needed


def _on_one_page(content: list[Flowable], wide: float, tall: float) -> KeepInFrame | None:
    """Our view, made up to a sixth smaller if its last lines would need a page of their own. None: it fits already, or it is too long for that."""
    needed = _tall_of(content, wide)
    return KeepInFrame(wide, tall, content, mode="shrink") if tall - 30 < needed <= tall * 1.2 else None


def _places(pieces: list[Piece]) -> list[str]:
    return [found for piece in pieces if isinstance(piece, Node) for found in [*([piece.attributes["id"]] if "id" in piece.attributes else []), *_places(piece.children)]]
