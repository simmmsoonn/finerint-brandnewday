"""The looks a report can have: our own, and the six templates in frontend/sample_report_output (Template_1 to Template_6). The content is the same in each.

The editor draws the same looks with frontend/src/styles/designs.css, so a change here needs the same change there.
The cover photos are CC0. Their sources are in frontend/sample_report_output/photo-sources.md.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, get_args

from reportlab.lib.pagesizes import A4, landscape

DesignName = Literal["house", "nightline", "broadsheet", "mosaic", "gallery", "panorama", "orbit"]
PHOTOS = Path(__file__).with_name("photos")


@dataclass(frozen=True)
class Palette:
    """The colours of one kind of page. "serif" is for headings only."""
    ink: str = "#1a1d22"
    soft: str = "#555a63"
    accent: str = "#b93a17"  # Rules
    strong: str = "#b93a17"  # Words in colour: numbers, the decision, and the first words of a point
    title: str = "#1a1d22"
    line: str = "#b9bcc4"
    shade: str = "#eeeef1"
    paper: str = "#ffffff"
    link: str = "#8f2d12"
    rule_back: str = "#b93a17"
    rule_ink: str = "#ffffff"
    head_back: str | None = "#1a1d22"  # Table headings. None: no fill, with a line under them
    head_ink: str = "#ffffff"
    zebra: str | None = None
    badge: str | None = None  # A filled square behind the number of a part
    serif: bool = True
    dark: bool = False  # Light words on a dark page


@dataclass(frozen=True)
class Design:
    page: Palette
    cover: Palette
    view: Palette | None = None  # "Our view", if it looks different from the other pages
    wide: bool = False  # Landscape
    cover_title: float = 37  # Size of the company's name

    @property
    def size(self) -> tuple[float, float]:
        return landscape(A4) if self.wide else A4


def _dark(page: Palette, paper: str, **rest) -> Palette:
    """Light words on a dark page, in the same family of colours."""
    return replace(page, **{"ink": "#ffffff", "title": "#ffffff", "soft": "#c5cedf", "line": "#56617a", "shade": paper, "paper": paper, "link": "#ffffff", "head_back": None, "head_ink": "#ffffff", "zebra": None, "dark": True, **rest})


_NIGHT = Palette(ink="#0b1526", soft="#56617a", accent="#0b1526", strong="#cc3a20", title="#0b1526", line="#d3d9e3", shade="#eff2f7", link="#9c2b16", rule_back="#d63f24", head_back=None, head_ink="#0b1526", serif=False)
_BROAD = Palette(ink="#1e1a17", soft="#6a5e54", accent="#1e1a17", strong="#9b1b30", title="#1e1a17", line="#d9c9b6", shade="#f8e9d9", paper="#fff5ea", link="#9b1b30", rule_back="#9b1b30", head_back=None, head_ink="#1e1a17")
_MOSAIC = Palette(ink="#0c2b2a", soft="#4c6462", accent="#0b7d70", strong="#0b6b62", title="#0c3b3a", line="#cfddd8", shade="#e9f2ee", link="#0b6b62", rule_back="#0c3b3a", head_back="#0c3b3a", zebra="#f1f6f3", badge="#f6b31b", serif=False)
_GALLERY = Palette(ink="#2b1b22", soft="#6f5b62", accent="#4a1631", strong="#b14e14", title="#4a1631", line="#ddd2cf", shade="#f8f1ec", link="#b14e14", rule_back="#4a1631", head_back=None, head_ink="#2b1b22", serif=False)
_PANORAMA = Palette(ink="#15231f", soft="#53645e", accent="#0f4d43", strong="#0f6b5b", title="#0f4d43", line="#d2ddd8", shade="#f0f5f2", link="#0f6b5b", rule_back="#0f4d43", head_back="#e3eee9", head_ink="#15231f", serif=False)
_ORBIT = Palette(ink="#1a2420", soft="#5d665f", accent="#c8982e", strong="#8a6410", title="#12372a", line="#d9d6c8", shade="#f5f2e7", link="#8a6410", rule_back="#12372a", head_back=None, head_ink="#1a2420")

DESIGNS: dict[str, Design] = {
    "house": Design(Palette(), Palette()),
    "nightline": Design(_NIGHT, _dark(_NIGHT, "#0b1526", accent="#ffffff", strong="#ff8b70"), _dark(_NIGHT, "#0b1526", accent="#56617a", strong="#ff8b70", shade="#16233a")),
    "broadsheet": Design(_BROAD, _BROAD, cover_title=27),
    "mosaic": Design(_MOSAIC, _dark(_MOSAIC, "#0c3b3a", accent="#f6b31b", strong="#f6b31b", soft="#d6eee9"), cover_title=29),
    "gallery": Design(_GALLERY, _dark(_GALLERY, "#4a1631", accent="#d96b2b", strong="#ffb27a", soft="#e9d3dc"), cover_title=24),
    "panorama": Design(_PANORAMA, _PANORAMA, wide=True, cover_title=26),
    "orbit": Design(_ORBIT, _dark(_ORBIT, "#12372a", accent="#c8982e", strong="#e9c36a", soft="#cfddd4"), cover_title=31),
}
assert set(DESIGNS) == set(get_args(DesignName))
