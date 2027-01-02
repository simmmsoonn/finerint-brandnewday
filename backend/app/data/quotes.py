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


_COMMON = frozenset("which their there these those about after before under other could would should being since while where company companies group limited holdings report reported annual interim million billion thousand hundred during "
                    "including between through within still also years months that this with from have were been into only than them they what when will".split())
_NOTHING_THERE = re.compile(r"^\W*(no|none|not|neither|never|nothing|nobody|there (is|are|was|were) no)\b|\b(not|no|none|nothing)\b[^.]{0,60}\b(found|disclosed|reported|mentioned|published|stated)\b", re.I)


def _marks(text: str, skip: frozenset[str] = frozenset()) -> set[str]:
    """What a passage is about: the starts of its longer words, and its figures without their rounding."""
    plain = unicodedata.normalize("NFKC", text).casefold()
    words = {word[:5] for word in re.findall(r"[a-z]{4,}", plain) if word not in _COMMON and word not in skip}
    figures = {re.sub(r"\D", "", figure)[:3] for figure in re.findall(r"\d[\d,]*\.?\d*", plain) if not re.fullmatch(r"(19|20)\d\d|\d\d?", figure)}
    return words | {figure for figure in figures if len(figure) >= 2}


def about_something_else(words: str, quote: str, company: str = "") -> bool:
    """True if a quote has next to nothing in common with the fact that it should show.

    Two live runs saved a lawsuit with a quote about a credit rating. The check of the sources then removed the fact, and a true lead was lost.
    A fact that says that something is missing, and a quote in another language, can't be compared like this.
    """
    if _NOTHING_THERE.search(words) or re.search(r"[\u3400-\u9fff]", quote) or re.search(r"[\u3400-\u9fff]", words):
        return False
    said = _marks(words, frozenset(re.findall(r"[a-z]{4,}", company.casefold())))
    shared = len(said & _marks(quote))
    return (shared == 0 and len(said) >= 6) or (shared <= 2 and len(said) >= 18)


_DASH = re.compile(r"(?<![\w.,])(?:[–—-]|nil)(?![\w.,])", re.I)
_CELL = re.compile(r"\(?\d[\d,]*(?:\.\d+)?\)?%?|(?<![\w.,])(?:[–—-]|nil)(?![\w.,])", re.I)


def prints_nil(quote: str, newer: bool) -> bool:
    """Whether a row prints a dash, which means zero, in the newer or the older one of its last two columns."""
    for row in quote.split("\n"):
        cells = _CELL.findall(row)[-2:]
        if len(cells) == 2 and _DASH.fullmatch(cells[0] if newer else cells[1]):
            return True
    return False


_COUNTED = {"one": 1, "first": 1, "two": 2, "second": 2, "three": 3, "third": 3, "four": 4, "fourth": 4, "five": 5, "fifth": 5}


def years_ahead(row: str) -> tuple[int, int | None] | None:
    """Which years a row of a repayment table covers: "Within 1 year" is (0, 1), "Over 1 to 2 years" is (1, 2), "After five years" is (5, None). None for other rows."""
    words = re.split(r"\s+\(?\d{1,3}(?:,\d{3})+|\s+[–—-](?=\s|$)", row.casefold())[0]
    if not re.search(r"\byears?\b", words) or re.search(r"\b(ended|ending)\b", words):
        return None
    counts = [_COUNTED.get(found) or int(found) for found in re.findall(rf"(?<![\d.])(\d{{1,2}}|{'|'.join(_COUNTED)})\b", words)]
    counts = [count for count in counts if count <= 30]
    if not counts:
        return None
    if re.search(r"\bin the\b.*\b(second|third|fourth|fifth)\b", words):  # "In the third to fifth years, inclusive"
        return counts[0] - 1, counts[-1]
    if len(counts) > 1 and counts[0] < counts[-1]:
        return counts[0], counts[-1]
    if re.search(r"\b(over|after|beyond|more than|later than|exceeding|above)\b", words) and not re.search(r"\b(not|no)\s+(later|more)|not exceeding", words):
        return counts[0], None
    return (0, counts[0]) if re.search(r"\b(within|less than|under|up to|not|no)\b", words) else None


def in_cents(value: str, quote: str) -> bool:
    """Whether a row prints this amount per share in cents, such as "RMB48.18 cents", "US15.63 cents" or "(HK cents) 48.18"."""
    digits = re.escape(value.strip("()-"))
    after = re.search(rf"(?<![\d.,]){digits}\s*(?:HK|US|RMB)?\s*(?:cents?\b|[仙分])", quote, re.I)
    label = re.search(r"\b(?:in\s+)?(?:HK|US|RMB|Hong Kong|Renminbi)?\s*cents?\b|港仙|[仙分]\s*[)）]", quote, re.I)
    whole = re.search(rf"(?:HK\$|US\$|RMB|HKD|USD|[$¥€£])\s*{digits}(?![\d.])(?!\s*(?:cents?\b|[仙分]))", quote, re.I)
    return bool(after or (label and not whole))
