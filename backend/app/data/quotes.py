"""Checks that a quote really is on a page, and finds where. Layout differences are ignored, words and digits are not."""
from __future__ import annotations

import re
import unicodedata

_SAME = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
                       "\u2212": "-", "\u2010": "-", "\u2011": "-", "\u00ad": None, "\u200b": None, "\ufeff": None})
_IGNORED = re.compile(r"[\s|]")
MINIMUM_CHARACTERS = 4


def _squash(text: str) -> tuple[str, list[int]]:
    """Text without spacing or table bars, plus the original position of each kept character."""
    kept: list[str] = []
    positions: list[int] = []
    for index, character in enumerate(text):
        for part in unicodedata.normalize("NFKC", character).translate(_SAME):
            if not _IGNORED.match(part):
                kept.append(part)
                positions.append(index)
    return "".join(kept), positions


def find_quote(page_text: str, quote: str) -> tuple[int, int] | None:
    """Start and end of the quote in the page text, or None if it isn't there."""
    needle, _ = _squash(quote)
    if len(needle) < MINIMUM_CHARACTERS:
        return None
    haystack, positions = _squash(page_text)
    at = haystack.find(needle)
    return None if at < 0 else (positions[at], positions[at + len(needle) - 1] + 1)


def with_points(text: str) -> str:
    """Much of Europe writes 0.75 as "0,75". A thousands separator always has three figures after it, so the two can't be mixed up.

    A live run was refused 0.75 for such a page, and then saved "075", which is 75.
    """
    return re.sub(r"(?<![\d.,])(?:0,(?=\d)|(\d{1,3}),(?=\d{1,2}(?![\d,])))", lambda found: f"{found[1] or 0}.", text)


def number_in_quote(value: str, quote: str) -> bool:
    """True if the digits of the value are printed in the quote, ignoring thousands separators and signs."""
    wanted = value.lstrip("-")
    if "." in wanted:
        wanted = wanted.rstrip("0").rstrip(".")
    wanted = wanted.lstrip("0") or "0"
    text = with_points(unicodedata.normalize("NFKC", quote))
    # A space can be a thousands separator (370 766) or the gap between two columns of a PDF table (370,766 366,946), so both are tried.
    # A live run lost ICBC's profit when only the first reading was used.
    for separators in (r"[,']", r"[,\s']"):
        joined = re.sub(rf"(?<=\d){separators}(?=\d{{3}}(?!\d))", "", text)
        for printed in re.findall(r"\d*\.?\d+", joined):
            if "." in printed:
                printed = printed.rstrip("0").rstrip(".")
            if (printed.lstrip("0") or "0") == wanted:
                return True
    return False


def in_percentage_row(value: str, quote: str) -> bool:
    """True if the number's row is named as a percentage, such as "Cost efficiency ratio (%) | 50.2"."""
    rows = [row for row in quote.split("\n") if number_in_quote(value, row)]
    names = [re.split(r"\||(?<=[)%\s])(?=[-(]?\d)", unicodedata.normalize("NFKC", row), maxsplit=1)[0] for row in rows]
    return bool(names) and all(re.search(r"%|per ?cent", name, re.I) for name in names)


def is_percentage(value: str, quote: str) -> bool:
    """True if every place the number is printed in the quote is followed by a percent sign."""
    wanted = value.lstrip("-")
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", unicodedata.normalize("NFKC", quote))
    signs = [bool(re.match(r"\s*\|?\s*\)?\s*(%|per ?cent|個百分點|％)", text[match.end():], re.I)) for match in re.finditer(rf"(?<![\d.]){re.escape(wanted)}(?![\d]|\.\d)", text)]
    return bool(signs) and all(signs)
