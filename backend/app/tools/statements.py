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
_DAY = rf"(?:(?P<m1>{'|'.join(_MONTHS)})\s+(?P<d1>\d{{1,2}})|(?<!\d)(?P<d2>\d{{1,2}})\s+(?P<m2>{'|'.join(_MONTHS)}))"
_KINDS = (("income", r"statements?\s+of\s+(?:profit\s+(?:or|and)\s+loss|comprehensive\s+income|income|operations)|income\s+statements?"), ("balance", r"statements?\s+of\s+financial\s+position|balance\s+sheets?"), ("cash", r"statements?\s+of\s+cash\s+flows?|cash\s+flow\s+statements?"))
_MONEY = re.compile(r"(?P<currency>HK\$|US\$|RMB|HKD|USD|CNY)\s*(?:[’'‘`]\s*000|[’'‘`(]?\s*(?P<word>thousands?|millions?|billions?|m\b|mn\b)|in\s+(?P<later>thousands?|millions?))", re.I)
_CURRENCY = {"HK$": "HKD", "US$": "USD", "CNY": "RMB"}
_NUMBER = r"\(?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?\d+(?:\.\d+)?\)?|[–—-]"
_ROW = re.compile(rf"^(?P<label>[^\d]*?[A-Za-z)][^\d]*?)\s+(?:(?:\d{{1,2}}(?:\([a-z]+\))?(?:\s*(?:,|and|&)\s*\d{{1,2}})?)\s+)?(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$")

# (statement, section or None, pattern of the label, figure name). The first that fits wins.
_LINES: tuple[tuple[str, str | None, str, str], ...] = (
    ("income", None, r"(operating|total|net|total operating|total net)?\s*revenues?|turnover", "revenue"),
    ("income", None, r"cost of (sales|revenues?|goods sold|services)", "cost_of_sales"),
    ("income", None, r"(operating (profit|loss|\(loss\)/profit|profit/\(loss\))|(profit|loss|\(loss\)/profit|profit/\(loss\)) from operations)", "operating_profit"),
    ("income", None, r"depreciation and amorti[sz]ation", "depreciation_amortisation"),
    ("income", None, r"financ(e|ing) (costs?|expenses?)|interest expenses?", "interest_expense"),
    ("income", None, r"(profit|loss|\(loss\)/profit|profit/\(loss\)) before (income )?tax(ation)?", "pre_tax_profit"),
    ("income", None, r"(income tax( expense| charge)?|taxation( charge)?|tax (expense|charge))", "income_tax_expense"),
    ("income", None, r"(net )?(profit|loss|\(loss\)/profit|profit/\(loss\)) for the (year|period)", "net_profit"),
    ("income", None, r"(net )?(profit|loss) for the (year|period) attributable to (owners|equity (share)?holders|(equity )?shareholders) of the company", "net_profit_attributable"),
    ("balance", None, r"total assets", "total_assets"), ("balance", None, r"total current assets", "current_assets"), ("balance", None, r"total current liabilities", "current_liabilities"),
    ("balance", None, r"total liabilities", "total_liabilities"), ("balance", None, r"total equity|net assets|equity attributable to (owners|shareholders) of the company and total equity", "total_equity"), ("balance", None, r"inventories", "inventory"), ("balance", None, r"(trade|accounts) receivables?(, net)?", "receivables"),
    ("balance", None, r"contract liabilities|advances? from customers|customers?[’'] deposits", "customer_prepayments"),
    ("balance", None, r"trade payables", "payables"), ("balance", None, r"goodwill", "goodwill"),
    ("balance", None, r"(bank balances and cash|cash and cash equivalents|cash and bank balances|bank and cash balances|bank balances, deposits and cash)", "cash_unrestricted"),
    ("balance", "current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings|short[- ]term (bank )?borrowings)", "short_term_borrowings"),
    ("balance", "non-current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings|long[- ]term (bank )?borrowings)", "long_term_borrowings"),
    ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due within one year", "short_term_borrowings"), ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due after one year", "long_term_borrowings"),
    ("balance", "current liabilities", r"lease liabilities", "lease_liabilities_due_12m"), ("balance", "non-current liabilities", r"lease liabilities", "lease_liabilities_noncurrent"),
    ("cash", None, r"net cash (generated |inflow |provided )?(from|by) operating activities|net cash (used in|\(used in\)/(generated )?from) operating activities|net cash (generated from|from)/\(used in\) operating activities|net cash (in)?flows? (generated |provided )?(from|by) operating activities", "operating_cash_flow"),
    ("cash", "operating activities", r"(finance costs?|interest expenses?)", "interest_expense"),
    ("cash", None, r"(income |profits )?tax(es)? paid|income tax paid.*", "cash_tax"), ("cash", None, r"dividends? paid( to (?!.*(non-controlling|minorit)).*)?", "dividends_paid"),
    ("cash", None, r"dividends? received from (associates|joint ventures|an associate|a joint venture|associates and joint ventures).*", "associate_dividends_received"),
    ("cash", "operating activities", r"interest paid", "interest_paid"), ("cash", "operating activities", r"interest received", "interest_received"),
    ("cash", None, r"(payments? of|repayments? of|principal (portion|elements?) of) lease (liabilities|payments).*", "lease_payments"),
)
# Figures that many Hong Kong companies print in several rows without a total. Code adds the rows of one statement up.
_PARTS: tuple[tuple[str, str, str], ...] = (
    ("financing activities", r"(interim |final |special )?(dividends?|distributions?) (paid|made)?.*(?<!received)", "dividends_and_distributions"),
    ("operating activities", r"(?!.*\b(costs?|fees?|grants?|income|discounts?|premiums?|subsid\w+)\b)(depreciation|amorti[sz]ation)\b.*", "depreciation_amortisation"),
    ("investing activities", r"((refunds? (of|from)\s*/\s*)?\(?(purchases?|additions?|payments?|acquisitions?|prepayments?) (of|to|for|on)(\s*(/|and)\s*\(?(purchases?|additions?|payments?|acquisitions?|prepayments?|deposits?) (of|to|for|on))*\)?( the)?( (purchases?|acquisitions?|additions?) (of|to))?( obtaining)? (?!.*(subsidiar|associate|joint venture|business|financial|investments?\b(?! propert)))(.*(property|plant|equipment|construction[- ]in[- ]progress|intangible|land use|leasehold land|right-of-use|software|investment propert)).*|capital expenditures?( paid)?)", "capital_spending"),
)
# Debt that stands in several rows of a balance sheet: bank loans, and bonds or notes beside them. Together they are the company's short-term or long-term debt.
_LOANS = r"(((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?)|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings|(current (portion|maturities|part) of )?(long|short)[- ]term (bank )?(borrowings|loans))"
_BONDS = r"((senior|medium[- ]term|convertible|exchangeable|guaranteed|unsecured|corporate)\s+)*(notes|bonds|debentures)( payable)?|bonds and notes( payable)?|notes and bonds( payable)?|debt securities( issued)?"
_POSITIVE = {"cost_of_sales", "interest_expense", "depreciation_amortisation", "capital_spending", "cash_tax", "dividends_paid", "interest_paid", "interest_received", "lease_payments", "associate_dividends_received"}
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
    months = 6 if lasts("six") or re.search(r"half[- ]year\s+ended", head, re.I) else 12 if re.search(r"years?\s+ended", head, re.I) else 9 if lasts("nine") else None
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
    if not match:  # "(Expressed in United States dollars unless otherwise indicated)": whole dollars
        whole = next((found for line in text.split("\n") if (found := re.search(r"expressed in (United States|US|U\.S\.|Hong Kong) dollars|expressed in (renminbi)", line, re.I)) and not re.search(r"thousand|million|billion|000", line, re.I)), None)
        return ("RMB" if whole[2] else "HKD" if whole[1].lower().startswith("hong") else "USD", "one") if whole else None
    word = (match["word"] or match["later"] or "thousand").lower()
    currency = match["currency"].upper()
    return _CURRENCY.get(currency, currency), "million" if word.startswith("m") else "billion" if word.startswith("b") else "thousand"


# An interim income statement often has four columns: the newest quarter of both years, then the half-year or the nine months of both years. The longer one is used
_FOUR = re.compile(rf"^(?P<label>.*?)\s+(?P<shorter>(?:{_NUMBER})\s+(?:{_NUMBER}))\s+(?P<longer>(?:{_NUMBER})\s+(?:{_NUMBER}))$")


def _two_columns(rows: list[str], *, quarter: bool = False) -> list[str] | None:
    """The rows with only the longer period of four columns, or only the quarter. None if the page doesn't have four."""
    head = "\n".join(rows[:16])
    years = next((place for place, row in enumerate(rows[:16]) if len(found := re.findall(r"\b(20\d\d)\b", row)) == 4 and found[:2] == found[2:] and int(found[0]) == int(found[1]) + 1), None)
    if years is None or not re.search(r"three\s+months\s+ended", head, re.I) or not re.search(r"(six|nine)\s+months\s+ended", head, re.I):
        return None
    # Some companies print the longer period first. Taken for the other order, a quarter's profit would be saved as the half-year's
    # Only the words right above the columns count: a title can say "for the three and six months ended" in any order
    above = "\n".join(rows[:years])
    place_of = lambda words: max((match.start() for match in re.finditer(words, above, re.I)), default=-1)  # noqa: E731
    last = (place_of(r"three\s+months\s+ended") < place_of(r"(six|nine)\s+months\s+ended")) != quarter
    short = []
    for place, row in enumerate(rows):
        found = _FOUR.match(row)
        numbers = re.findall(r"\b20\d\d\b", row)
        short.append(" ".join(numbers[2:] if last else numbers[:2]) if place == years else f"{found['label']} {found['longer' if last else 'shorter']}" if found and place > years else row)
    return short


def _as_sum(printed: list[str]) -> str:
    """Such as "87,482 + 25,399 - 6": a figure on the other side of zero comes off."""
    whole = sum(_amount(text) for text in printed)
    return "".join(f"{'' if not place else ' + ' if (_amount(text) < 0) == (whole < 0) else ' - '}{text.strip('()')}" for place, text in enumerate(printed))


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
    parts: dict[str, list[tuple[int, str, tuple[str, str], int]]] = {}  # (first line, label, both figures, last line)
    for place, row in enumerate(rows):
        if heading := _SECTION.match(row.rstrip(":").strip()):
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
        long_label = f"{waiting} {label}".casefold() if waiting else None  # A label can run over two lines
        part = next((name for words in (label, long_label) if words and kind == "cash" for where, pattern, name in _PARTS if where == section and re.fullmatch(pattern, words)), None)
        if part:
            alone = any(name == part and where == section and re.fullmatch(pattern, label) for where, pattern, name in _PARTS)
            parts.setdefault(part, []).append((place if alone else place - 1, label, (match["now"], match["before"]), place))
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
                total = abs(sum(_amount(text) for text in printed))  # A refund among the payments comes off
                made.append(Line(item, printed[0] if len(printed) == 1 else str(total), total, *money, start, end, page_id, "\n".join(rows[used[0][0]: used[-1][3] + 1]), _as_sum(printed) if len(printed) > 1 else None))
    return made, (kind, columns, money, section, long_notes)


def _debt_totals(debt: dict[str, list[tuple[str, str, tuple[str, str]]]], columns: list, money: tuple[str, str], page_id: str, long_notes: bool) -> list[Line]:
    """Loans and bonds of one section added up, for both dates, so that no year leaves its bonds out. Nothing for a single row of loans, which has its own line.

    "Notes payable" among the current liabilities can also be a trade bill. It counts as debt only if the company has long-term notes too (long_notes), which can stand on the page before.
    """
    made = []
    for section, item in (("current liabilities", "short_term_debt"), ("non-current liabilities", "long_term_debt")):
        held = [entry for entry in debt.get(section, []) if re.fullmatch(_LOANS, entry[0]) or entry[0] not in ("notes payable", "notes") or long_notes]
        if len(held) < 2 and not any(re.fullmatch(_BONDS, label) for label, _, _ in held):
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


def statement_figures(pages: list[tuple[str, str]], least: int = 3) -> list[Line]:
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
        if len({line.item for line in lines}) < least or not _adds_up(lines):
            continue  # One or two lines can come from any table
        for line in lines:
            found.setdefault((line.item, line.end), line)
    # Without minority interests, only the shareholders' part is printed, and it is the whole profit
    for (item, end), line in list(found.items()):
        if item == "net_profit_attributable" and ("net_profit", end) not in found and (before := found.get(("pre_tax_profit", end))) and (tax := found.get(("income_tax_expense", end))) and abs(abs(before.amount - line.amount) - abs(tax.amount)) <= 2:
            found["net_profit", end] = replace(line, item="net_profit")
    return list(found.values())


# ------------------------------------------------------------------ rows of a note that the company doesn't add up itself
_WORN = re.compile(next(pattern for _, pattern, name in _PARTS if name == "depreciation_amortisation"))
_CAPITAL = re.compile(r"(changes?|movements?) in (operating assets and liabilities|working capital)", re.I)
_BEFORE_CAPITAL = re.compile(r"before (changes?|movements?|working capital)", re.I)
_START = re.compile(r"(net )?\(?(profit|loss)\)?(/\(?(profit|loss)\)?)?( for the (year|period)|.{0,20}before .{0,20}tax(ation)?)", re.I)
_MADE = re.compile(r"(net )?cash (flows? )?(generated|provided|used|inflow|outflow|\(used in\)|from)\b.{0,40}\b(operations|operating activities)\b.*", re.I)
_NOTE_REF = re.compile(r"\(\s*notes?\b[^()]*(?:\([a-z0-9]+\)[^()]*)*\)\s*", re.I)  # "(Note (c) and Note 14)" has a digit, and would hide the figures after it
_BARE = re.compile(rf"^(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$")


@dataclass(frozen=True)
class _Entry:
    """A row with its whole label, also if the label runs over several lines."""
    label: str
    printed: tuple[str, str]
    page_id: str
    first: int  # The lines of the page that it stands on
    last: int

    def amount(self, column: int) -> Decimal:
        return _amount(self.printed[column]) or Decimal(0)  # A dash is nothing


def _entries(page_id: str, rows: list[str], start: int = 0) -> list[_Entry]:
    """Every row with two figures. Lines without a figure belong to the label of the next row, unless they are a heading."""
    made, waiting, since = [], [], start
    for place, row in enumerate(rows[start:], start):
        row = _NOTE_REF.sub("", row).strip("· ")
        match, bare = _ROW.match(row), _BARE.match(row)
        if match or (bare and waiting):
            label = " ".join([*waiting, match["label"] if match else ""]).strip(" -–—:•·").casefold()
            found = match or bare
            made.append(_Entry(label, (found["now"], found["before"]), page_id, since if waiting else place, place))
            waiting = []
        elif re.search(r"\d", re.sub(r"\([a-z0-9]{1,3}\)|\b(note|notes) \d+", "", row, flags=re.I)) or row.endswith(":") or len(row) > 110 or _MONEY.search(row) or _SECTION.match(row):
            waiting = []  # A heading, a sentence or a page foot
            if row.endswith(":"):
                made.append(_Entry(row.strip(" :").casefold(), ("", ""), page_id, place, place))
        else:
            if not waiting:
                since = place
            waiting = [*waiting, row][-3:]
            since = max(since, place - 2)
    return made


def _total(item: str, entries: list[_Entry], column: int, period: tuple[date | None, date], money: tuple[str, str], lines: dict[str, list[str]]) -> Line | None:
    """The rows added up, with all of them as the quote. None if they stand on two pages, because a quote is from one."""
    if not entries or len({entry.page_id for entry in entries}) != 1:
        return None
    printed = [entry for entry in entries if re.search(r"\d", entry.printed[column])]
    total = sum((abs(entry.amount(column)) if item in _POSITIVE else entry.amount(column) for entry in printed), Decimal(0))
    page_id = entries[0].page_id
    said = " + ".join(f"{entry.label} {entry.printed[column]}" for entry in printed)
    return Line(item, str(total), total, *money, *period, page_id, "\n".join(lines[page_id][entries[0].first: entries[-1].last + 1]), said) if printed else None


_FIRST_CAPITAL = re.compile(r"\(?(increase|decrease)\)?(\s*/\s*\(?(increase|decrease)\)?)? in (inventor|trade|receivable|deposit|prepayment|contract|properties)", re.I)


def _year_columns(head: str, periods: dict[int, tuple[date | None, date]]) -> list[tuple[date | None, date]] | None:
    """The periods of a note that prints only "2026" and "2025" above its columns, from the statement it explains."""
    years = [int(year) for year in re.findall(r"(?<![\d/])(20\d\d)(?![\d/])", "\n".join(row for row in head.split("\n") if not re.search(r"[a-z]{4,}", re.sub(r"\bnotes?\b", "", row, flags=re.I), re.I)))]
    return [periods[year] for year in years] if len(years) == 2 and years[0] == years[1] + 1 and all(year in periods for year in years) else None


def lease_notes(pages: list[tuple[str, str]], printed: list[Line]) -> list[Line]:
    """Lease debt from the note on financing liabilities, for a company whose balance sheet has no row for it. Lenovo keeps it inside "other payables"."""
    days = {line.end.year: (None, line.end) for line in printed if line.item == "total_assets"}
    for page_id, text in pages:
        if not re.search(r"reconciliation of (financing )?liabilities|financing liabilities", text[:1200], re.I):
            continue
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        held = [(match, row) for row in rows if (match := _ROW.match(row)) and re.match(r"lease liabilities\W+(non-?\W?)?current$", match["label"].strip(), re.I)]
        if len(held) != 2:
            continue
        head = "\n".join(rows[: rows.index(held[0][1])][:16])
        columns, money = _year_columns("\n".join(row for row in head.split("\n") if not _ROW.match(row)), days), _money(head)
        if columns and money:
            return [Line("lease_liabilities_noncurrent" if "non" in match["label"].lower() else "lease_liabilities_due_12m", value, amount, *money, *period, page_id, row)
                    for match, row in held for value, period in zip((match["now"], match["before"]), columns) if (amount := _amount(value)) is not None]
    return []


def filing_figures(pages: list[tuple[str, str]]) -> list[Line]:
    """The standard lines of the consolidated statements in an SEC filing. Its pages hold several statements, with " | " between the cells.

    A merger prospectus also has the statements of the other company, such as a listed cash shell. They aren't consolidated, so the heading leaves them out.
    """
    parts, printed = [], {}
    for page_id, text in pages:
        if "|" not in text or not _CONSOLIDATED.search(text):
            continue
        part: list[str] | None = None
        for row in text.split("\n"):
            if _CONSOLIDATED.match(row.strip()) and len(row) < 220 and not re.search(r"pro forma|changes in|notes to", row, re.I):
                part = []
                parts.append((page_id, part))
            elif re.match(r"\s*(TABLE OF CONTENTS|F-\d+|.{0,40}accompanying notes)", row):
                part = None
            if part is not None:
                plain = " ".join(re.sub(r"\s*\|\s*|\$", " ", row).split())
                printed[page_id, plain] = row
                part.append(plain)
    made = []
    for page_id, rows in parts:
        for line in statement_figures([(page_id, "\n".join(rows))], least=2):
            rows_of = [printed.get((page_id, row), row) for row in line.row.split("\n")]
            made.append(replace(line, row="\n".join(rows_of)))
    found: dict[tuple[str, date, date | None], Line] = {}
    for line in made:
        found.setdefault((line.item, line.end, line.start), line)
    return list(found.values())


_CONSOLIDATED = re.compile(r"^(unaudited |interim |condensed )*consolidated (interim )?(statements?|balance sheets?|income statements?|cash flow statements?)\b", re.I | re.M)


def cash_notes(pages: list[tuple[str, str]], printed: list[Line] = ()) -> list[Line]:
    """Depreciation and the change in working capital, from the table that goes from profit to cash from operations (A3.2, A4.7).

    Many companies print the parts without a total, so an agent can't save one. A live run on Tencent valued the shares without either.
    Every row of the table has to add up to the cash that the company prints. If one was missed or misread, nothing is saved.
    """
    found: dict[tuple[str, date], Line] = {}
    periods = {line.end.year: (line.start, line.end) for line in printed if line.item == "operating_cash_flow" and line.start and 350 <= (line.end - line.start).days <= 380}
    texts = [(page_id, [" ".join(row.split()) for row in text.split("\n") if row.strip()]) for page_id, text in pages]
    for index, (page_id, rows) in enumerate(texts):
        listed = any(_FIRST_CAPITAL.match(row) for row in rows) and any(re.search(r"reconciliation of (profit|loss|\()", row, re.I) for row in rows[:12])  # Lenovo prints no heading above the changes
        if not listed and not any(_CAPITAL.search(row) for row in rows) and not (index + 1 < len(texts) and any(_CAPITAL.search(row) for row in texts[index + 1][1][:40])):
            continue
        entries, lines = _entries(page_id, rows), {page_id: rows}
        begin = next((place for place, entry in enumerate(entries) if _START.search(entry.label) and entry.printed[0] and not all(re.fullmatch(r"20\d\d", text) for text in entry.printed)), None)
        if begin is None:
            continue
        if index + 1 < len(texts) and not any(_MADE.match(entry.label) and entry.printed[0] for entry in entries[begin + 1:]):  # It goes on over the page
            lines[texts[index + 1][0]] = texts[index + 1][1]
            entries += _entries(*texts[index + 1])
        end = next((place for place, entry in enumerate(entries[begin + 1:], begin + 1) if _MADE.match(entry.label) and entry.printed[0]), None)
        head = "\n".join(rows[max(0, entries[begin].first - 12): entries[begin].first])
        columns, money = _columns("cash", head) or _year_columns(head, periods), _money(head)
        if end is None or columns is None or money is None:
            continue
        turn = next((place for place in range(begin, end) if _CAPITAL.search(entries[place].label)), None)
        first = None if turn is not None else next((place for place in range(begin, end) if _FIRST_CAPITAL.match(entries[place].label)), None)
        if turn is None and first is None:
            continue
        above, below = (entries[begin:first], entries[first:end]) if turn is None else (entries[begin:turn], entries[turn + 1: end])
        if turn is not None and entries[turn].printed[0] and not _BEFORE_CAPITAL.search(entries[turn].label):
            below = [entries[turn], *below]  # "Changes in working capital" as one row with its own figure
        worn = [entry for entry in above if _WORN.fullmatch(entry.label)]
        for column, period in enumerate(columns):
            rest = sum((entry.amount(column) for entry in (*above, *below)), Decimal(0))
            if abs(rest - entries[end].amount(column)) > _ROUNDED_ROWS or len(above) < 3 or not below:
                continue
            if turn is not None and entries[turn].printed[0] and _BEFORE_CAPITAL.search(entries[turn].label) and abs(sum((entry.amount(column) for entry in above), Decimal(0)) - entries[turn].amount(column)) > _ROUNDED_ROWS:
                continue
            for item, held in (("working_capital_change", below), ("depreciation_amortisation", worn)):
                if (line := _total(item, held, column, period, money, lines)) is not None:
                    found.setdefault((item, line.end), line)
    return list(found.values())


_ROUNDED_ROWS = 4  # Each row of a table is rounded by itself, so the sum of thirty can be a little off


def expense_notes(pages: list[tuple[str, str]]) -> list[Line]:
    """Depreciation and amortisation of a part-year, from the note "Expenses by nature". An interim report often has no other place for it."""
    found: dict[tuple[str, date], Line] = {}
    for page_id, text in pages:
        printed = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        title = next((place for place, row in enumerate(printed) if re.search(r"expenses? by nature", row, re.I) and len(row) < 80), None)
        if title is None:
            continue
        clean = [_NOTE_REF.sub("· ", row).strip() or row for row in printed[title:]]  # The dot keeps a place for the label of a row that only has its figures left
        rows = _two_columns(clean) or clean
        entries = [entry for entry in _entries(page_id, rows) if entry.printed[0]]
        if not entries:
            continue
        head = "\n".join([*printed[max(0, title - 4): title], *rows[: entries[0].first]])
        columns, money = _columns("income", head), _money(head)
        worn = [entry for entry in entries if _WORN.fullmatch(entry.label)]
        whole = [entry for entry in worn if entry.label.startswith("depreciation and amorti")]
        if columns is None or money is None or not (whole or (any(entry.label.startswith("depreciation") for entry in worn) and any(entry.label.startswith("amorti") for entry in worn))):
            continue  # One of the two alone would pass for both
        for column, period in enumerate(columns):
            chosen = whole[:1] or worn
            if (line := _total("depreciation_amortisation", chosen, column, period, money, {page_id: printed[title:]})) is None:
                continue
            narrow = any("intangible" in entry.label and "land use" not in entry.label for entry in chosen) and not any("land use" in entry.label for entry in chosen)
            found.setdefault((line.item, line.end), replace(line, sum=f"{line.sum}{'. The amortisation row covers intangible assets only, without land use rights' if narrow else ''}"))
    return list(found.values())


_SUMMARY = {"revenue", "operating_profit", "pre_tax_profit", "net_profit", "net_profit_attributable", "total_assets", "total_liabilities", "total_equity", "current_assets", "current_liabilities"}


def summary_years(pages: list[tuple[str, str]]) -> list[Line]:
    """The older years from a company's own summary of three to ten years. Its statements print only two, so a third year was never found (A4.2, E1, A4.7).

    The caller compares the newest year with the statements before it uses any of this.
    """
    found: dict[tuple[str, date], Line] = {}
    for page_id, text in pages:
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        kind, years, money, days = None, [], None, []
        for place, row in enumerate(rows):
            listed = re.findall(r"\b(?:FY)?(20\d\d)\b", row)
            if 3 <= len(listed) <= 10 and not re.search(r"[a-z]{6,}", row, re.I) and [int(year) for year in listed] in (sorted(map(int, listed)), sorted(map(int, listed), reverse=True)):
                above = "\n".join(line for line in rows[max(0, place - 4): place] if not re.search(r"\d,\d{3}", line))  # Never a row of the table before
                near = "\n".join(rows[place: place + 3])
                years, money, days = [int(year) for year in listed], _money(f"{near}\n{above}"), _days(above) or days
                kind = "income" if re.search(r"years?\s+ended|for the year", above, re.I) else "balance" if re.search(r"\b(as )?at\b", above, re.I) else None
                continue
            if not (kind and years and money and days):
                continue
            figures = re.search(rf"((?:\s+{_NUMBER}){{{len(years)}}})$", row)
            if not figures or "," not in figures[1] or "%" in row:
                continue
            label = row[: figures.start()].strip(" -–—:•·").casefold()
            item = next((name for where, part, pattern, name in _LINES if where == kind and part is None and name in _SUMMARY and re.fullmatch(pattern, label)), None)
            if kind == "balance" and item is None and label in ("current assets", "current liabilities"):
                item = label.replace(" ", "_")
            if item is None:
                continue
            for year, printed in zip(years, re.findall(_NUMBER, figures[1])):
                end, amount = _last_day(year, *days[0]), _amount(printed)
                if end and amount is not None:
                    start = (end + timedelta(days=1)).replace(year=(end + timedelta(days=1)).year - 1) if kind == "income" else None
                    found.setdefault((item, end), Line(item, printed, amount, *money, start, end, page_id, row))
    return list(found.values())


_QUARTER_HEAD = re.compile(r"\b([1-4])Q\s?(20\d\d)\b")
_OF_QUARTER = {"revenue", "cost_of_sales", "operating_profit", "pre_tax_profit", "income_tax_expense", "net_profit", "net_profit_attributable", "interest_expense", "operating_cash_flow"}


def quarter_results(pages: list[tuple[str, str]]) -> list[Line]:
    """The newest quarter beside the same quarter a year before, from an income statement with a column for each. Only for a financial year that ends in December.

    Tencent's release heads its columns "3Q2026 3Q2025 2Q2026", and an interim report has the quarter beside the half-year.
    """
    made: list[Line] = []
    for page_id, text in pages:
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        columns: list[tuple[date, date]] | None = None
        place = next((index for index, row in enumerate(rows[:16]) if len(_QUARTER_HEAD.findall(row)) >= 2 and not re.search(r"[a-z]{4,}", row)), None)
        used = rows
        if place is not None:
            quarters = [(int(number), int(year)) for number, year in _QUARTER_HEAD.findall(rows[place])]
            if quarters[0][0] != quarters[1][0] or quarters[0][1] != quarters[1][1] + 1:
                continue
            columns = [(date(year, number * 3 - 2, 1), date(year, number * 3, monthrange(year, number * 3)[1])) for number, year in quarters[:2]]
            tail = rf"(?:\s+(?:{_NUMBER}|\d+%)){{{len(quarters) - 2}}}$"
            used = [re.sub(tail, "", row) if index > place and len(re.findall(rf"(?<=\s)(?:{_NUMBER})(?=\s|$)", row)) >= len(quarters) else row for index, row in enumerate(rows)]
        elif short := _two_columns(rows, quarter=True):
            used = short
            place = next((index for index, row in enumerate(used[:16]) if len(re.findall(r"\b20\d\d\b", row)) == 2 and not re.search(r"[a-z]{4,}", row)), None)
            days, years = _days("\n".join(rows[: (place or 0) + 1])), [int(year) for year in re.findall(r"\b20\d\d\b", used[place])] if place is not None else []
            if len(years) != 2 or not days or days[0][0] % 3:
                continue
            columns = [(date(year, days[0][0] - 2, 1), _last_day(year, *days[0])) for year in years]
        head = "\n".join(rows[: (place or 0) + 3])
        money = _money(head) or next(((_CURRENCY.get(match[1].upper(), match[1].upper()), match[2].lower()) for match in [re.search(r"(HK\$|US\$|RMB|HKD|USD)\s+in\s+(million|thousand|billion)", head, re.I)] if match), None)
        if not columns or not money or _kind(head) != "income":
            continue
        lines = []
        for entry in _entries(page_id, used, (place or 0) + 1):
            item = next((name for where, part, pattern, name in _LINES if where == "income" and part is None and name in _OF_QUARTER and re.fullmatch(pattern, entry.label)), None)
            if item is None and re.fullmatch(r"(attributable to:?\s*)?((equity )?(share)?holders|owners) of the (company|parent)", entry.label):
                item = "net_profit_attributable"  # The first one. The same words stand again under comprehensive income
            for column, (start, end) in enumerate(columns) if item else ():
                if (amount := _amount(entry.printed[column])) is not None and not any(line.item == item and line.end == end for line in lines):
                    lines.append(Line(item, entry.printed[column], abs(amount) if item in _POSITIVE else amount, *money, start, end, page_id, "\n".join(rows[entry.first: entry.last + 1])))
        if len({line.item for line in lines}) >= 3 and _adds_up(lines):
            made += lines
    newest = max((line.end for line in made), default=None)
    found: dict[tuple[str, date], Line] = {}
    for line in made:
        if line.end == newest or 350 <= (newest - line.end).days <= 380:
            found.setdefault((line.item, line.end), line)
    return list(found.values())


_PER_SHARE = re.compile(r"(RMB|HK\$|HKD|US\$|USD|CNY)\s*(?:yuan)?\)?\s+per\s+(?:ordinary\s+)?share", re.I)


def share_earnings(pages: list[tuple[str, str]], known: list[Line]) -> list[Line]:
    """Diluted earnings per share under an income statement. known: the lines already read, whose columns say which period each figure is for.

    With four columns the quarter stands before the longer period, and a release can have the quarter before as a third one.
    """
    made: dict[tuple[date, date], Line] = {}
    for page_id, text in pages:
        mine = {(line.start, line.end) for line in known if line.page_id == page_id and line.start and line.item in ("net_profit", "operating_profit", "pre_tax_profit", "revenue")}
        if not mine:
            continue
        by_length: dict[int, list[tuple[date, date]]] = {}
        for start, end in sorted(mine, key=lambda period: period[1], reverse=True):
            by_length.setdefault(round((end - start).days / 30.4), []).append((start, end))
        columns = [period for _, periods in sorted(by_length.items()) if len(periods) == 2 for period in periods]  # The quarter first
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        for place, row in enumerate(rows):
            heading = " ".join(rows[max(0, place - 4): place + 1])
            if not re.match(r"[-–—•·]?\s*diluted\b", row, re.I) or re.search(r"non-?\s?(ifrs|gaap|hkfrs)|adjusted", heading, re.I) or not (money := _PER_SHARE.search(heading)):
                continue
            values = re.findall(r"(?<![\w.])\(?\d+\.\d{2,4}\)?(?![\w%.])", row)
            if len(values) not in (len(columns), 3) or (len(values) == 3 and (len(columns) != 2 or not all(80 <= (end - start).days <= 95 for start, end in columns))):
                break
            for (start, end), value in zip(columns, values):
                made.setdefault((start, end), Line("earnings_per_share", value, _amount(value) or Decimal(0), _CURRENCY.get(money[1].upper(), money[1].upper()), "one", start, end, page_id, row))
            break
    return list(made.values())


def current_totals(pages: list[tuple[str, str]]) -> list[Line]:
    """Total current assets and liabilities that stand under their rows without any label. Each has to be the sum of the rows above it (L6)."""
    found: dict[tuple[str, date], Line] = {}
    carried: tuple[list, tuple[str, str]] | None = None
    for page_id, text in pages:
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        first = next((index for index, row in enumerate(rows) if (match := _ROW.match(row)) and "," in match["now"]), len(rows))
        head = "\n".join(rows[:min(first, 16)])
        if _kind(head) == "balance" and not re.search(r"statement\s+of\s+financial\s+position\s+of\s+the\s+company|notes\s+to\s+the", head, re.I) and (columns := _columns("balance", head)) and (money := _money(head)):
            carried = (columns, money)
        elif carried is None or _kind(head) not in (None, "balance"):
            carried = None
            continue
        section, sums, last = "", [Decimal(0), Decimal(0)], None
        for row in rows:
            if heading := _SECTION.match(row.rstrip(":").strip()):
                section, sums, last = heading[1].lower(), [Decimal(0), Decimal(0)], row
                continue
            bare, match = _BARE.match(row), _ROW.match(row)
            if bare and section in ("current assets", "current liabilities"):
                values = [_amount(bare["now"]), _amount(bare["before"])]
                if None not in values and all(abs(value - total) <= _ROUNDED_ROWS for value, total in zip(values, sums)):
                    for (start, end), printed, value in zip(carried[0], (bare["now"], bare["before"]), values):
                        found.setdefault((section.replace(" ", "_"), end), Line(section.replace(" ", "_"), printed, value, *carried[1], start, end, page_id, row))
                section = ""
            elif match and section:
                sums = [total + (_amount(match[name]) or 0) for total, name in zip(sums, ("now", "before"))]
    return list(found.values())


_PLACES_NAMED = re.compile(r"\b(mainland|hong kong|macau|macao|prc|china|asia|europe|america|africa|oceania|overseas|domestic|international|united states|united kingdom|japan|singapore|others? countries|geograph\w*)\b", re.I)


def revenue_parts(pages: list[tuple[str, str]], totals: dict[date, Decimal], scale: str) -> list[tuple[str, Line]]:
    """(segment, its revenue) for each period, from the rows that stand right above the company's total revenue and add up to it (O6).

    totals: the revenue of each year as the accounts print it, in `scale`. Only rows that add up in both years count, so a list of something else is never taken for it.
    """
    best: tuple[tuple, list[tuple[str, Line]]] | None = None
    for page_id, text in pages:
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        entries: list[_Entry] = []
        for place, row in enumerate(rows):
            match, bare = _ROW.match(row), re.match(rf"^(?:\d{{1,2}}(?:\([a-z]\))?\s+)?(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$", row)
            if not (match or bare):
                if re.search(r"\d", row) or row.endswith(":"):
                    entries = []
                continue
            found = bare or match
            values = (_amount(found["now"]), _amount(found["before"]))
            pair = next(((now, before) for now in totals for before in totals if now > before and values == (totals[now], totals[before]) and 350 <= (now - before).days <= 380), None)
            if pair and len(entries) >= 2:
                for size in range(2, min(len(entries), 12) + 1):
                    parts = entries[-size:]
                    if all(abs(sum((part.amount(column) for part in parts), Decimal(0)) - values[column]) <= _ROUNDED_ROWS for column in (0, 1)) and all(part.amount(0) > 0 for part in parts):
                        head = "\n".join(rows[:16])
                        rank = (bool(_PLACES_NAMED.search(" ".join(part.label for part in parts))), _kind(head) != "income", not re.search(r"segment", text, re.I), size)
                        money = _money(head)
                        if money is None or money[1] != scale:
                            break
                        made = [(part.label[:1].upper() + part.label[1:], Line("segment_revenue", part.printed[column], part.amount(column), *money, (end + timedelta(days=1)).replace(year=(end + timedelta(days=1)).year - 1), end, page_id, rows[part.last])) for part in parts for column, end in enumerate(pair)]
                        if best is None or rank < best[0]:
                            best = (rank, made)
                        break
            if match and not bare:
                entries.append(_Entry(match["label"].strip(" -–—:•·"), (match["now"], match["before"]), page_id, place, place))
    return best[1] if best and not best[0][0] else []


_COUNTED = re.compile(r"^(?:\d{1,2}\.\s+)?(?:balance\s+)?(?:as\s+)?at\s+(?P<day>\d{1,2}\s+\w+\s+20\d\d|\w+\s+\d{1,2},?\s+20\d\d)\b(?P<between>.*?)\s(?P<count>\d{1,3}(?:,\d{3}){2,})\b", re.I)


# Shares that may be issued, or that somebody holds. Xiaomi's "2,467,437,966 new Shares were available for issue" was read as all its shares, and gave a dilution of 945%
NOT_ISSUED = re.compile(r"available\s+for\s+(issue|(future\s+)?grants?)|may\s+be\s+(issued|granted)|to\s+be\s+(issued|granted)|scheme\s+mandate|(underlying|outstanding|unvested|unexercised)\s+(share\s+)?(options?|awards?|RSUs?)|repurchased|bought\s+back|treasury\s+shares", re.I)


def share_counts(pages: list[tuple[str, str]]) -> list[Line]:
    """Ordinary shares in issue at each date, from the note on share capital or the sentence on "the total number of issued shares" (E6).

    The opening count of a year is the closing count of the year before. The authorised number is never used: for Tencent it is five times as large.
    """
    found: dict[date, Line] = {}
    for page_id, text in pages:
        if not re.search(r"(number\s+of|no\.\s+of)\s+(\w+\s+){0,5}shares", text, re.I):
            continue
        note, permitted = bool(re.search(r"share\s+capital", text[:2500], re.I)), False
        for row in (" ".join(row.split()) for row in text.split("\n")):
            if re.search(r"^authori[sz]ed\b", row, re.I):
                permitted = True
            elif re.search(r"^issued\b|fully paid", row, re.I):
                permitted = False
            match = _COUNTED.match(row)
            if not match or permitted or re.search(r"authori[sz]ed", row, re.I) or NOT_ISSUED.search(row) or not (days := _days(match["day"])):
                continue
            said = re.search(r"total\s+number\s+of\s+(issued\s+)?shares|shares\s+in\s+issue", match["between"], re.I)
            if not said and (not note or re.search(r"[a-z]{4,}", re.sub(r"\b(and|january|february|march|april|may|june|july|august|september|october|november|december|audited|unaudited)\b", "", match["between"], flags=re.I), re.I)):
                continue
            day = _last_day(int(re.search(r"20\d\d", match["day"])[0]), *days[0])
            if day is None:
                continue
            day = day - timedelta(days=1) if day.day == 1 else day
            found.setdefault(day, Line("shares_outstanding", match["count"], Decimal(match["count"].replace(",", "")), "", "one", None, day, page_id, row))
    counts = [line.amount for line in found.values()]
    return list(found.values()) if counts and max(counts) < Decimal("1.5") * min(counts) else []  # Two kinds of shares, or a split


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
