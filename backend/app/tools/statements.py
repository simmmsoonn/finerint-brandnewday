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

from ..data.structure import money_of, plain_row, without_sidebar

_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_DAY = rf"(?:(?P<m1>{'|'.join(_MONTHS)})\s+(?P<d1>\d{{1,2}})|(?P<d2>\d{{1,2}})\s+(?P<m2>{'|'.join(_MONTHS)}))"
_KINDS = (("income", r"statements?\s+of\s+(?:profit\s+(?:or|and)\s+loss|comprehensive\s+income|income|operations)|income\s+statements?"), ("balance", r"statements?\s+of\s+financial\s+position|balance\s+sheets?"), ("cash", r"statements?\s+of\s+cash\s+flows?|cash\s+flow\s+statements?"))
_MONEY = re.compile(r"(?P<currency>HK\$|US\$|RMB|HKD|USD|CNY)\s*(?:[’'‘`]\s*000|[’'‘`(]?\s*(?P<word>thousands?|millions?|billions?|m\b|mn\b)|in\s+(?P<later>thousands?|millions?))", re.I)
_CURRENCY = {"HK$": "HKD", "US$": "USD", "CNY": "RMB"}
_NUMBER = r"\(?\d{1,3}(?:,\d{3})+\)?|\(?\d+(?:\.\d+)?\)?|[–—-]"
_ROW = re.compile(rf"^(?P<label>[^\d]*?[A-Za-z)][^\d]*?)\s+(?:(?:\d{{1,2}}(?:\([a-z]+\))?(?:\s*(?:,|and|&)\s*\d{{1,2}})?)\s+)?(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$")

# What the business wrote off on its assets. Writing off the costs of a loan is interest, and a grant or a discount is income
_WRITTEN_OFF_ROW = (r"(?!.*\b(grants?|income|discounts?|premiums?|subsid\w+|fees?|(?<!development )(?<!software )costs?)\b)"
                    r"(?!.*\bamorti[sz]ation\b.*\b(finance|interest|issue|issuance|loans?|borrowings?|facilit(y|ies)|notes?(?!\s*\d)|bonds?|debts?|(bank|arrangement|upfront) charges?)\b)(total )?(depreciation|amorti[sz]ation)\b.*")
# A row about intangibles alone. One that also holds amortisation, goodwill or fixed assets can't be split
INTANGIBLES_ROW = (r"(?!.*\b(amorti[sz]ation|goodwill|property|plant|equipment|right-of-use|revers\w+|receivables?|inventor(y|ies)|gains?)\b)(?=.*\b(impairments?|impaired|write-?\s?offs?|written[- ]?off)\b)"
                   r"(?=.*\b(intangibles?|software|development (costs?|expenditures?)|trade ?marks?|patents?|licen[cs]es?)\b).*")
# (statement, section or None, pattern of the label, figure name). The first that fits wins.
_LINES: tuple[tuple[str, str | None, str, str], ...] = (
    ("income", None, r"(operating|total|net|total operating|total net)?\s*revenues?|turnover", "revenue"),
    ("income", None, r"cost of (sales|revenues?|goods sold|services)", "cost_of_sales"),
    ("income", None, r"(operating (profit|loss|\(loss\)/profit|profit/\(loss\))|(profit|loss|\(loss\)/profit|profit/\(loss\)) from operations)", "operating_profit"),
    ("income", None, r"depreciation and amorti[sz]ation", "depreciation_amortisation"),
    ("income", None, r"(bank )?interest income|finance income", "_interest_income"),
    ("income", None, r"(?!.*comprehensive)share of .*(associat.*joint venture|joint venture.*associat).*", "_share_of_both"),
    ("income", None, r"(?!.*comprehensive)share of .*associat.*", "_share_of_associates"), ("income", None, r"(?!.*comprehensive)share of .*joint venture.*", "_share_of_ventures"),
    ("income", None, r"finance (costs?|expenses?)|interest expenses?", "interest_expense"),
    ("income", None, r"(profit|loss|\(loss\)/profit|profit/\(loss\)) before (income )?tax(ation)?", "pre_tax_profit"),
    ("income", None, r"(income tax( expense| charge)?|taxation( charge)?|tax (expense|charge))", "income_tax_expense"),
    ("income", None, r"(net )?(profit|loss|\(loss\)/profit|profit/\(loss\)) for the (year|period)", "net_profit"),
    ("income", None, r"(net )?(profit|loss) for the (year|period) attributable to (owners|equity (share)?holders|(equity )?shareholders) of the company", "net_profit_attributable"),
    ("balance", None, r"total assets", "total_assets"), ("balance", None, r"total current assets", "current_assets"), ("balance", None, r"total non-current assets", "_noncurrent_assets"), ("balance", None, r"total non-current liabilities", "_noncurrent_liabilities"), ("balance", None, r"total current liabilities", "current_liabilities"),
    ("balance", None, r"total liabilities", "total_liabilities"), ("balance", None, r"total equity|net assets|equity attributable to (owners|shareholders) of the company and total equity", "total_equity"), ("balance", None, r"inventories", "inventory"), ("balance", None, r"trade receivables(, net)?", "receivables"),
    ("balance", None, r"trade payables", "payables"), ("balance", None, r"goodwill", "goodwill"),
    ("balance", None, r"(bank balances and cash|cash and cash equivalents|cash and bank balances|bank and cash balances|bank balances, deposits and cash)", "cash_unrestricted"),
    ("balance", "current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings)", "short_term_borrowings"),
    ("balance", "non-current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings)", "long_term_borrowings"),
    ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due within one year", "short_term_borrowings"), ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due after one year", "long_term_borrowings"),
    ("balance", "current liabilities", r"lease liabilities", "lease_liabilities_due_12m"), ("balance", "non-current liabilities", r"lease liabilities", "lease_liabilities_noncurrent"),
    ("cash", None, r"net cash (generated |inflow |provided )?(from|by) operating activities|net cash (generated from|from)/\(used in\) operating activities|net cash (in)?flows? (generated |provided )?(from|by) operating activities", "operating_cash_flow"),
    ("cash", "operating activities", r"(finance costs?|interest expenses?)", "interest_expense"),
    ("cash", None, r"(income |profits )?tax(es)? paid|income tax paid.*", "cash_tax"), ("cash", None, r"dividends? paid( to (?!.*(non.?controlling|minority|holders? of perpetual)).*)?", "dividends_paid"),
    ("cash", None, r"dividends? received from (associates|joint ventures|an associate|a joint venture|associates and joint ventures).*", "associate_dividends_received"),
    ("cash", "operating activities", r"interest paid", "interest_paid"), ("cash", "operating activities", r"interest received", "interest_received"),
    ("cash", None, r"(payments? of|repayments? of|(principal|capital) (portion|elements?) of) lease (liabilities|payments|rentals).*", "lease_payments"),
)
# Figures that many Hong Kong companies print in several rows without a total. Code adds the rows of one statement up.
_PARTS: tuple[tuple[str, str, str], ...] = (
    ("financing activities", r"(interim |final |special )?(dividends?|distributions?) (paid|made)?.*(?<!received)", "dividends_and_distributions"),
    ("operating activities", _WRITTEN_OFF_ROW, "depreciation_amortisation"), ("operating activities", INTANGIBLES_ROW, "impairment_of_intangibles"),
    ("investing activities", r"((purchases?|additions?|payments?|acquisitions?|prepayments?) (of|to|for|on)( the)?( (purchases?|acquisitions?|additions?) (of|to))?( obtaining)? (?!.*(subsidiar|associate|joint venture|business|financial|investments?\b))(.*(property|plant|equipment|construction[- ]in[- ]progress|intangible|land use|leasehold land|right-of-use|software|investment propert)).*|capital expenditures?( paid)?)", "capital_spending"),
)
# Money that customers paid in advance stands among the current and among the non-current liabilities. Only both together are the figure
_ADVANCES = re.compile(r"contract liabilities|deferred (revenue|income from customers)|(receipts?|payments? received|deposits? received|advances? received) in advance( from customers)?|(advances?|deposits?|receipts? in advance)( received)? from customers|customers?[’']? (deposits|advances)|advance payments from customers", re.I)
_CLOSING = re.compile(r"(?:total )?(non-current assets|current assets|non-current liabilities|current liabilities)", re.I)
_OF_SECTION = {"current assets": "current_assets", "current liabilities": "current_liabilities", "non-current assets": "_noncurrent_assets", "non-current liabilities": "_noncurrent_liabilities"}
# Debt that stands in several rows of a balance sheet: bank loans, and bonds or notes beside them. Together they are the company's short-term or long-term debt.
_LOANS = r"(((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?)|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings)"
# Some companies print a name or a year before it, such as "2025 ABC Convertible Bonds"
_BONDS = r"(?!.*\b(component|derivatives?|interest|options?|fair value|of)\b)([\w&.'’-]+\s+){0,3}(convertible|exchangeable|senior|guaranteed)\s+(notes|bonds|debentures)( payable)?|((senior|medium[- ]term|convertible|exchangeable|guaranteed|unsecured|corporate)\s+)*(notes|bonds|debentures)( payable)?|bonds and notes( payable)?|notes and bonds( payable)?|debt securities( issued)?"
_POSITIVE = {"cost_of_sales", "interest_expense", "depreciation_amortisation", "capital_spending", "cash_tax", "dividends_paid", "interest_paid", "interest_received", "lease_payments", "associate_dividends_received"}
_NOTE = re.compile(r"\s+\d{1,2}(?:\s*\([a-z]+\))*(?:\s*[,&]\s*\d{1,2}(?:\([a-z]+\))*)*$", re.I)  # A note number after a heading, such as "Cash flows from financing activities 31(b)" or only "31"
_SECTION = re.compile(r"^(non-current liabilities|current liabilities|non-current assets|current assets|(?:cash flows? from )?operating activities|(?:cash flows? from )?investing activities|(?:cash flows? from )?financing activities|equity|capital and reserves)$", re.I)


@dataclass(frozen=True)
class Piece:
    """One printed row that is part of a figure."""
    label: str
    value: str
    page_id: str
    row: str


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
    pieces: tuple[Piece, ...] = ()
    check: str | None = None  # Which printed figure it agrees with, in words. None if there was nothing to compare it with
    worked_out: bool = False  # The company prints no such line, so code made it from other lines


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
    months = 6 if lasts("(?:six|\\b6)") or re.search(r"half[- ]year\s+ended", head, re.I) else 12 if re.search(r"years?\s+ended", head, re.I) or lasts("(?:twelve|\\b12)") else 9 if lasts("(?:nine|\\b9)") else None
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
    found = money_of(text)
    return (found["currency"], found["scale"]) if found else None


# An interim income statement often has four columns: the newest quarter of both years, then the half-year or the nine months of both years. The longer one is used
_FOUR = re.compile(rf"^(?P<label>.*?)\s+(?P<shorter>(?:{_NUMBER})\s+(?:{_NUMBER}))\s+(?P<longer>(?:{_NUMBER})\s+(?:{_NUMBER}))$")


_EACH = re.compile(rf"^(?P<label>.*?)\s+(?P<a>{_NUMBER})\s+(?P<b>{_NUMBER})\s+(?P<c>{_NUMBER})\s+(?P<d>{_NUMBER})$")


def _every_other(rows: list[str]) -> list[str] | None:
    """Columns printed as quarter, half-year, quarter, half-year, under the years 2026 2026 2025 2025. Keeps the longer period of both years."""
    years = next((place for place, row in enumerate(rows[:30]) if len(found := re.findall(r"\b(20\d\d)\b", row)) == 4 and found[0] == found[1] and found[2] == found[3] and int(found[0]) == int(found[2]) + 1), None)
    if years is None:
        return None
    spans = [match[1].lower() for match in re.finditer(r"(three|six|nine|[369])[\s-]+months?\s+ended", "\n".join(rows[:years]), re.I)]
    size = {"three": 3, "3": 3, "six": 6, "6": 6, "nine": 9, "9": 9}
    last = [size[span] for span in spans[-4:]]
    if len(last) < 4 or last[:2] != last[2:] or last[0] == last[1]:
        return None
    kept = ("a", "c") if last[0] > last[1] else ("b", "d")
    longer, short = max(last), []
    for place, row in enumerate(rows):
        found = _EACH.match(row)
        if place == years:
            numbers = re.findall(r"\b20\d\d\b", row)
            short.append(f"{numbers[0]} {numbers[2]}")
        elif place < years and re.search(r"months?\s+ended", row, re.I) and len(re.findall(r"months?\s+ended", row, re.I)) > 1:
            short.append(f"{longer} months ended")
        else:
            short.append(f"{found['label']} {found[kept[0]]} {found[kept[1]]}" if found and place > years else row)
    return short


def _two_columns(rows: list[str]) -> list[str] | None:
    """The rows with only the last two of four columns. None if the page doesn't have four."""
    head = "\n".join(rows[:30])
    if mixed := _every_other(rows):
        return mixed
    years = next((place for place, row in enumerate(rows[:30]) if len(found := re.findall(r"\b(20\d\d)\b", row)) == 4 and found[:2] == found[2:] and int(found[0]) == int(found[1]) + 1), None)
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


def _read(page_id: str, text: str, carried: tuple | None) -> tuple[list[Line], tuple | None]:
    """The lines of one page. carried: the statement of the page before, which often goes on."""
    printed_rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
    clean = [plain_row(row) for row in printed_rows]
    rows = _two_columns(clean) or clean
    first = next((index for index, row in enumerate(rows) if re.search(rf"\d,\d{{3}}\)?\s+(?:{_NUMBER})$|(?:{_NUMBER})\s+\(?\d{{1,3}},\d{{3}}\)?$", row)), len(rows))
    head = "\n".join(without_sidebar(rows[:first])[:16])
    kind, money = _kind(head), _money(head)
    columns = _columns(kind, head) if kind else None
    section, notes_before = "", carried is not None and carried[4]
    sums: dict[str, list[Decimal]] = {}  # What the rows of each section come to so far, to compare with its printed total
    if not (kind and money and columns):
        if carried is None:
            return [], None
        kind, columns, money, section = carried[0], _columns(carried[0], head) or carried[1], money or carried[2], carried[3]
        sums = {name: list(held) for name, held in carried[5].items()}
    made: list[Line] = []
    debt: dict[str, list[tuple[str, str, tuple[str, str]]]] = {}
    above: list[int] = []  # The lines without figures right above, which can be the start of a label
    parts: dict[str, list[tuple[int, str, tuple[str, str], int]]] = {}
    totals: dict[str, Line] = {}
    whole_sections: set[str] = set()
    for place, row in enumerate(rows):
        if heading := _SECTION.match(_NOTE.sub("", row.rstrip(":").strip())):
            section, above = re.sub(r"^cash flows? from ", "", heading.group(1).lower()), []
            continue
        alone = re.fullmatch(rf"(?:\d{{1,2}}(?:\([a-z]+\))*\s+)?(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})", row)
        waiting = rows[above[-1]] if above else ""
        match = _ROW.match(row) or (_ROW.match(f"{waiting} {row}") if alone and waiting else None)  # The figures can stand alone under their label
        both = [_amount(text) or Decimal(0) for text in (match["now"], match["before"])] if match else [_amount(alone[name]) or Decimal(0) for name in ("now", "before")] if alone else None
        held = sums.setdefault(section, [Decimal(0), Decimal(0)]) if section else None
        ends = held is not None and both is not None and any(held) and all(abs(one - other) <= 3 for one, other in zip(both, held))
        if not match:
            if ends and kind == "balance" and section in _OF_SECTION:  # An unnamed subtotal. Its own rows say what it is
                for printed, (start, end) in zip((alone["now"], alone["before"]), columns):
                    if (amount := _amount(printed)) is not None:
                        totals[f"{section} {end}"] = Line(_OF_SECTION[section], printed, amount, *money, start, end, page_id, printed_rows[place], check=f"The rows of {section} add up to it")
            elif both and held is not None:
                held[:] = [one + other for one, other in zip(held, both)]
            if both:
                above = []
            elif row:  # A line that was only Chinese doesn't part a label from its figures
                above = [*above, place][-3:] if not re.search(r"\d", row) and len(row) < 110 else []
            continue
        label = match["label"].strip(" -–—:•·\uf0b7").casefold()
        header = all(re.fullmatch(r"(19|20)\d\d", match[name]) for name in ("now", "before"))  # "Notes 2025 2024" above the columns isn't RMB 2,025 million of notes
        closing = bool(re.match(r"net cash\b.*\b(operating|investing|financing)\b|cash (used in|generated from|from).*\b(investing|financing) activities", label))
        if closing and ends:
            whole_sections.add(section)
        elif held is not None and not header and not (ends and _CLOSING.fullmatch(label)):
            held[:] = [one + other for one, other in zip(held, both)]
        first_line = place
        longer = [(place, label)]
        for count in range(1, len(above) + 1):  # A label over two, three or four lines
            longer.append((above[-count], " ".join([*(rows[line] for line in above[-count:]), match["label"] if not alone else ""]).strip(" -–—:").casefold()))
        if not header and kind == "balance" and section in ("current liabilities", "non-current liabilities") and (re.fullmatch(_LOANS, label) or re.fullmatch(_BONDS, label)):
            debt.setdefault(section, []).append((label, printed_rows[place], (match["now"], match["before"])))
        if kind == "balance" and section in ("current liabilities", "non-current liabilities") and _ADVANCES.fullmatch(label):
            parts.setdefault("customer_advances", []).append((place, label, (match["now"], match["before"]), place))
        if kind == "cash":
            first_line, full, part = next(((start, words, name) for start, words in longer for where, pattern, name in _PARTS if where == section and re.fullmatch(pattern, words) and not re.search(r"received from|^(proceeds|repayment|receipt)", words)), (place, label, None))
            if part:
                parts.setdefault(part, []).append((place, full, (match["now"], match["before"]), first_line))
                if part != "dividends_and_distributions":  # The row is also a figure of its own: dividends_paid
                    above = []
                    continue
        item = next((name for where, part, pattern, name in _LINES if where == kind and (part is None or part == section) and re.fullmatch(pattern, label)), None)
        if item is None and not re.search(r"received from|paid to", waiting, re.I) or (item is None and kind == "cash"):  # A label over two lines, not a list under a heading
            for start, words in longer[1:]:
                if item := next((name for where, part, pattern, name in _LINES if where == kind and (part is None or part == section) and re.fullmatch(pattern, words)), None):
                    first_line = start
                    break
        above = []
        if item is None:
            continue
        for printed, (start, end) in zip((match["now"], match["before"]), columns):
            amount = _amount(printed)
            if amount is None or (abs(amount) < 100 and "," not in printed and money[1] == "thousand"):
                continue  # A dash, or a note number that was taken for a figure
            made.append(Line(item, printed, abs(amount) if item in _POSITIVE else amount, *money, start, end, page_id, "\n".join(printed_rows[first_line: place + 1]),
                             check=f"The rows of {section} add up to it" if (closing and ends) or (kind == "balance" and ends) else None))
    made += totals.values()
    long_notes = kind == "balance" and (notes_before or any(re.fullmatch(_BONDS, label) for label, _, _ in debt.get("non-current liabilities", [])))
    made += _debt_totals(debt, columns, money, page_id, long_notes) if kind == "balance" else []
    for item, held in parts.items():
        whole = [entry for entry in held if re.fullmatch(r"depreciation and amorti[sz]ation( expenses?)?|capital expenditures?( paid)?", entry[1])] or _total_of(held)
        used = whole[:1] or held
        where = next((where for where, _, name in _PARTS if name == item), "")
        for column, (start, end) in enumerate(columns):
            printed = [entry[2][column] for entry in used if _amount(entry[2][column]) is not None]
            if printed:
                total = sum(abs(_amount(text)) for text in printed)
                check = f"Every row of {where} was read: together they give its printed total" if where in whole_sections else "It is the printed total of its rows" if whole and len(held) > 2 else None
                pieces = tuple(Piece(entry[1], entry[2][column].strip("()"), page_id, "\n".join(printed_rows[entry[3]: entry[0] + 1])) for entry in used if _amount(entry[2][column]) is not None)
                made.append(Line(item, printed[0] if len(printed) == 1 else str(total), total, *money, start, end, page_id, "\n".join(printed_rows[used[0][3]: used[-1][0] + 1]), " + ".join(text.strip("()") for text in printed) if len(printed) > 1 else None, pieces if len(pieces) > 1 else (), check))
    return made, (kind, columns, money, section, long_notes, sums)


def _total_of(held: list[tuple]) -> list[tuple]:
    """The row that is the sum of all the others, in both columns. Added to its own parts, it would double the figure."""
    amounts = [[abs(_amount(text) or 0) for text in entry[2]] for entry in held]
    return [entry for entry, own in zip(held, amounts) if len(held) > 2 and any(own) and all(abs(sum(other[column] for other in amounts) - 2 * own[column]) <= 2 for column in (0, 1))]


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


def inside_borrowings(pages: list[str], totals: set[Decimal]) -> set[str]:
    """Which kinds of debt are already inside the borrowings line of a balance sheet: {"convertible_bonds", "finance_leases"}.

    One company prints its bonds beside its loans, another puts both in one line and splits them up only in the note. The note proves which it is:
    its rows add up to that line. A live run added US$3.4 billion of bonds to a line that held them already. totals: the lines as printed.
    """
    found: set[str] = set()
    for text in pages:
        rows = []
        for row in text.split("\n"):
            numbers = re.search(rf"(?:^|\s)(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$", plain_row(row))
            rows.append((plain_row(row)[: numbers.start()].strip(), [abs(_amount(numbers[name]) or Decimal(0)) for name in ("now", "before")]) if numbers else None)
        for place, held in enumerate(rows):
            for column in (0, 1) if held else ():
                if not held[1][column] or held[1][column] not in totals:
                    continue
                total, names = Decimal(0), []
                for label, amounts in filter(None, rows[max(0, place - 10): place][::-1]):
                    total += amounts[column]
                    names.append(re.sub(r"\s*\([a-z]+\)$|\s*[–—-]\s*(non-)?current$", "", label.casefold()).strip() if amounts[column] else "")
                    if total >= held[1][column]:
                        break
                if len(names) > 1 and abs(total - held[1][column]) <= 2:
                    found |= {kind for kind, pattern in (("convertible_bonds", r".*\bconvertible\b.*"), ("finance_leases", r"(obligations under )?finance leases?( liabilities| obligations)?|lease liabilities")) if any(re.fullmatch(pattern, name) for name in names)}
    return found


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
    _add_totals(found)
    _work_out_operating_profit(found)
    for line in depreciation_in_notes(pages, [line for lines in groups for line in lines]):
        if (held := found.get((line.item, line.end))) is None or (line.check and not held.check):
            found[line.item, line.end] = line
    _compare(found)
    return [line for (item, _), line in found.items() if not item.startswith("_")]


def _add_totals(found: dict[tuple[str, date], Line]) -> None:
    """Total assets and total liabilities, if the balance sheet prints only the two subtotals that they are made of."""
    for total, first, second in (("total_assets", "_noncurrent_assets", "current_assets"), ("total_liabilities", "_noncurrent_liabilities", "current_liabilities")):
        for end in {end for _, end in found}:
            one, two = found.get((first, end)), found.get((second, end))
            if (total, end) in found or one is None or two is None or (one.currency, one.scale) != (two.currency, two.scale):
                continue
            amount = one.amount + two.amount
            pieces = tuple(Piece(name, line.value, line.page_id, line.row) for name, line in ((first.strip("_").replace("noncurrent", "non-current").replace("_", " "), one), (second.replace("_", " "), two)))
            found[total, end] = replace(two, item=total, value=str(amount), amount=amount, sum=f"{one.value} + {two.value}", pieces=pieces, check=None)


# Figures of one statement that have to fit together: (the names, what they come to). The sign tells whether one is added or taken off
_FITS: tuple[tuple[str, tuple[tuple[str, int], ...], str], ...] = (
    ("total_assets", (("total_liabilities", 1), ("total_equity", 1)), "Liabilities and equity come to the same total"),
    ("total_assets", (("_noncurrent_assets", 1), ("current_assets", 1)), "Non-current and current assets come to the same total"),
    ("total_liabilities", (("_noncurrent_liabilities", 1), ("current_liabilities", 1)), "Non-current and current liabilities come to the same total"),
)


def _work_out_operating_profit(found: dict[tuple[str, date], Line]) -> None:
    """Many companies print no operating profit. Then it is the profit before tax with the finance costs added back, without interest income and the share of associates' profit.

    A live report on a large company had no ratio on interest or debt at all for this reason. The result agreed with the EBIT that the company states in its own text, in all four periods.
    """
    for (item, end), before in list(found.items()):
        costs = found.get(("interest_expense", end))
        if item != "pre_tax_profit" or ("operating_profit", end) in found or costs is None or costs.start != before.start:
            continue
        others = [line for name in ("_interest_income", "_share_of_both", "_share_of_associates", "_share_of_ventures") if (line := found.get((name, end))) and line.start == before.start and (line.currency, line.scale) == (before.currency, before.scale)]
        if (costs.currency, costs.scale) != (before.currency, before.scale):
            continue
        amount = before.amount + abs(costs.amount) - sum(line.amount for line in others)
        names = {"_interest_income": "interest income"}
        told = f"profit before tax {before.value} + finance costs {costs.value.strip('()')}" + "".join(f" - {names.get(line.item, 'share of profit of associates and joint ventures')} {line.value}" for line in others)
        pieces = tuple(Piece(re.sub(r"\s+[\d(–—-].*$", "", line.row)[:200] or line.item.strip("_"), f"{line.amount:f}", line.page_id, line.row) for line in (before, costs, *others))
        found["operating_profit", end] = replace(before, item="operating_profit", value=str(amount), amount=amount, sum=told, pieces=pieces, check=None, worked_out=True)


def _compare(found: dict[tuple[str, date], Line]) -> None:
    """Marks each figure that the other figures of the same date confirm."""
    for end in {end for _, end in found}:
        def mark(items: list[str], words: str) -> None:
            for item in items:
                if (line := found.get((item, end))) and not line.check:
                    found[item, end] = replace(line, check=words)

        for whole, made_of, words in _FITS:
            lines = [found.get((name, end)) for name, _ in made_of]
            if (top := found.get((whole, end))) and all(lines) and abs(top.amount - sum(line.amount * sign for line, (_, sign) in zip(lines, made_of))) <= 2 and not any(line.sum and whole in ("total_assets",) and line.item == "total_assets" for line in (top,)):
                if top.sum and words.startswith("Non-current"):
                    continue  # Added up from these two, so they can't confirm it
                mark([whole, *(name for name, _ in made_of)], words)
        before, tax, net = (found.get((name, end)) for name in ("pre_tax_profit", "income_tax_expense", "net_profit"))
        if before and tax and net and abs(abs(before.amount - net.amount) - abs(tax.amount)) <= 2:
            mark(["pre_tax_profit", "income_tax_expense", "net_profit"], "Profit before tax less tax is the net profit")


_RECONCILED = re.compile(r"(\(?(profit|loss|gain)\)?\s*/?\s*)+(before|for the)\b.*", re.I)
_TO_CASH = re.compile(r"(net )?cash (flows? )?(generated|used|inflow|from|\(used)\b.*\boperati(ons|ng activities).*", re.I)
_WRITTEN_OFF = re.compile(_WRITTEN_OFF_ROW, re.I)
_INTANGIBLES = re.compile(INTANGIBLES_ROW, re.I)


def depreciation_in_notes(pages: list[tuple[str, str]], lines: list[Line]) -> list[Line]:
    """Depreciation and amortisation, and impairment of intangibles, from the note that leads from the profit to the cash from operations.

    Many companies print it only there, in two to five rows without a total. The note proves itself: all its rows have to come to its last one.
    """
    lengths = {(line.start, line.end) for line in lines if line.start}
    rows = [(page_id, printed, plain_row(printed)) for page_id, text in pages for printed in (" ".join(row.split()) for row in text.split("\n")) if printed]
    made: dict[tuple[str, date], Line] = {}
    two = re.compile(rf"^(?P<label>.*?[A-Za-z)].*?)\s+(?:\d{{1,2}}(?:\([a-z]+\))*\s+)?(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})$")
    for first, (_, _, row) in enumerate(rows):
        start = two.match(row)
        if not start or not _RECONCILED.fullmatch(start["label"].strip()):
            continue
        head = "\n".join(without_sidebar([plain for _, _, plain in rows[max(0, first - 40): first]])[-12:])
        if not re.search(r"cash|operati", head, re.I):
            continue
        columns, money = _columns("cash", head), _money(head)
        if columns is None:  # The note often says only "2026 2025". The statements of the same report tell the dates
            years = next((found for line in reversed(head.split("\n")) if len(found := re.findall(r"\b(20\d\d)\b", line)) == 2), None)
            columns = [next((period for period in sorted(lengths, key=lambda one: one[0]) if period[1].year == int(year)), None) for year in years] if years and years[0] > years[1] else None
        if money is None:
            money = next(((line.currency, line.scale) for line in lines), None)
        if columns is None or None in columns or money is None:
            continue
        running, held, intangibles, label_above, done = [Decimal(0), Decimal(0)], [], [], [], False
        for page_id, printed, plain in rows[first: first + 75]:
            match = two.match(plain)
            if not match:
                alone = re.fullmatch(rf"(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})", plain)
                if alone is None:
                    label_above = [*label_above, (printed, plain)][-3:] if plain and len(plain) < 110 else label_above
                    continue
                match = alone
            label = (match.groupdict().get("label") or "").strip(" -–—:•·")
            full = " ".join([*(plain for _, plain in label_above), label]).strip(" -–—:")
            amounts = [_amount(match[name]) or Decimal(0) for name in ("now", "before")]
            subtotal = any(running) and all(abs(one - other) <= 3 for one, other in zip(amounts, running))
            if _TO_CASH.fullmatch(label) or _TO_CASH.fullmatch(full):
                done = subtotal
                break
            if not subtotal:
                running = [one + other for one, other in zip(running, amounts)]
                for wanted, into in ((_WRITTEN_OFF, held), (_INTANGIBLES, intangibles)):
                    if name := next((words for words in (label, full) if wanted.fullmatch(words)), None):
                        source = printed if wanted.fullmatch(label) else "\n".join([*(line for line, _ in label_above), printed])
                        into.append((name, (match["now"], match["before"]), page_id, source))
                        break
            label_above = []
        if not held or (not done and len(held) < 2):
            continue
        for item, rows_held, column, (begin, end) in ((item, rows_held, column, span) for item, rows_held in (("depreciation_amortisation", held), ("impairment_of_intangibles", intangibles)) for column, span in enumerate(columns)):
            pieces = tuple(Piece(name, values[column].strip("()"), page_id, source) for name, values, page_id, source in rows_held if _amount(values[column]) is not None)
            if not pieces or (item, end) in made and made[item, end].check:
                continue
            total = sum(abs(_amount(piece.value)) for piece in pieces)
            made[item, end] = Line(item, pieces[0].value if len(pieces) == 1 else str(total), total, *money, begin, end, pieces[0].page_id, pieces[0].row, " + ".join(piece.value for piece in pieces) if len(pieces) > 1 else None,
                             pieces if len(pieces) > 1 else (), "Every row of the note was read: together they lead from the profit to the cash from operations" if done else None)
    return list(made.values())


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
