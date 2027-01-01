"""Draws the charts of a report (O13, O15). One drawing serves the PDF and the Word file, so both show the same figures. The web page draws the same data itself.

Every mark has its exact value beside it, and no meaning rests on a colour alone.
"""
from __future__ import annotations

import io
from typing import TYPE_CHECKING

import pypdfium2
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from .record import Chart

if TYPE_CHECKING:
    from .designs import Palette

_BAR, _GAP = 17, 15


def number(value: float, places: int) -> str:
    return f"{value:,.{places}f}".replace("-", "−")


def bar_colour(look: "Palette") -> str:
    """The body of a bar: between the ink and the paper, so the dark mark on it is easy to see."""
    mix = lambda one, two: f"{round(int(one, 16) * 0.38 + int(two, 16) * 0.62):02x}"  # noqa: E731
    return "#" + "".join(mix(look.ink[place:place + 2], look.paper[place:place + 2]) for place in (1, 3, 5))


def height_of(chart: Chart) -> float:
    return 46 + len(chart.ranges) * 46 if chart.kind == "range" else 176


def _text(canvas: Canvas, x: float, y: float, text: str, size: float = 8, *, bold: bool = False, side: str = "left", font: str = "Helvetica") -> None:
    canvas.setFont(f"{font}-Bold" if bold else font, size)
    {"left": canvas.drawString, "right": canvas.drawRightString, "center": canvas.drawCentredString}[side](x, y, text)


def _fit(text: str, width: float, size: float) -> str:
    while len(text) > 3 and stringWidth(text, "Helvetica", size) > width:
        text = text[:-2].rstrip() + "…"
    return text


def draw(canvas: Canvas, chart: Chart, width: float, look: "Palette") -> None:
    """From the lower left corner of the canvas, `width` wide and height_of(chart) high."""
    (_ranges if chart.kind == "range" else _bars)(canvas, chart, width, height_of(chart), look)


def _ranges(canvas: Canvas, chart: Chart, width: float, tall: float, look: "Palette") -> None:
    left, right = 132.0, width - 34
    values = [value for row in chart.ranges for value in (row.low, row.high)] + ([chart.line] if chart.line is not None else [])
    low, high = min(values), max(values)
    room = (high - low) * 0.06 or abs(high) * 0.1 or 1
    low, high = low - room, high + room
    at = lambda value: left + (value - low) / (high - low) * (right - left)  # noqa: E731
    ink, accent, soft = colors.HexColor(look.ink), colors.HexColor(look.strong), colors.HexColor("#555a63")
    for index, row in enumerate(chart.ranges):
        y = tall - 62 - index * 46
        canvas.setFillColor(ink)
        _text(canvas, 0, y + 5, _fit(row.label, left - 30, 8.5), 8.5, bold=False)
        canvas.setFillColor(colors.HexColor(bar_colour(look)))
        canvas.rect(at(row.low), y, max(at(row.high) - at(row.low), 1), _BAR, stroke=0, fill=1)
        canvas.setFillColor(ink)
        canvas.rect(at(row.middle) - 1.4, y - 3, 2.8, _BAR + 6, stroke=0, fill=1)
        _text(canvas, at(row.low) - 4, y + 5, number(row.low, chart.places), 8, side="right")
        _text(canvas, at(row.high) + 4, y + 5, number(row.high, chart.places), 8)
        _text(canvas, at(row.middle), y + _BAR + 7, number(row.middle, chart.places), 8, bold=True, side="center")
    if chart.line is not None:
        x = at(chart.line)
        canvas.setStrokeColor(accent)
        canvas.setLineWidth(1.3)
        canvas.setDash(4, 2.5)
        canvas.line(x, 6, x, tall - 16)
        canvas.setDash()
        canvas.setFillColor(accent)
        label = f"{chart.line_label}: {number(chart.line, chart.places)}"
        wide = stringWidth(label, "Helvetica-Bold", 8.5)
        _text(canvas, min(max(x - wide / 2, 0), width - wide), tall - 11, label, 8.5, bold=True)
    canvas.setFillColor(soft)


def _bars(canvas: Canvas, chart: Chart, width: float, tall: float, look: "Palette") -> None:
    values = [value for bars in chart.bars for value in bars.values if value is not None] + ([chart.line] if chart.line is not None else [])
    top, bottom = max([*values, 0]), min([*values, 0])
    low, high = 28.0, tall - 34
    scale = (high - low - (12 if bottom < 0 else 0)) / ((top - bottom) or 1)
    zero = low + (12 if bottom < 0 else 0) - bottom * scale
    ink, soft = colors.HexColor(look.ink), colors.HexColor("#555a63")
    fills = [colors.HexColor(look.ink), colors.HexColor(bar_colour(look)), colors.HexColor(look.strong)]
    each = width / max(len(chart.labels), 1)
    wide = min(54.0, each * 0.72 / max(len(chart.bars), 1))
    for group, label in enumerate(chart.labels):
        middle = each * (group + 0.5)
        canvas.setFillColor(ink)
        _text(canvas, middle, 8, _fit(label, each - 6, 8), 8, side="center")
        for place, bars in enumerate(chart.bars):
            value = bars.values[group]
            x = middle + (place - len(chart.bars) / 2) * wide
            if value is None:
                canvas.setFillColor(soft)
                _text(canvas, x + wide / 2, zero + 3, "Not found", 6.5, side="center")
                continue
            canvas.setFillColor(fills[place % 3])
            canvas.rect(x + 1.5, min(zero, zero + value * scale), wide - 3, abs(value * scale), stroke=0, fill=1)
            canvas.setFillColor(ink)
            _text(canvas, x + wide / 2, zero + value * scale + (4 if value >= 0 else -10), number(value, chart.places), 8, bold=True, side="center")
    canvas.setStrokeColor(soft)
    canvas.setLineWidth(0.7)
    canvas.line(0, zero, width, zero)
    if chart.line is not None:
        y = zero + chart.line * scale
        canvas.setStrokeColor(colors.HexColor(look.strong))
        canvas.setLineWidth(1.3)
        canvas.setDash(4, 2.5)
        canvas.line(0, y, width, y)
        canvas.setDash()
        canvas.setFillColor(colors.HexColor(look.strong))
        _text(canvas, width, tall - 11, f"- - -  {chart.line_label}: {number(chart.line, chart.places)}", 8.5, bold=True, side="right")
    if len(chart.bars) > 1:
        x = 0.0
        for place, bars in enumerate(chart.bars):
            canvas.setFillColor(fills[place % 3])
            canvas.rect(x, tall - 13, 9, 9, stroke=0, fill=1)
            canvas.setFillColor(ink)
            _text(canvas, x + 13, tall - 12, bars.name, 8.5)
            x += 30 + stringWidth(bars.name, "Helvetica", 8.5)


def picture(chart: Chart, look: "Palette", width: float = 480) -> tuple[bytes, float]:
    """(a PNG for the Word file, its height for that width). It is the same drawing as in the PDF."""
    tall, buffer = height_of(chart), io.BytesIO()
    canvas = Canvas(buffer, pagesize=(width, tall))
    if look.paper != "#ffffff":
        canvas.setFillColor(colors.HexColor(look.paper))
        canvas.rect(0, 0, width, tall, stroke=0, fill=1)
    draw(canvas, chart, width, look)
    canvas.save()
    document = pypdfium2.PdfDocument(buffer.getvalue())
    try:
        made = io.BytesIO()
        document[0].render(scale=3).to_pil().save(made, format="PNG", optimize=True)
    finally:
        document.close()
    return made.getvalue(), tall
