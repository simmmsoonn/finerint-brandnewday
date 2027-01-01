"""The designs that a person can choose, by their ID (O16). A design holds colours, fonts, a photo and a kind of cover. It never adds, removes, reorders or rewrites anything."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..settings import report_formats

_PHOTOS = Path(__file__).parent / "photos"


@dataclass(frozen=True)
class Design:
    id: str
    name: str
    look: str
    cover: str  # skyline, full, top or side
    photo: Path | None  # None also if the file is missing. The cover then has a plain background
    serif_head: bool
    serif_body: bool
    ink: str
    accent: str
    dark: str
    shade: str
    page: str

    @property
    def bar(self) -> str:
        """The body of a bar in a chart: between the dark colour and the page, so the dark mark on it is easy to see."""
        mix = lambda one, two: f"{round(int(one, 16) * 0.38 + int(two, 16) * 0.62):02x}"  # noqa: E731
        return "#" + "".join(mix(self.dark[place:place + 2], self.page[place:place + 2]) for place in (1, 3, 5))


@lru_cache(maxsize=1)
def designs() -> dict[str, Design]:
    made = {}
    for name, rule in report_formats()["designs"].items():
        photo = _PHOTOS / rule["photo"] if rule.get("photo") else None
        made[name] = Design(name, rule["name"], rule["look"], rule["cover"], photo if photo and photo.is_file() else None, rule["head"] == "serif", rule["body"] == "serif", *(f"#{rule[part]}" for part in ("ink", "accent", "dark", "shade", "page")))
    return made


def design_of(name: str | None) -> Design:
    """The chosen design. Nothing chosen, or an unknown ID: the first one. A report never fails because of its look."""
    known = designs()
    return known.get(name or "") or next(iter(known.values()))
