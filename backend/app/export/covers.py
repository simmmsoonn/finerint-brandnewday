"""The pages around the text of a report PDF, for each design: the cover, the line at the top and the note at the foot."""
from __future__ import annotations

import logging
from functools import lru_cache

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader

from .designs import DESIGNS, PHOTOS, DesignName, Palette
from .sheets_pdf import _BODY, _HEAD, _LEFT, fit, wide_of, write

log = logging.getLogger("finerint")
_TOWERS = "h50 V240 h46 v90 h30 V200 h52 v130 h26 v-60 h40 v60 h22 V130 l24,-26 l24,26 v200 h30 v-90 h58 v90 h24 V180 h44 v150 h34 v-74 h48 v74 h26 V214 h50 v116 h40 v-50 h44 v50 h52 v140 H0"


def _towers() -> list[tuple[float, float]]:
    x, y = 0.0, 330.0
    points = [(x, y)]
    for step in _TOWERS.split():
        kind, values = step[0], [float(value) for value in step[1:].split(",")]
        x, y = {"h": (x + values[0], y), "H": (values[0], y), "v": (x, y + values[0]), "V": (x, values[0]), "l": (x + values[0], y + values[-1])}[kind]
        points.append((x, y))
    return points


@lru_cache(maxsize=None)
def _photo(name: str) -> ImageReader:
    return ImageReader(str(PHOTOS / f"{name}.jpg"))


class Around:
    """Draws everything that isn't the text itself. "room" is where the cover's own text goes: (left, distance from the top, width)."""

    def __init__(self, name: DesignName, *, company: str, kind: str, verdict: str, day: str, footnote: str):
        self.name, self.design = name, DESIGNS[name]
        self.company, self.kind, self.day, self.footnote = company, kind, day, footnote
        self.label, _, decision = verdict.partition(": ") if ": " in verdict.split(" (")[0] else ("Decision", "", verdict)
        self.decision, _, scope = decision.removesuffix(")").partition(" (")  # "Analysis result: Lend (covers the borrower only, …)"
        self.scope = scope[:1].upper() + scope[1:]
        self.width, self.height = self.design.size
        self.wide = self.width - 2 * _LEFT
        self.sky = self.width * 470 / 760  # Our own cover picture keeps its proportions
        tall = self.height
        self.room = {
            "house": (_LEFT, self.sky + 27 + 11 * mm, self.wide),
            "nightline": (_LEFT, tall * 0.56, self.wide),
            "broadsheet": (_LEFT + 172, 45 * mm + self._print_tall() + 16, self.wide - 172),
            "mosaic": (_LEFT, tall * 0.5 + 11 * mm, self.wide),
            "gallery": (12 * mm, 84 * mm, self.width * 0.44 - 24 * mm),
            "panorama": (_LEFT, tall * 0.46 + 9 * mm, self.width * 0.56 - _LEFT - 10 * mm),
            "orbit": (_LEFT, tall * 0.645, self.wide),
        }[name]

    # -------------------------------------------------------------- small parts
    def _print_tall(self) -> float:
        return self.wide * 0.5

    @staticmethod
    def _box(canvas, colour: str, x: float, y: float, width: float, height: float) -> None:
        canvas.setFillColor(colors.HexColor(colour))
        canvas.rect(x, y, width, height, stroke=0, fill=1)

    def _paper(self, canvas, palette: Palette) -> None:
        if palette.paper != "#ffffff":
            self._box(canvas, palette.paper, 0, 0, self.width, self.height)

    def _picture(self, canvas, x: float, y: float, width: float, height: float) -> None:
        """The design's photo, cut to fill this place."""
        try:
            photo = _photo(self.name)
            across, down = photo.getSize()
        except Exception as error:  # A missing or broken photo never fails a report. The place is then one plain colour
            log.warning("The cover photo of %s can't be used: %s", self.name, type(error).__name__)
            return self._box(canvas, self.design.cover.paper if self.design.cover.dark else self.design.cover.title, x, y, width, height)
        scale = max(width / across, height / down)
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(x, y, width, height)
        canvas.clipPath(clip, stroke=0, fill=0)
        canvas.drawImage(photo, x + (width - across * scale) / 2, y + (height - down * scale) / 2, across * scale, down * scale)
        canvas.restoreState()

    def _foot(self, canvas, document, palette: Palette, *, left: float = _LEFT, wide: float | None = None) -> None:
        lines = [self.footnote] if wide is None else fit(self.footnote, wide, 7.8, 4, False, _BODY)
        rise = 3.5 * mm * (len(lines) - 1)
        canvas.setFillColor(colors.HexColor(palette.soft))
        write(canvas, left, 14.5 * mm + rise, "Draft recommendation. Not advice.", 7.8, bold=True)
        for index, line in enumerate(lines):
            write(canvas, left, 11 * mm + rise - index * 3.5 * mm, line, 7.8)
        write(canvas, left + (self.wide if wide is None else wide), 14.5 * mm + rise, str(document.page), 7.8, right=True)

    def _stamp(self, canvas, left: float, *, low: float | None = None, high: float | None = None, back: str | None, ink: str, most: float, size: float = 24, least: float = 90, pad: float = 24) -> None:
        """The decision in its coloured box. The box stands on "low" or hangs from "high", and grows with its words."""
        head = _HEAD if self.design.cover.serif else _BODY
        big, small = fit(self.decision, most - 2 * pad, size, 3), fit(self.scope, most - 2 * pad, 10, 3, False, _BODY) if self.scope else []
        if head is _BODY:
            big = fit(self.decision, most - 2 * pad, size, 3, True, _BODY)
        step = size * 28 / 24
        wide = max([*(wide_of(line, size, head, True) for line in big), *(wide_of(line, 10, _BODY, False) for line in small), least]) + 2 * pad
        tall = 44 + step * len(big) + (14 * len(small) + 3 if small else 0)
        low = high - tall if low is None else low
        if back:
            self._box(canvas, back, left, low, wide, tall)
        canvas.setFillColor(colors.HexColor(ink))
        y = low + tall - 27
        write(canvas, left + pad, y, self.label, 10)
        for line in big:
            y -= step
            write(canvas, left + pad, y, line, size, bold=True, faces=head)
        for index, line in enumerate(small):
            y -= 14 if index else 17
            write(canvas, left + pad, y, line, 10)

    def _top_line(self, canvas, ink: str) -> None:
        canvas.setFillColor(colors.HexColor(ink))
        write(canvas, _LEFT, self.height - 17 * mm, self.kind, 11, bold=True)
        write(canvas, _LEFT + self.wide, self.height - 17 * mm, self.day, 11, right=True)

    # -------------------------------------------------------------- the cover
    def cover(self, canvas, document) -> None:
        canvas.saveState()
        getattr(self, f"_{self.name}")(canvas, document)
        canvas.restoreState()

    def _house(self, canvas, document) -> None:
        width, height, sky, scale = self.width, self.height, self.sky, self.width / 760
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(0, height - sky, width, sky)
        canvas.clipPath(clip, stroke=0, fill=0)
        self._box(canvas, "#1a1d22", 0, height - sky, width, sky)
        canvas.setFillColor(colors.HexColor("#b93a17"))
        canvas.circle(560 * scale, height - 250 * scale, 82 * scale, stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor("#3a4049"))
        city = canvas.beginPath()
        for index, (x, y) in enumerate(_towers()):
            (city.lineTo if index else city.moveTo)(x * scale, height - y * scale)
        city.close()
        canvas.drawPath(city, stroke=0, fill=1)
        self._box(canvas, "#262b32", 0, height - sky, width, 98 * scale)
        canvas.restoreState()
        self._top_line(canvas, "#ffffff")
        self._stamp(canvas, _LEFT, low=height - sky - 27, back="#b93a17", ink="#ffffff", most=self.wide)
        self._foot(canvas, document, self.design.page)

    def _nightline(self, canvas, document) -> None:
        self._picture(canvas, 0, 0, self.width, self.height)
        self._top_line(canvas, "#ffffff")
        self._stamp(canvas, _LEFT, low=self.height * 0.455, back="#d63f24", ink="#ffffff", most=self.wide)
        self._foot(canvas, document, self.design.cover)

    def _broadsheet(self, canvas, document) -> None:
        look, high, right = self.design.page, self.height, _LEFT + self.wide
        self._paper(canvas, look)
        self._box(canvas, look.ink, _LEFT, high - 16 * mm, self.wide, 3)
        canvas.setFillColor(colors.HexColor(look.strong))
        write(canvas, _LEFT, high - 29 * mm, fit(self.kind, self.wide, 36, 1)[0], 36, bold=True, faces=_HEAD)
        self._box(canvas, look.ink, _LEFT, high - 34 * mm, self.wide, 0.8)
        canvas.setFillColor(colors.HexColor(look.ink))
        write(canvas, _LEFT, high - 38.5 * mm, fit(self.company, self.wide - 130, 9.5, 1)[0], 9.5, bold=True, faces=_HEAD)
        write(canvas, right, high - 38.5 * mm, self.day, 9.5, faces=_HEAD, right=True)
        self._box(canvas, look.ink, _LEFT, high - 41 * mm, self.wide, 0.8)
        tall = self._print_tall()
        self._picture(canvas, _LEFT, high - 45 * mm - tall, self.wide, tall)
        self._stamp(canvas, _LEFT, high=high - 45 * mm - tall, back=None, ink=look.strong, most=160, pad=0)
        self._box(canvas, look.ink, _LEFT + 160, high - 45 * mm - tall - 16 - 190, 0.8, 190)
        self._foot(canvas, document, look)

    def _mosaic(self, canvas, document) -> None:
        width, half, quarter, side = self.width, self.height / 2, self.height / 4, self.width * 2 / 3
        self._paper(canvas, self.design.cover)
        self._picture(canvas, 0, half, side, half)
        self._box(canvas, "#f6b31b", side, half + quarter, width - side, quarter)
        self._box(canvas, "#0b7d70", side, half, width - side, quarter)
        self._stamp(canvas, side, high=self.height - 4 * mm, back=None, ink="#0c2b2a", most=width - side, pad=16)
        canvas.setFillColor(colors.white)
        for index, line in enumerate(fit(self.kind, width - side - 32, 13, 3, True, _BODY)):
            write(canvas, side + 16, half + quarter - 32 - index * 17, line, 13, bold=True)
        write(canvas, side + 16, half + 20, self.day, 10)
        self._foot(canvas, document, self.design.cover)

    def _gallery(self, canvas, document) -> None:
        side, left, across = self.width * 0.44, self.room[0], self.room[2]
        self._box(canvas, self.design.cover.paper, 0, 0, side, self.height)
        self._picture(canvas, side, 0, self.width - side, self.height)
        canvas.setFillColor(colors.white)
        for index, line in enumerate(fit(self.kind, across, 11, 2, True, _BODY)):
            write(canvas, left, self.height - 17 * mm - index * 14, line, 11, bold=True)
        canvas.setFillColor(colors.HexColor(self.design.cover.soft))
        write(canvas, left, self.height - 28 * mm, self.day, 10)
        self._stamp(canvas, 0, high=self.height - 35 * mm, back="#b14e14", ink="#ffffff", most=side + 22 * mm, size=20, least=side - left, pad=left)
        self._foot(canvas, document, self.design.cover, left=left, wide=across)

    def _panorama(self, canvas, document) -> None:
        sky = self.height * 0.46
        self._picture(canvas, 0, self.height - sky, self.width, sky)
        self._box(canvas, "#f0a830", 0, self.height - sky - 4, self.width, 4)
        self._top_line(canvas, "#ffffff")
        self._stamp(canvas, self.width * 0.56, high=self.height - sky + 30, back="#0f4d43", ink="#ffffff", most=self.width * 0.44 - _LEFT, least=170)
        self._foot(canvas, document, self.design.page)

    def _orbit(self, canvas, document) -> None:
        self._picture(canvas, 0, 0, self.width, self.height)
        self._top_line(canvas, "#ffffff")
        self._stamp(canvas, _LEFT, low=self.height * 0.375, back="#c8982e", ink="#12372a", most=self.wide, size=20)
        self._foot(canvas, document, self.design.cover)

    # -------------------------------------------------------------- the other pages
    def more(self, canvas, document) -> None:
        """Where a cover with very much text goes on."""
        if self.name == "house":
            return self.text(canvas, document)
        canvas.saveState()
        self._paper(canvas, self.design.cover)
        self._foot(canvas, document, self.design.cover)
        canvas.restoreState()

    def view(self, canvas, document) -> None:
        self._page(canvas, document, self.design.view or self.design.page)

    def text(self, canvas, document) -> None:
        self._page(canvas, document, self.design.page)

    def _page(self, canvas, document, look: Palette) -> None:
        canvas.saveState()
        self._paper(canvas, look)
        width, height, right = self.width, self.height, _LEFT + self.wide
        bar = 4.2 * mm
        if self.name in ("house", "panorama"):
            self._box(canvas, look.accent, 0, height - bar, width, bar)
        elif self.name == "mosaic":
            for colour, start, end in (("#0c3b3a", 0, 4), ("#0b7d70", 4, 5), ("#f6b31b", 5, 6)):
                self._box(canvas, colour, width * start / 6, height - bar, width * (end - start) / 6, bar)
        elif self.name == "gallery":
            self._box(canvas, "#d96b2b", 0, 0, 8 * mm, height)
        elif self.name == "orbit":
            right -= 24 * mm
            for radius, colour, thick in ((17, "#c8982e", 1.4), (23, "#d8b869", 0.9), (29, "#ead9ab", 0.7)):
                canvas.setStrokeColor(colors.HexColor(colour))
                canvas.setLineWidth(thick)
                canvas.circle(width - 4 * mm, height - 2 * mm, radius * mm * 0.8, stroke=1, fill=0)
        else:
            self._box(canvas, look.ink, _LEFT, height - 17.5 * mm, self.wide, 1.4)
        canvas.setFillColor(colors.HexColor(look.ink))
        side = right - _LEFT - wide_of(self.kind, 8.4, _BODY, False) - 20
        name = fit(self.company, side * 0.6, 8.4, 1, True, _BODY)[0]
        wide = write(canvas, _LEFT, height - 13.5 * mm, name, 8.4, bold=True)
        canvas.setFillColor(colors.HexColor(look.soft))
        write(canvas, _LEFT + wide + 7, height - 13.5 * mm, fit(self.decision, side - wide, 8.4, 1, False, _BODY)[0], 8.4)
        write(canvas, right, height - 13.5 * mm, self.kind, 8.4, right=True)
        self._foot(canvas, document, look)
        canvas.restoreState()
