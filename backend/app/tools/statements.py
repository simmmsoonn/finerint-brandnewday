"""Reads the standard lines of a company's own accounts from PDF text, by code.

A company that files with the SEC gives its figures as data. Most Hong Kong companies only have a PDF report, and a live run on MGM China
calculated no ratio at all although every figure was in its reports. Nothing here guesses: a page needs a heading that says which statement
it is, its currency and scale, and exactly two dated columns. A balance sheet must also add up.
"""
from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_DAY = rf"(?:(?P<m1>{'|'.join(_MONTHS)})\s+(?P<d1>\d{{1,2}})|(?P<d2>\d{{1,2}})\s+(?P<m2>{'|'.join(_MONTHS)}))"
_KINDS = (("income", r"statements?\s+of\s+(?:profit\s+(?:or|and)\s+loss|comprehensive\s+income|income|operations)|income\s+statements?"), ("balance", r"statements?\s+of\s+financial\s+position|balance\s+sheets?"), ("cash", r"statements?\s+of\s+cash\s+flows?|cash\s+flow\s+statements?"))
_MONEY = re.compile(r"(?P<currency>HK\$|US\$|RMB|HKD|USD|CNY)\s*(?:[’'‘`]\s*000|[’'‘`(]?\s*(?P<word>thousands?|millions?|billions?|m\b|mn\b)|in\s+(?P<later>thousands?|millions?))", re.I)
_CURRENCY = {"HK$": "HKD", "US$": "USD", "CNY": "RMB"}
_NUMBER = r"\(?\d{1,3}(?:,\d{3})+\)?|\(?\d+(?:\.\d+)?\)?|[–—-]"
_ROW = re.compile(rf"^(?P<label>[^\d]*?[A-Za-z)][^\d]*?)\s+(?:(?:\d{{1,2}}(?:\([a-z]+\))?(?:\s*(?:,|and|&)\s*\d{{1,2}})?)\s+)?(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$")

# (statement, section or None, pattern of the label, figure name). The first that fits wins.
_LINES: tuple[tuple[str, str | None, str, str], ...] = (
    ("income", None, r"(operating|total|net|total operating|total net)?\s*revenues?|turnover", "revenue"),
    ("income", None, r"cost of (sales|revenues?|goods sold|services)", "cost_of_sales"),
    ("income", None, r"(operating (profit|loss|\(loss\)/profit|profit/\(loss\))|(profit|loss|\(loss\)/profit|profit/\(loss\)) from operations)", "operating_profit"),
    ("income", None, r"depreciation and amorti[sz]ation", "depreciation_amortisation"),
    ("income", None, r"finance (costs?|expenses?)|interest expenses?", "interest_expense"),
    ("income", None, r"(profit|loss|\(loss\)/profit|profit/\(loss\)) before (income )?tax(ation)?", "pre_tax_profit"),
    ("income", None, r"(income tax( expense| charge)?|taxation( charge)?|tax (expense|charge))", "income_tax_expense"),
    ("income", None, r"(net )?(profit|loss|\(loss\)/profit|profit/\(loss\)) for the (year|period)", "net_profit"),
    ("income", None, r"(net )?(profit|loss) for the (year|period) attributable to (owners|equity (share)?holders|(equity )?shareholders) of the company", "net_profit_attributable"),
    ("balance", None, r"total assets", "total_assets"), ("balance", None, r"total current assets", "current_assets"), ("balance", None, r"total current liabilities", "current_liabilities"),
    ("balance", None, r"total liabilities", "total_liabilities"), ("balance", None, r"total equity|net assets|equity attributable to (owners|shareholders) of the company and total equity", "total_equity"), ("balance", None, r"inventories", "inventory"), ("balance", None, r"trade receivables(, net)?", "receivables"),
    ("balance", None, r"trade payables", "payables"), ("balance", None, r"goodwill", "goodwill"),
    ("balance", None, r"(bank balances and cash|cash and cash equivalents|cash and bank balances|bank and cash balances|bank balances, deposits and cash)", "cash_unrestricted"),
    ("balance", "current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings)", "short_term_borrowings"),
    ("balance", "non-current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings)", "long_term_borrowings"),
    ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due within one year", "short_term_borrowings"), ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due after one year", "long_term_borrowings"),
    ("balance", "current liabilities", r"lease liabilities", "lease_liabilities_due_12m"), ("balance", "non-current liabilities", r"lease liabilities", "lease_liabilities_noncurrent"),
    ("cash", None, r"net cash (generated |inflow |provided )?(from|by) operating activities|net cash (generated from|from)/\(used in\) operating activities|net cash (in)?flows? (generated |provided )?(from|by) operating activities", "operating_cash_flow"),
    ("cash", "operating activities", r"(finance costs?|interest expenses?)", "interest_expense"),
    ("cash", None, r"(income |profits )?tax(es)? paid|income tax paid.*", "cash_tax"), ("cash", None, r"dividends? paid( to .*)?", "dividends_paid"),
    ("cash", None, r"dividends? received from (associates|joint ventures|an associate|a joint venture|associates and joint ventures).*", "associate_dividends_received"),
    ("cash", "operating activities", r"interest paid", "interest_paid"), ("cash", "operating activities", r"interest received", "interest_received"),
    ("cash", None, r"(payments? of|repayments? of|principal (portion|elements?) of) lease (liabilities|payments).*", "lease_payments"),
)
# Figures that many Hong Kong companies print in several rows without a total. Code adds the rows of one statement up.
_PARTS: tuple[tuple[str, str, str], ...] = (
    ("financing activities", r"(interim |final |special )?(dividends?|distributions?) (paid|made)?.*(?<!received)", "dividends_and_distributions"),
    ("operating activities", r"(?!.*\b(costs?|fees?|grants?|income|discounts?|premiums?|subsid\w+)\b)(depreciation|amorti[sz]ation)\b.*", "depreciation_amortisation"),
    ("investing activities", r"((purchases?|additions?|payments?|acquisitions?|prepayments?) (of|to|for|on)( the)?( (purchases?|acquisitions?|additions?) (of|to))?( obtaining)? (?!.*(subsidiar|associate|joint venture|business|financial|investments?\b))(.*(property|plant|equipment|construction[- ]in[- ]progress|intangible|land use|leasehold land|right-of-use|software|investment propert)).*|capital expenditures?( paid)?)", "capital_spending"),
)
# Debt that stands in several rows of a balance sheet: bank loans, and bonds or notes beside them. Together they are the company's short-term or long-term debt.
_LOANS = r"(((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?)|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings)"
_BONDS = r"((senior|medium[- ]term|convertible|exchangeable|guaranteed|unsecured|corporate)\s+)*(notes|bonds|debentures)( payable)?|bonds and notes( payable)?|notes and bonds( payable)?|debt securities( issued)?"
_POSITIVE = {"cost_of_sales", "interest_expense", "depreciation_amortisation", "capital_spending", "cash_tax", "dividends_paid", "interest_paid", "interest_received", "lease_payments", "associate_dividends_received"}
_NOTE = re.compile(r"\s+\d{1,2}\([a-z]+\)$", re.I)  # A note number after a heading, such as "Cash flows from financing activities 31(b)"
_SECTION = re.compile(r"^(non-current liabilities|current liabilities|non-current assets|current assets|(?:cash flows? from )?operating activities|(?:cash flows? from )?investing activities|(?:cash flows? from )?financing activities|equity|capital and reserves)$", re.I)


@dataclass(frozen=True)
class Line:
    """One figure as printed, with the row it stands in."""
    item: str
    value: str  # As printed, such as (1,526,034)
    amount: Decimal  # Signed, in the page's own scale
    currency: str
    scale: str
    start: date | None
    end: date
    page_id: str
    row: str
    sum: str | None = None  # Such as 1,371 + 4,787 + 177, if code added rows up


def _amount(text: str) -> Decimal | None:
    if not re.search(r"\d", text):
        return None
    number = Decimal(re.sub(r"[(),]", "", text))
    return -number if text.startswith("(") else number


def _last_day(year: int, month: int, day: int) -> date | None:
    return date(year, month, min(day, monthrange(year, month)[1])) if 1 <= month <= 12 and 1 <= day <= 31 else None


def _days(text: str) -> list[tuple[int, int]]:
    return [(_MONTHS.index((match["m1"] or match["m2"]).lower()) + 1, int(match["d1"] or match["d2"])) for match in re.finditer(_DAY, text, re.I)]


def _columns(kind: str, head: str) -> list[tuple[date | None, date]] | None:
    """The period of each of the two columns, from the lines above the figures. None if that isn't certain."""
    years = next((found for line in head.split("\n") if len(found := re.findall(r"\b(20\d\d)\b", line)) == 2 and int(found[0]) >= int(found[1]) and not re.search(r"[a-z]{12,}", line, re.I)), None)
    days = list(dict.fromkeys(_days(head)))
    if years is None or not days:
        return None
    if kind == "balance":
        pairs = [(days[0], years[0]), (days[1] if len(days) > 1 else days[0], years[1])]
        ends = [_last_day(int(year), *day) for day, year in pairs]
        return [(None, end) for end in ends] if all(ends) and ends[0] > ends[1] else None
    lasts = lambda count: re.search(rf"{count}[\s-]+months?(\s+period)?\s+ended", head, re.I)  # "six months ended" and "six-month period ended"  # noqa: E731
    months = 6 if lasts("(?:six|\\b6)") or re.search(r"half[- ]year\s+ended", head, re.I) else 12 if re.search(r"years?\s+ended", head, re.I) else 9 if lasts("(?:nine|\\b9)") else None
    if months is None or years[0] == years[1]:
        return None
    periods = []
    for year in years:
        end = _last_day(int(year), *days[0])
        if end is None:
            return None
        first = end + timedelta(days=1)
        month = first.month - months
        periods.append((date(first.year + (month - 1) // 12, (month - 1) % 12 + 1, 1), end))
    return periods


def _kind(head: str) -> str | None:
    found = [(match.start(), kind) for kind, pattern in _KINDS if (match := re.search(pattern, head, re.I))]
    return min(found)[1] if found else None


def _money(text: str) -> tuple[str, str] | None:
    match = _MONEY.search(text)
    if not match:
        return None
    word = (match["word"] or match["later"] or "thousand").lower()
    currency = match["currency"].upper()
    return _CURRENCY.get(currency, currency), "million" if word.startswith("m") else "billion" if word.startswith("b") else "thousand"


# An interim income statement often has four columns: the newest quarter of both years, then the half-year or the nine months of both years. The longer one is used
_FOUR = re.compile(rf"^(?P<label>.*?)\s+(?P<shorter>(?:{_NUMBER})\s+(?:{_NUMBER}))\s+(?P<longer>(?:{_NUMBER})\s+(?:{_NUMBER}))$")


def _two_columns(rows: list[str]) -> list[str] | None:
    """The rows with only the last two of four columns. None if the page doesn't have four."""
    head = "\n".join(rows[:16])
    years = next((place for place, row in enumerate(rows[:16]) if len(found := re.findall(r"\b(20\d\d)\b", row)) == 4 and found[:2] == found[2:] and int(found[0]) == int(found[1]) + 1), None)
    if years is None or not re.search(r"three\s+months\s+ended", head, re.I) or not re.search(r"(six|nine)\s+months\s+ended", head, re.I):
        return None
    # Some companies print the longer period first. Taken for the other order, a quarter's profit would be saved as the half-year's
    # Only the words right above the columns count: a title can say "for the three and six months ended" in any order
    above = "\n".join(rows[:years])
    place_of = lambda words: max((match.start() for match in re.finditer(words, above, re.I)), default=-1)  # noqa: E731
    last = place_of(r"three\s+months\s+ended") < place_of(r"(six|nine)\s+months\s+ended")
    short = []
    for place, row in enumerate(rows):
        found = _FOUR.match(row)
        numbers = re.findall(r"\b20\d\d\b", row)
        short.append(" ".join(numbers[2:] if last else numbers[:2]) if place == years else f"{found['label']} {found['longer' if last else 'shorter']}" if found and place > years else row)
    return short


def _read(page_id: str, text: str, carried: tuple[str, list, tuple[str, str], str, bool] | None) -> tuple[list[Line], tuple | None]:
    """The lines of one page. carried: the statement of the page before, which often goes on."""
    printed_rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
    rows = _two_columns(printed_rows) or printed_rows
    first = next((index for index, row in enumerate(rows) if (match := _ROW.match(row)) and "," in match["now"]), len(rows))
    head = "\n".join(rows[:min(first, 16)])
    kind, money = _kind(head), _money(head)
    columns = _columns(kind, head) if kind else None
    section, notes_before = "", carried is not None and carried[4]
    if not (kind and money and columns):
        if carried is None:
            return [], None
        kind, columns, money, section = carried[0], _columns(carried[0], head) or carried[1], money or carried[2], carried[3]
    made: list[Line] = []
    debt: dict[str, list[tuple[str, str, tuple[str, str]]]] = {}
    waiting = ""
    parts: dict[str, list[tuple[int, str, tuple[str, str]]]] = {}
    for place, row in enumerate(rows):
        if heading := _SECTION.match(_NOTE.sub("", row.rstrip(":").strip())):
            section, waiting = heading.group(1).lower().removeprefix("cash flows from ").removeprefix("cash flow from "), ""
            continue
        match = _ROW.match(row)
        if not match:
            waiting = row if not re.search(r"\d", row) and len(row) < 90 else ""
            continue
        label = match["label"].strip(" -–—:•·\uf0b7").casefold()
        header = all(re.fullmatch(r"(19|20)\d\d", match[name]) for name in ("now", "before"))  # "Notes 2025 2024" above the columns isn't RMB 2,025 million of notes
        if not header and kind == "balance" and section in ("current liabilities", "non-current liabilities") and (re.fullmatch(_LOANS, label) or re.fullmatch(_BONDS, label)):
            debt.setdefault(section, []).append((label, row, (match["now"], match["before"])))
        if kind == "cash" and (part := next((name for where, pattern, name in _PARTS if where == section and re.fullmatch(pattern, label)), None)):
            parts.setdefault(part, []).append((place, label, (match["now"], match["before"])))
            if part != "dividends_and_distributions":  # The row is also a figure of its own: dividends_paid
                waiting = ""
                continue
        item = next((name for where, part, pattern, name in _LINES if where == kind and (part is None or part == section) and re.fullmatch(pattern, label)), None)
        if item is None and waiting and not re.search(r"received from|paid to", waiting, re.I):  # A label over two lines, not a list under a heading
            label = f"{waiting} {match['label']}".strip(" -–—:").casefold()
            item = next((name for where, part, pattern, name in _LINES if where == kind and (part is None or part == section) and re.fullmatch(pattern, label)), None)
        waiting = ""
        if item is None:
            continue
        for printed, (start, end) in zip((match["now"], match["before"]), columns):
            amount = _amount(printed)
            if amount is None or (abs(amount) < 100 and "," not in printed and money[1] == "thousand"):
                continue  # A dash, or a note number that was taken for a figure
            made.append(Line(item, printed, abs(amount) if item in _POSITIVE else amount, *money, start, end, page_id, printed_rows[place]))
    long_notes = kind == "balance" and (notes_before or any(re.fullmatch(_BONDS, label) for label, _, _ in debt.get("non-current liabilities", [])))
    made += _debt_totals(debt, columns, money, page_id, long_notes) if kind == "balance" else []
    for item, held in parts.items():
        whole = [entry for entry in held if re.fullmatch(r"depreciation and amorti[sz]ation( expenses?)?|capital expenditures?( paid)?", entry[1])]
        used = whole[:1] or held
        for column, (start, end) in enumerate(columns):
            printed = [entry[2][column] for entry in used if _amount(entry[2][column]) is not None]
            if printed:
                total = sum(abs(_amount(text)) for text in printed)
                made.append(Line(item, printed[0] if len(printed) == 1 else str(total), total, *money, start, end, page_id, "\n".join(rows[used[0][0]: used[-1][0] + 1]), " + ".join(text.strip("()") for text in printed) if len(printed) > 1 else None))
    return made, (kind, columns, money, section, long_notes)


def _debt_totals(debt: dict[str, list[tuple[str, str, tuple[str, str]]]], columns: list, money: tuple[str, str], page_id: str, long_notes: bool) -> list[Line]:
    """Loans and bonds of one section added up, for both dates, so that no year leaves its bonds out. Nothing if there are only loans: those have their own line.

    "Notes payable" among the current liabilities can also be a trade bill. It counts as debt only if the company has long-term notes too (long_notes), which can stand on the page before.
    """
    made = []
    for section, item in (("current liabilities", "short_term_debt"), ("non-current liabilities", "long_term_debt")):
        held = [entry for entry in debt.get(section, []) if re.fullmatch(_LOANS, entry[0]) or entry[0] not in ("notes payable", "notes") or long_notes]
        if not any(re.fullmatch(_BONDS, label) for label, _, _ in held):
            continue
        for column, (start, end) in enumerate(columns):
            printed = [entry[2][column] for entry in held if _amount(entry[2][column]) is not None]
            if printed:
                total = sum(abs(_amount(text)) for text in printed)
                made.append(Line(item, str(total), total, *money, start, end, page_id, held[0][1], " + ".join(f"{label} {entry[column]}" for label, _, entry in held if _amount(entry[column]) is not None)))
    return made


def _adds_up(lines: list[Line]) -> bool:
    """Assets are liabilities and equity, and profit is profit before tax less tax. A statement that breaks this was misread."""
    by = {(line.item, line.end): line.amount for line in lines}
    for end in {line.end for line in lines}:
        assets, owed, equity = (by.get((name, end)) for name in ("total_assets", "total_liabilities", "total_equity"))
        if None not in (assets, owed, equity) and abs(assets - owed - equity) > 2:
            return False
        before, tax, net = (by.get((name, end)) for name in ("pre_tax_profit", "income_tax_expense", "net_profit"))
        if None not in (before, tax, net) and abs(abs(before - net) - abs(tax)) > 2:
            return False
    return True


def statement_figures(pages: list[tuple[str, str]]) -> list[Line]:
    """Every standard figure of one document, once for each period. pages: (page ID, text), in order. Only consolidated statements count."""
    found: dict[tuple[str, date], Line] = {}
    carried, gap, groups = None, 0, []
    for page_id, text in pages:
        start = text[:900]
        if re.search(r"statement\s+of\s+financial\s+position\s+of\s+the\s+company|company\s+statement|notes\s+to\s+the", start, re.I) and not re.search(r"consolidated\s+(statement|income|balance|cash)", start, re.I):
            carried = None
            continue
        lines, carried_now = _read(page_id, text, carried)
        fresh = carried is None or (carried_now and carried_now[0] != carried[0])
        if lines and fresh:
            groups.append([])
        if lines:
            groups[-1] += lines
            gap = 0
        else:
            gap += 1
        carried = carried_now if gap < 1 else None
    for lines in groups:
        if len({line.item for line in lines}) < 3 or not _adds_up(lines):
            continue  # One or two lines can come from any table
        for line in lines:
            found.setdefault((line.item, line.end), line)
    # Without minority interests, only the shareholders' part is printed, and it is the whole profit
    for (item, end), line in list(found.items()):
        if item == "net_profit_attributable" and ("net_profit", end) not in found and (before := found.get(("pre_tax_profit", end))) and (tax := found.get(("income_tax_expense", end))) and abs(abs(before.amount - line.amount) - abs(tax.amount)) <= 2:
            found["net_profit", end] = replace(line, item="net_profit")
    return list(found.values())


_QUARTERS = {"first": 1, "second": 2, "third": 3, "fourth": 4}
_FREE_CASH = re.compile(r"(?P<minus>negative\s+)?free\s+cash\s+flow\s+(?:was|of|totall?ed|amounted\s+to)\s+(?P<less>negative\s+|-|–|\()?\s*(?P<currency>RMB|HK\$|US\$|HKD|USD)\s?(?P<value>\d[\d,]*(?:\.\d+)?)\)?\s+(?P<scale>billion|million)\s+(?:for|in|during)\s+(?:the\s+)?"
                        r"(?:(?P<short>[1-4])Q\s?(?P<y1>20\d\d)|(?P<word>first|second|third|fourth)\s+quarter\s+of\s+(?P<y2>20\d\d)|six\s+months\s+ended\s+30\s+June\s+(?P<y3>20\d\d))", re.I)


def stated_free_cash(pages: list[tuple[str, str]]) -> list[Line]:
    """Free cash flow as the company says it in a sentence, such as "negative free cash flow of RMB69.1 billion for 3Q2026". It is the newest bad news that a report must not miss.

    Only for a financial year that ends in December, because a quarter's dates depend on it. The caller checks that.
    """
    found: dict[tuple[date, date], Line] = {}
    for page_id, text in pages:
        for match in _FREE_CASH.finditer(text):
            if re.search(r"would\s+have\s+been|excluding[^.]*$", text[max(0, match.start() - 120): match.start()], re.I):
                continue  # What it would have been without something
            year = int(match["y1"] or match["y2"] or match["y3"])
            quarter = None if match["y3"] else int(match["short"]) if match["short"] else _QUARTERS[match["word"].lower()]
            start, end = (date(year, 1, 1), date(year, 6, 30)) if quarter is None else (date(year, quarter * 3 - 2, 1), date(year, quarter * 3, monthrange(year, quarter * 3)[1]))
            amount = Decimal(match["value"].replace(",", "")) * (-1 if match["minus"] or match["less"] else 1)
            currency = match["currency"].upper()
            found.setdefault((start, end), Line("free_cash_flow", str(amount), amount, _CURRENCY.get(currency, currency), match["scale"].lower(), start, end, page_id, match.group(0)))
    return list(found.values())


_EBITDA = re.compile(r"^adjusted ebitda(?: \(unaudited\))?(?: \([a-z]\))?$", re.I)
_BRIDGE = ("depreciation", "finance cost", "interest", "income tax", "taxation", "share-based", "impairment", "profit for the")


def adjusted_ebitda(pages: list[tuple[str, str]]) -> list[Line]:
    """The company's own adjusted EBITDA from a table that starts at its profit, in a PDF. The table itself is the published list of adjustments."""
    found: dict[date, Line] = {}
    for page_id, text in pages:
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        for index, row in enumerate(rows):
            match = _ROW.match(row)
            if not match or not _EBITDA.match(match["label"].strip()):
                continue
            above = rows[max(0, index - 22): index]
            start = next((place for place, line in enumerate(above) if re.match(r"(profit|loss|\(loss\)/profit|profit/\(loss\)) for the", line, re.I)), None)
            if start is None or sum(any(word in line.casefold() for line in above[start:]) for word in _BRIDGE) < 4:
                continue
            head = "\n".join(above[max(0, start - 9): start])
            columns, money = _columns("income", head), _money(head)
            if columns is None or money is None:
                continue
            for printed, (begin, end) in zip((match["now"], match["before"]), columns):
                if (amount := _amount(printed)) is not None:
                    found.setdefault(end, Line("adjusted_ebitda", printed, amount, *money, begin, end, page_id, row))
    return list(found.values())
