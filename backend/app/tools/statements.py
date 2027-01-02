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
_DAY = rf"(?:(?P<m1>{'|'.join(_MONTHS)})\s+(?P<d1>\d{{1,2}})|(?<!\d)(?P<d2>\d{{1,2}})\s+(?P<m2>{'|'.join(_MONTHS)}))"
_KINDS = (("income", r"statements?\s+of\s+(?:profit\s+(?:or|and)\s+loss|comprehensive\s+income|income|operations)|income\s+statements?"), ("balance", r"statements?\s+of\s+financial\s+position|balance\s+sheets?"), ("cash", r"statements?\s+of\s+cash\s+flows?|cash\s+flow\s+statements?"))
_MONEY = re.compile(r"(?P<currency>HK\$|US\$|RMB|HKD|USD|CNY)\s*(?:[’'‘`]\s*000|[’'‘`(]?\s*(?P<word>thousands?|millions?|billions?|m\b|mn\b)|in\s+(?P<later>thousands?|millions?))", re.I)
_CURRENCY = {"HK$": "HKD", "US$": "USD", "CNY": "RMB"}
_NUMBER = r"\(?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?\d+(?:\.\d+)?\)?|[–—-]"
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
    ("income", None, r"financ(e|ing) (costs?|expenses?)|interest expenses?", "interest_expense"),
    ("income", None, r"(profit|loss|\(loss\)/profit|profit/\(loss\)) before (income )?tax(ation)?", "pre_tax_profit"),
    ("income", None, r"(income tax( expense| charge)?|taxation( charge)?|tax (expense|charge))", "income_tax_expense"),
    ("income", None, r"(net )?(profit|loss|\(loss\)/profit|profit/\(loss\)) for the (year|period)", "net_profit"),
    ("income", None, r"(net )?(profit|loss) for the (year|period) attributable to (owners|equity (share)?holders|(equity )?shareholders) of the company", "net_profit_attributable"),
    ("balance", None, r"total assets", "total_assets"), ("balance", None, r"total current assets", "current_assets"), ("balance", None, r"total non-current assets", "_noncurrent_assets"), ("balance", None, r"total non-current liabilities", "_noncurrent_liabilities"), ("balance", None, r"total current liabilities", "current_liabilities"),
    ("balance", None, r"total liabilities", "total_liabilities"), ("balance", None, r"total equity|net assets|equity attributable to (owners|shareholders) of the company and total equity", "total_equity"), ("balance", None, r"inventories", "inventory"), ("balance", None, r"(trade|accounts) receivables?(, net)?", "receivables"),
    ("balance", None, r"trade payables", "payables"), ("balance", None, r"goodwill", "goodwill"),
    ("balance", None, r"(bank balances and cash|cash and cash equivalents|cash and bank balances|bank and cash balances|bank balances, deposits and cash)", "cash_unrestricted"),
    ("balance", "current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings|short[- ]term (bank )?borrowings)", "short_term_borrowings"),
    ("balance", "non-current liabilities", r"((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings|long[- ]term (bank )?borrowings)", "long_term_borrowings"),
    ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due within one year", "short_term_borrowings"), ("balance", None, r"(un)?secured (bank )?(borrowings|loans)\W+due after one year", "long_term_borrowings"),
    ("balance", "current liabilities", r"lease liabilities", "lease_liabilities_due_12m"), ("balance", "non-current liabilities", r"lease liabilities", "lease_liabilities_noncurrent"),
    ("cash", None, r"net cash (generated |inflow |provided )?(from|by) operating activities|net cash (used in|\(used in\)/(generated )?from) operating activities|net cash (generated from|from)/\(used in\) operating activities|net cash (in)?flows? (generated |provided )?(from|by) operating activities", "operating_cash_flow"),
    ("cash", "operating activities", r"(finance costs?|interest expenses?)", "interest_expense"),
    ("cash", None, r"(income |profits )?tax(es)? paid|income tax paid.*", "cash_tax"), ("cash", None, r"dividends? paid( to (?!.*(non.?controlling|minority|holders? of perpetual)).*)?", "dividends_paid"),
    ("cash", None, r"dividends? received from (associates|joint ventures|an associate|a joint venture|associates and joint ventures).*", "associate_dividends_received"),
    ("cash", "operating activities", r"interest paid", "interest_paid"), ("cash", "operating activities", r"interest received", "interest_received"),
    ("cash", None, r"(payments? of|repayments? of|(principal|capital) (portion|elements?) of) lease (liabilities|payments|rentals).*", "lease_payments"),
)
# Figures that many Hong Kong companies print in several rows without a total. Code adds the rows of one statement up.
_PARTS: tuple[tuple[str, str, str], ...] = (
    ("financing activities", r"(interim |final |special )?(dividends?|distributions?) (paid|made)?.*(?<!received)", "dividends_and_distributions"),
    ("financing activities", r"(?!.*\b(awards?|scheme|plan|trust|trustee|subsidiar\w*|non-controlling|subject to|options?)\b)((cash )?(payments?|paid|consideration paid|outflows?) (for|on|of|to) )?(the )?((repurchases?|re-purchases?|buy-?\s?backs?|purchases? and cancellation) of (the )?((company|group)[’'`]?s? )?(own |ordinary |treasury |issued |common )*(shares?|stock)|(ordinary |own )?shares? (repurchased?|re-purchased?|buy-?\s?backs?|bought back)|purchases? of (treasury|own) (shares?|stock)).*", "share_buybacks"),
    ("operating activities", _WRITTEN_OFF_ROW, "depreciation_amortisation"), ("operating activities", INTANGIBLES_ROW, "impairment_of_intangibles"),
    ("investing activities", r"((refunds? (of|from)\s*/\s*)?\(?(purchases?|additions?|payments?|acquisitions?|prepayments?) (of|to|for|on)(\s*(/|and)\s*\(?(purchases?|additions?|payments?|acquisitions?|prepayments?|deposits?) (of|to|for|on))*\)?( the)?( (purchases?|acquisitions?|additions?) (of|to))?( obtaining)? (?!.*(subsidiar|associate|joint venture|business|financial|investments?\b(?! propert)))(.*(property|plant|equipment|construction[- ]in[- ]progress|intangible|land use|leasehold land|right-of-use|software|investment propert)).*|capital expenditures?( paid)?)", "capital_spending"),
)
# Money that customers paid in advance stands among the current and among the non-current liabilities. Only both together are the figure
_ADVANCES = re.compile(r"contract liabilities|deferred (revenue|income from customers)|(receipts?|payments? received|deposits? received|advances? received) in advance( from customers)?|(advances?|deposits?|receipts? in advance)( received)? from customers|customers?[’']? (deposits|advances)|advance payments from customers", re.I)
# Cash that the company can't use. It stands among the current and among the non-current assets, and both together are the figure
_RESTRICTED = re.compile(r"(restricted|pledged|charged)( bank)?( cash| deposits?| balances?| (time|term|fixed|bank) deposits?)( and (cash|(pledged|restricted)( bank)? (deposits?|balances?)))?( at banks?| with banks?)?(,? (current|non-current)( portion)?)?|(bank )?(cash|deposits?|balances?) (pledged|restricted|charged)( as (security|collateral).*)?", re.I)
_LONG_DEPOSITS = re.compile(r"(?!.*(restricted|pledged|within three months|(?<!more than )(?<!over )three months or less))((short|long)[- ]term )?(bank |term |time |fixed |structured )+deposits?( (at|with|placed (at|with)) banks?)?( with (an? )?(initial|original)? ?(terms?|maturit(y|ies)) .*(over|more than|beyond|exceeding) .*)?|(bank )?deposits? with (an? )?(initial|original)? ?(terms?|maturit(y|ies)) .*(over|more than|beyond|exceeding) .*", re.I)
_CLOSING = re.compile(r"(?:total )?(non-current assets|current assets|non-current liabilities|current liabilities)", re.I)
_OF_SECTION = {"current assets": "current_assets", "current liabilities": "current_liabilities", "non-current assets": "_noncurrent_assets", "non-current liabilities": "_noncurrent_liabilities"}
# Debt that stands in several rows of a balance sheet: bank loans, and bonds or notes beside them. Together they are the company's short-term or long-term debt.
_LOANS = r"(((bank|interest-bearing|bank and other|other|unsecured|secured)?\s*borrowings?)|bank loans( and other borrowings)?|interest-bearing bank (and other )?borrowings|(current (portion|maturities|part) of )?(long|short)[- ]term (bank )?(borrowings|loans))"
# Some companies print a name or a year before it, such as "2025 ABC Convertible Bonds"
_BONDS = r"(?!.*\b(component|derivatives?|interest|options?|fair value|of)\b)([\w&.'’-]+\s+){0,3}(convertible|exchangeable|senior|guaranteed)\s+(notes|bonds|debentures)( payable)?|((senior|medium[- ]term|convertible|exchangeable|guaranteed|unsecured|corporate)\s+)*(notes|bonds|debentures)( payable)?|bonds and notes( payable)?|notes and bonds( payable)?|debt securities( issued)?"
_POSITIVE = {"share_buybacks", "cost_of_sales", "interest_expense", "depreciation_amortisation", "capital_spending", "cash_tax", "dividends_paid", "interest_paid", "interest_received", "lease_payments", "associate_dividends_received"}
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
    if found := money_of(text):
        return found["currency"], found["scale"]
    if re.search(r"thousand|million|billion|\b000\b", text, re.I):
        return None  # A scale that can't be read isn't whole dollars
    # "(Expressed in United States dollars unless otherwise indicated)": whole dollars
    whole = re.search(r"expressed in (United States|US|U\.S\.|Hong Kong) dollars|expressed in (renminbi)", text, re.I)
    return ("RMB" if whole[2] else "HKD" if whole[1].lower().startswith("hong") else "USD", "one") if whole else None


# An interim income statement often has four columns: the newest quarter of both years, then the half-year or the nine months of both years. The longer one is used
_FOUR = re.compile(rf"^(?P<label>.*?)\s+(?P<shorter>(?:{_NUMBER})\s+(?:{_NUMBER}))\s+(?P<longer>(?:{_NUMBER})\s+(?:{_NUMBER}))$")


_EACH = re.compile(rf"^(?P<label>.*?)\s+(?P<a>{_NUMBER})\s+(?P<b>{_NUMBER})\s+(?P<c>{_NUMBER})\s+(?P<d>{_NUMBER})$")


def _every_other(rows: list[str], *, quarter: bool = False) -> list[str] | None:
    """Columns printed as quarter, half-year, quarter, half-year, under the years 2026 2026 2025 2025. Keeps the longer period of both years, or only the quarter."""
    years = next((place for place, row in enumerate(rows[:30]) if len(found := re.findall(r"\b(20\d\d)\b", row)) == 4 and found[0] == found[1] and found[2] == found[3] and int(found[0]) == int(found[2]) + 1), None)
    if years is None:
        return None
    spans = [match[1].lower() for match in re.finditer(r"(three|six|nine|[369])[\s-]+months?\s+ended", "\n".join(rows[:years]), re.I)]
    size = {"three": 3, "3": 3, "six": 6, "6": 6, "nine": 9, "9": 9}
    last = [size[span] for span in spans[-4:]]
    if len(last) < 4 or last[:2] != last[2:] or last[0] == last[1]:
        return None
    if quarter and 3 not in last:
        return None
    kept = ("a", "c") if (last[0] > last[1]) != quarter else ("b", "d")
    length, short = min(last) if quarter else max(last), []
    for place, row in enumerate(rows):
        found = _EACH.match(row)
        if place == years:
            numbers = re.findall(r"\b20\d\d\b", row)
            short.append(f"{numbers[0]} {numbers[2]}")
        elif place < years and re.search(r"months?\s+ended", row, re.I) and len(re.findall(r"months?\s+ended", row, re.I)) > 1:
            short.append(f"{length} months ended")
        else:
            short.append(f"{found['label']} {found[kept[0]]} {found[kept[1]]}" if found and place > years else row)
    return short


def _two_columns(rows: list[str], *, quarter: bool = False) -> list[str] | None:
    """The rows with only the longer period of four columns, or only the quarter. None if the page doesn't have four."""
    head = "\n".join(rows[:30])
    if mixed := _every_other(rows, quarter=quarter):
        return mixed
    years = next((place for place, row in enumerate(rows[:30]) if len(found := re.findall(r"\b(20\d\d)\b", row)) == 4 and found[:2] == found[2:] and int(found[0]) == int(found[1]) + 1), None)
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
        if kind == "balance" and "assets" not in (section or "") and _ADVANCES.fullmatch(label):  # A short balance sheet has no headings
            parts.setdefault("customer_advances", []).append((place, label, (match["now"], match["before"]), place))
        if kind == "balance" and "liabilities" not in (section or "") and _RESTRICTED.fullmatch(label):
            parts.setdefault("cash_restricted", []).append((place, label, (match["now"], match["before"]), place))
        if kind == "balance" and "liabilities" not in (section or "") and _LONG_DEPOSITS.fullmatch(label):
            parts.setdefault("term_deposits", []).append((place, label, (match["now"], match["before"]), place))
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
                whole_sum = sum(_amount(text) for text in printed)
                total = abs(whole_sum)  # A refund among the payments comes off
                check = f"Every row of {where} was read: together they give its printed total" if where in whole_sections else "It is the printed total of its rows" if whole and len(held) > 2 else None
                pieces = tuple(Piece(entry[1], ("" if (amount < 0) == (whole_sum < 0) else "-") + entry[2][column].strip("()"), page_id, "\n".join(printed_rows[entry[3]: entry[0] + 1])) for entry in used if (amount := _amount(entry[2][column])) is not None)
                made.append(Line(item, printed[0] if len(printed) == 1 else str(total), total, *money, start, end, page_id, "\n".join(printed_rows[used[0][3]: used[-1][0] + 1]), _as_sum(printed) if len(printed) > 1 else None, pieces if len(pieces) > 1 else (), check))
                if item == "customer_advances":  # The start-up rules know the same money by this name (S1)
                    made.append(replace(made[-1], item="customer_prepayments"))
    return made, (kind, columns, money, section, long_notes, sums)


def _total_of(held: list[tuple]) -> list[tuple]:
    """The row that is the sum of all the others, in both columns. Added to its own parts, it would double the figure."""
    amounts = [[abs(_amount(text) or 0) for text in entry[2]] for entry in held]
    return [entry for entry, own in zip(held, amounts) if len(held) > 2 and any(own) and all(abs(sum(other[column] for other in amounts) - 2 * own[column]) <= 2 for column in (0, 1))]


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
    for lines in groups:  # Restricted cash can stand on two pages of one balance sheet: the non-current part, and the current part
        for line in lines:
            if line.item == "cash_restricted" and (first := found.get((line.item, line.end))) and first.page_id != line.page_id and first in lines and (line.currency, line.scale) == (first.currency, first.scale):
                rows = (*(first.pieces or (Piece("restricted cash", first.value, first.page_id, first.row),)), *(line.pieces or (Piece("restricted cash", line.value, line.page_id, line.row),)))
                found[line.item, line.end] = replace(first, value=str(first.amount + line.amount), amount=first.amount + line.amount, sum=" + ".join(piece.value for piece in rows), pieces=rows, check=None)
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
# The heading over the rows, which a label of two lines right under it can pick up: "Adjustments for: Depreciation of property, plant and equipment"
_HEADING_BEFORE = re.compile(r"^.{0,40}?\badjust(ed|ments?|ing)\b(\s+(for|to|of))?(\s+(the following|non-?\s?cash|items?|reconcile)\b[^:]{0,80}?:?)?[\s:–—-]*(?=(total\s+)?(depreciation|amorti[sz]ation|impairments?|write-?\s?offs?)\b)", re.I)
_WORN_WORDS = re.compile(r"\b(depreciation|amorti[sz]ation)\b", re.I)


def _own_label(label: str) -> str:
    """A label without the heading that stands over it."""
    return _HEADING_BEFORE.sub("", label.strip()).strip(" -–—:•·")


def _missed(label: str) -> bool:
    """True if a row names depreciation in a way that code doesn't know, so a total without it could be too low. Costs of loans, grants and income are left out on purpose."""
    found = _WORN_WORDS.search(label)
    if found and re.search(r"\b(excluding|excludes?|excl\.?|before|other than|except( for)?|net of|without)\s+(the\s+)?$", label[: found.start()], re.I):
        return False  # "Content costs (excluding amortisation of intangible assets)" says that it holds none
    return bool(found) and not _WRITTEN_OFF.fullmatch(_own_label(label)) and bool(_WRITTEN_OFF.fullmatch(label[found.start():]))

_INTANGIBLES = re.compile(INTANGIBLES_ROW, re.I)


_DATED = rf"(?P<day>{re.sub('[?]P<[a-z0-9]+>', '', _DAY)},?\s+20\d\d)"
_LOAN_WORDS = r"(?:(?:bank|interest-bearing|external|outstanding|bank and other|other)\s+)*(?:borrowings?|loans?)"
_NO_LOANS = re.compile(rf"(?:as\s+(?:at|of)|at|on)\s+{_DATED}[^.;]{{0,60}}?\b(?:did\s+not\s+have(?:\s+any)?|had\s+no|has\s+no|have\s+no|there\s+(?:was|were)\s+no)\s+{_LOAN_WORDS}\s*(?=[.,;(]|and\s+(?:no|had|did|there)|or\s+(?:other\s+)?(?:debts?|indebtedness)|nor\b|$)"
                       rf"|\b(?:did\s+not\s+have(?:\s+any)?|had\s+no|has\s+no|have\s+no|there\s+(?:was|were)\s+no)\s+{_LOAN_WORDS}\s+(?:as\s+(?:at|of)|at|on)\s+{re.sub('P<day>', 'P<later>', _DATED)}", re.I)
_BORROWED_ROW = re.compile(r"\b(borrowings?|(?<!due from )loans?|bonds?|debentures?|convertible|(senior|medium[- ]term|corporate|promissory) notes|notes payable|overdrafts?|commercial papers?|finance leases?)\b(?!.*\b(receivables?|granted|to (an? )?(associate|joint|third|employee|customer)))", re.I)


def no_loans(pages: list[tuple[str, str]], printed: list[Line]) -> list[Line]:
    """Debt of zero, if the report says that there are no borrowings at a date and the balance sheet of that date has no row for any.

    Without it the newest balance sheet counted as incomplete, and the ratios fell back on the one from half a year before. The sentence alone isn't enough: a company with
    bonds can also say that it has no bank borrowings.
    """
    made: dict[tuple[str, date], Line] = {}
    texts = dict(pages)
    for page_id, text in pages:
        for found in _NO_LOANS.finditer(text):
            said = " ".join((found["day"] or found["later"]).replace(",", " ").split())
            days = _days(said)
            end = _last_day(int(said[-4:]), *days[0]) if days else None
            sheet = [line for line in printed if line.end == end and line.start is None]
            if {"total_assets", "total_liabilities"} - {line.item for line in sheet} or any(line.item in ("short_term_debt", "long_term_debt", "short_term_borrowings", "long_term_borrowings", "total_debt_reported") and line.amount for line in sheet):
                continue
            rows = [plain_row(" ".join(row.split())) for name in {line.page_id for line in sheet} for row in texts.get(name, "").split("\n")]
            column = "now" if end == max(line.end for line in printed if line.page_id == sheet[0].page_id) else "before"  # A loan of last year that is repaid now is fine
            if any((match := _ROW.match(row)) and _BORROWED_ROW.search(match["label"]) and _amount(match[column]) for row in rows):
                continue
            begins = max((match.end() for match in re.finditer(r"[.。:]\s+|\n\s*\n", text[:found.start()])), default=0)
            quote = text[max(begins, found.start() - 200): (re.search(r"\.(?=\s|$)|\n\s*\n|$", text[found.end():]).end() + found.end())].strip()
            for item in ("short_term_debt", "long_term_debt"):
                made.setdefault((item, end), Line(item, "0", Decimal(0), sheet[0].currency, sheet[0].scale, None, end, page_id, quote[:600], check="The report says that there are no borrowings, and its balance sheet has no row for any"))
    return list(made.values())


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
        running, held, intangibles, label_above, done, missed = [Decimal(0), Decimal(0)], [], [], [], False, False
        for page_id, printed, plain in rows[first: first + 75]:
            match = two.match(plain)
            if match and re.search(r"\d,\d{3}", match["label"]):  # A table by segment, with six or eight columns. Its last two figures aren't this year and last year
                missed = True
                break
            if not match:
                alone = re.fullmatch(rf"(?P<now>{_NUMBER})\s+(?P<before>{_NUMBER})", plain)
                if alone is None:
                    label_above = [*label_above, (printed, plain)][-3:] if plain and len(plain) < 110 else label_above
                    continue
                match = alone
            label = (match.groupdict().get("label") or "").strip(" -–—:•·")
            # A label over two, three or four lines. The line before it can be a heading, so the shortest one that fits counts
            longer = [(count, _own_label(" ".join([*(plain for _, plain in label_above[len(label_above) - count:]), label]))) for count in range(len(label_above) + 1)]
            full = longer[-1][1]
            amounts = [_amount(match[name]) or Decimal(0) for name in ("now", "before")]
            subtotal = any(running) and all(abs(one - other) <= 3 for one, other in zip(amounts, running))
            if _TO_CASH.fullmatch(label) or _TO_CASH.fullmatch(full):
                done = subtotal
                break
            if not subtotal:
                running = [one + other for one, other in zip(running, amounts)]
                for wanted, into in ((_WRITTEN_OFF, held), (_INTANGIBLES, intangibles)):
                    if fits := next(((count, words) for count, words in longer if wanted.fullmatch(words)), None):
                        count, name = fits
                        into.append((name, (match["now"], match["before"]), page_id, "\n".join([*(line for line, _ in label_above[len(label_above) - count:]), printed])))
                        break
                else:
                    missed = missed or _missed(full)
            label_above = []
        if not held or (not done and len(held) < 2) or missed:  # A total without one of its rows is worse than none: a researcher then looks for it
            continue
        for item, rows_held, column, (begin, end) in ((item, rows_held, column, span) for item, rows_held in (("depreciation_amortisation", held), ("impairment_of_intangibles", intangibles)) for column, span in enumerate(columns)):
            pieces = tuple(Piece(name, values[column].strip("()"), page_id, source) for name, values, page_id, source in rows_held if _amount(values[column]) is not None)
            if not pieces or (item, end) in made and made[item, end].check:
                continue
            total = sum(abs(_amount(piece.value)) for piece in pieces)
            made[item, end] = Line(item, pieces[0].value if len(pieces) == 1 else str(total), total, *money, begin, end, pieces[0].page_id, pieces[0].row, " + ".join(piece.value for piece in pieces) if len(pieces) > 1 else None,
                             pieces if len(pieces) > 1 else (), "Every row of the note was read: together they lead from the profit to the cash from operations" if done else None)
    return list(made.values())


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
    ends = {line.end for line in printed if line.item == "total_assets"}
    days = {end.year: (None, end) for end in sorted(ends)}
    for page_id, text in pages:
        if not re.search(r"reconciliation of (financing )?liabilities|financing liabilities", text[:1200], re.I):
            continue
        rows = [" ".join(row.split()) for row in text.split("\n") if row.strip()]
        held = [(match, row) for row in rows if (match := _ROW.match(row)) and re.match(r"lease liabilities\W+(non-?\W?)?current$", match["label"].strip(), re.I)]
        if len(held) != 2:
            continue
        head = "\n".join(rows[: rows.index(held[0][1])][:16])
        above, money = "\n".join(row for row in head.split("\n") if not _ROW.match(row)), _money(head)
        columns = _year_columns(above, days)
        if columns is None and (dated := _columns("balance", above)) and all(end in ends for _, end in dated):  # An interim note: "September 30, March 31," above "2026 2026"
            columns = dated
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
            pieces = tuple(replace(piece, row="\n".join(printed.get((page_id, row), row) for row in piece.row.split("\n"))) for piece in line.pieces)
            made.append(replace(line, row="\n".join(rows_of), pieces=pieces))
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
        worn = [] if any(_missed(entry.label) for entry in above if entry.printed[0]) else [entry for entry in above if _WORN.fullmatch(_own_label(entry.label))]
        for column, period in enumerate(columns):
            rest = sum((entry.amount(column) for entry in (*above, *below)), Decimal(0))
            if abs(rest - entries[end].amount(column)) > _ROUNDED_ROWS or len(above) < 3 or not below:
                continue
            if turn is not None and entries[turn].printed[0] and _BEFORE_CAPITAL.search(entries[turn].label) and abs(sum((entry.amount(column) for entry in above), Decimal(0)) - entries[turn].amount(column)) > _ROUNDED_ROWS:
                continue
            for item, held in (("working_capital_change", below), ("depreciation_amortisation", worn)):
                if (line := _total(item, held, column, period, money, lines)) is not None:
                    found.setdefault((item, line.end), replace(line, check="Every row of the table was read: together they give the printed cash from operations"))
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
        worn = [] if any(_missed(entry.label) for entry in entries) else [entry for entry in entries if _WORN.fullmatch(_own_label(entry.label))]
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
                        found.setdefault((section.replace(" ", "_"), end), Line(section.replace(" ", "_"), printed, value, *carried[1], start, end, page_id, row, check="The rows above add up to it"))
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
