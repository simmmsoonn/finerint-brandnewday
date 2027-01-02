"""Turns the text of a stored page into structured data, by code: headings, paragraphs and tables whose cells carry their period.

No model takes part, so no number can change on the way. Every row keeps its exact words, because a quote has to be found on the page again.
Where the columns can't be told for certain, the table says so and shows the rows as printed. A wrong label would be worse than none.
"""
from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, timedelta
from typing import Any

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_DAY = re.compile(rf"(?:(?P<m1>{'|'.join(MONTHS)})\s+(?P<d1>\d{{1,2}})|(?P<d2>\d{{1,2}})\s+(?P<m2>{'|'.join(MONTHS)}))\b", re.I)
_MONEY = re.compile(r"(?P<currency>HK\$|US\$|RMB|HKD|USD|CNY|EUR|GBP|SGD|€|£)\s*(?:[’'‘`]?\s*(?P<zeros>000)\b|[’'‘`(]?\s*(?P<word>thousands?|millions?|billions?|m\b|mn\b|bn\b)|in\s+(?P<later>thousands?|millions?|billions?))", re.I)
CURRENCIES = {"HK$": "HKD", "US$": "USD", "CNY": "RMB", "€": "EUR", "£": "GBP"}
NUMBER = r"\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?%?|\(?-?\d+(?:\.\d+)?\)?%?|[–—-]"
_CELLS = re.compile(rf"^(?P<label>.*?[^\W\d_].*?)(?:\s*\|)?\s+(?P<cells>(?:{NUMBER})(?:\s*\|?\s+(?:{NUMBER}))*)$")
_PAGE_FOOT = re.compile(r"\b(report|limited|ltd|holdings|page)\b.*\b\d{1,3}$|^\d{1,3}\b.*\b(report|limited|ltd|holdings)\b.*", re.I)
_YEAR = re.compile(r"(?<![\d,.])(20\d\d)(?![\d,])")
_SPAN = re.compile(r"(?P<count>three|six|nine|twelve|3|6|9|12)[\s-]+months?(?:\s+period)?\s+ended|(?P<half>half[\s-]?year)\s+ended|(?P<year>(?:financial\s+|fiscal\s+)?years?)\s+ended", re.I)
_LENGTH = {"three": 3, "3": 3, "six": 6, "6": 6, "nine": 9, "9": 9, "twelve": 12, "12": 12}


_CHINESE = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\u3000-\u303f\uff01-\uff65]+")


def plain_row(row: str) -> str:
    """A row without its Chinese half, ordinals and note references, so that "Revenue 收入 6,061 6,274" and "31st March" read like any other. Only for reading: a quote keeps the printed words."""
    row = _CHINESE.sub(" ", row)
    row = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", row, flags=re.I)
    row = re.sub(r"\(?\bnotes?\s+\d{1,2}(?!\d)(?:\s*\([a-z]+\))*(?:\s*(?:,|and|&)\s*\d{1,2}(?!\d)(?:\s*\([a-z]+\))*)*\)?", " ", row, flags=re.I)
    return " ".join(re.sub(r"\(\s*\)", " ", row).split())


def days_in(text: str) -> list[tuple[int, int]]:
    return [(MONTHS.index((match["m1"] or match["m2"]).lower()) + 1, int(match["d1"] or match["d2"])) for match in _DAY.finditer(text)]


def last_day(year: int, month: int, day: int) -> date | None:
    return date(year, month, min(day, monthrange(year, month)[1])) if 1 <= month <= 12 and 1 <= day <= 31 else None


def first_day(end: date, months: int) -> date:
    after = end + timedelta(days=1)
    month = after.month - months
    return date(after.year + (month - 1) // 12, (month - 1) % 12 + 1, 1)


_SPOKEN = {"hong kong dollar": "HKD", "united states dollar": "USD", "us dollar": "USD", "u.s. dollar": "USD", "renminbi": "RMB", "singapore dollar": "SGD", "euro": "EUR"}
_IN_WORDS = re.compile(rf"(?:expressed|stated|presented|amounts?|figures?)\s+(?:are\s+)?(?:expressed\s+|stated\s+|presented\s+)?in\s+(?P<many>thousands?\s+of\s+|millions?\s+of\s+)?(?P<name>{'|'.join(name.replace('.', '[.]') for name in _SPOKEN)})", re.I)


def unit_of(head: str) -> dict[str, str] | None:
    """The unit of one table, from the nearest line above it that names one. None if that line names two, such as RMB columns beside a US$ one."""
    for line in reversed(head.split("\n")):
        if found := {(match["currency"].upper(), (match["word"] or match["later"] or "thousand")[:1].lower()) for match in _MONEY.finditer(line)}:
            return money_of(line) if len(found) == 1 else None
    return money_of(head)


def money_of(text: str) -> dict[str, str] | None:
    """The currency and the scale that a table counts in. Some print "(Expressed in Hong Kong dollars)" and only $'000 above the columns."""
    match = _MONEY.search(text)
    if not match:
        spoken = _IN_WORDS.search(text)
        scale = re.search(r"(?<![A-Z])\$\s*(?:[’'‘`]?\s*(000)\b|(million|m\b))", text, re.I)
        if not spoken or not (scale or spoken["many"]):
            return None
        return {"currency": _SPOKEN[spoken["name"].lower()], "scale": "million" if (scale and scale[2]) or (spoken["many"] or "").lower().startswith("million") else "thousand"}
    word = (match["word"] or match["later"] or "thousand").lower()
    currency = match["currency"].upper()
    return {"currency": CURRENCIES.get(currency, currency), "scale": "million" if word.startswith("m") else "billion" if word.startswith("b") else "thousand"}


def spans_in(text: str) -> list[int]:
    """The lengths of time that a heading names, in months and in the order they are printed."""
    return [_LENGTH[match["count"].lower()] if match["count"] else 6 if match["half"] else 12 for match in _SPAN.finditer(text)]


def columns_of(head: str, count: int) -> list[dict[str, str]] | None:
    """The period of each of `count` columns, from the lines above the figures. None if that isn't certain."""
    lines = [plain_row(line) for line in head.split("\n")]
    head = "\n".join(lines)
    place = next((index for index in range(len(lines) - 1, -1, -1) if len(_YEAR.findall(lines[index])) == count and not re.search(r"[.;]\s*$", lines[index].strip())), None)
    if place is None:
        return None
    years = [int(year) for year in _YEAR.findall(lines[place])]
    days, above = list(dict.fromkeys(days_in(head))), "\n".join(lines[:place + 1])
    spans = list(dict.fromkeys(spans_in(above)))
    if not days:
        return None
    if not spans:
        if not re.search(r"\b(as\s+)?at\b|financial\s+position|balance\s+sheet", head, re.I):
            return None
        each = days if len(days) == count else days * count if len(days) == 1 else None
        ends = [last_day(year, *day) for year, day in zip(years, each)] if each else []
        return [{"at": str(end)} for end in ends] if ends and all(ends) else None
    if len(spans) == 1 and len(set(years)) == count:
        lengths = spans * count
    elif len(spans) == 2 and count == 4 and years[:2] == years[2:] and len(near := [span for span in spans_in("\n".join(lines[max(0, place - 3):place + 1]))]) == 2:
        lengths = [near[0]] * 2 + [near[1]] * 2
    else:
        return None
    if len(days) != 1:
        return None  # Such as "31 March 2026 and 30 September 2026" above one table: which column is which isn't printed
    ends = [last_day(year, *days[0]) for year in years]
    return [{"from": str(first_day(end, months)), "to": str(end)} for end, months in zip(ends, lengths)] if all(ends) else None


def _years_only(head: str, count: int) -> list[dict[str, str]] | None:
    """The bare years above the columns, for a note that says "2026 2025" and no date."""
    found = next((years for line in reversed(head.split("\n")) if len(years := _YEAR.findall(plain_row(line))) == count), None)
    return [{"at": year} for year in found] if found and len(set(found)) == count else None


def _key(column: dict[str, str]) -> str:
    return column.get("at") or f"{column['from']} to {column['to']}"


def _cells(row: str) -> tuple[str, list[str]] | None:
    row = plain_row(row)
    match = _CELLS.match(row)
    if not match or len(row) > 400 or ("," not in match["cells"] and _PAGE_FOOT.search(row)):
        return None
    return match["label"].strip(" |.…"), re.findall(NUMBER, match["cells"])


def without_sidebar(rows: list[str]) -> list[str]:
    """Without the single words of a menu printed along the edge of the page, which push the statement's title far down."""
    alone = [row for row in rows if len(row.split()) == 1 and not re.search(r"\d", row)]
    return [row for row in rows if row not in alone] if len(alone) >= 6 else rows


def _table(rows: list[str], head: str) -> dict[str, Any]:
    """One table. Rows with one number more than there are columns start with a note number."""
    held = [(row, _cells(row)) for row in rows]
    counts = [len(found[1]) for _, found in held if found]
    usual = max(set(counts), key=lambda count: (counts.count(count), -count))
    columns = next((made for count in dict.fromkeys((usual, usual - 1)) if count >= 2 and (made := columns_of(head, count))), None)
    note = {} if columns else {"columns": "unclear. Find the period of each column above the table before you save a figure"}
    if columns is None and (columns := next((made for count in dict.fromkeys((usual, usual - 1)) if count >= 2 and (made := _years_only(head, count))), None)):
        note = {"columns": "only the years are printed here. Check the length of the period in the report's own statements"}
    shown: list[dict[str, Any]] = []
    for row, found in held:
        entry: dict[str, Any] = {"row": row}
        if found and columns and len(columns) <= len(found[1]) <= len(columns) + 1:
            extra = len(found[1]) - len(columns)
            if not extra or re.fullmatch(r"\d{1,2}", found[1][0]):
                entry["values"] = {_key(column): value for column, value in zip(columns, found[1][extra:])}
        shown.append(entry)
    return {"table": {**(unit_of(head) or {"unit": "not printed above the table"}), **note, "rows": shown}}


def structured(text: str, before: str = "") -> list[dict[str, Any]]:
    """The blocks of a page in reading order: {"heading"}, {"text"} or {"table"}. before: the page before it, whose table may go on here."""
    rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
    blocks: list[dict[str, Any]] = []
    words: list[str] = []
    figures: list[str] = []
    started = 0

    def is_row(row: str) -> bool:
        found = _cells(row)
        return bool(found and (len(found[1]) >= 2 or any("," in cell for cell in found[1])) and len(found[0]) < 200)

    def end_words() -> None:
        if words:
            joined = "\n".join(words)
            blocks.append({"heading": joined} if len(words) == 1 and len(joined) < 90 and not joined.endswith((".", ";", ",")) else {"text": joined})
            words.clear()

    def end_table() -> None:
        while figures and not is_row(figures[-1]):
            words.insert(0, figures.pop())
        if figures:
            head = "\n".join(without_sidebar(rows[:started])[-14:])
            if started < 6 and columns_of(head, 2) is None and before:
                head = "\n".join([*[" ".join(row.split()) for row in before.split("\n") if row.strip()][:16], *rows[:started]])
            blocks.append(_table(list(figures), head))
            figures.clear()

    for place, row in enumerate(rows):
        if is_row(row) and not (_YEAR.fullmatch((plain_row(row).split() or [""])[-1]) and len(_YEAR.findall(plain_row(row))) >= 2):
            if not figures:
                end_words()
                started = place
            figures.append(row)
        elif figures and len(row) < 110 and not row.endswith(".") and not (_YEAR.search(row) and len(_YEAR.findall(row)) >= 2):
            figures.append(row)  # A heading inside the table, or a label over two lines
        else:
            kept: list[str] = []
            if figures:
                held, tail = list(figures), []
                while held and not is_row(held[-1]):
                    tail.insert(0, held.pop())
                figures[:] = held
                end_table()
                kept = tail
            words.extend([*kept, row])
    if figures:
        held, tail = list(figures), []
        while held and not is_row(held[-1]):
            tail.insert(0, held.pop())
        figures[:] = held
        end_table()
        words.extend(tail)
    end_words()
    return blocks


def row_of(text: str, quote: str, value: str, before: str = "") -> dict[str, Any] | None:
    """Where this value stands on the page: {"row", "values", "under": its periods, "unit"}. None if the quoted row or its columns aren't certain."""
    wanted, number = " ".join(quote.split()), re.sub(r"[^\d.]", "", value)
    for block in structured(text, before):
        table = block.get("table", {})
        for entry in table.get("rows", []):
            if "values" in entry and (entry["row"] in wanted or wanted in entry["row"]):
                if held := [period for period, cell in entry["values"].items() if re.sub(r"[^\d.]", "", cell) == number]:
                    return {**entry, "under": held, "unit": {name: table[name] for name in ("currency", "scale") if name in table}}
    return None
