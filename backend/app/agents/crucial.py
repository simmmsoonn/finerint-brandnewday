"""What a full result can't do without. It is checked while the plan is made, so a person can help before the research starts, not after it.

Everything here is code. A document that the person uploaded is counted first, so the app never asks for a file that it already has.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel

from ..data.store import OwnerStore
from ..rules.engine import about_a_loan
from ..rules.figures import code as currency_code
from ..rules.figures import SourceInfo, company_words
from ..rules.prices import price_problem, say
from ..rules.shares import priced_count
from ..rules.sources import home_of
from ..schemas import Case
from ..settings import config
from ..tools.market import NoPrice
from ..tools.report_files import period_end
from ..tools.research import is_annual_report

if TYPE_CHECKING:
    from .context import Context

WITHOUT = "Started without: "
_ANNUAL, _INTERIM = {"annual_report", "audited_accounts"}, {"interim_results"}
_NAMES = {"annual_report": "an annual report", "audited_accounts": "audited accounts", "interim_results": "an interim report", "results_announcement": "a results announcement"}


class Need(BaseModel):
    key: Literal["annual_report", "interim_report", "share_price", "old_price", "wrong_type", "wrong_company", "accounts", "existing_debts", "loan_details", "cash_and_spending", "signed_revenue", "round_terms", "exchange_rate", "capital_figures"]
    title: str  # Such as: 2026 interim report
    why: str  # Why the result needs it
    reason: str  # Why the app doesn't have it
    without: str  # What changes without it
    link: str | None = None  # The file itself, or the company's own site. Never a guess
    document_id: str | None = None  # For a file whose type doesn't fit
    suggested_type: str | None = None
    none_is_an_answer: bool = False  # The person can say that there is nothing, such as no other debts. It counts as the company's own claim


# ------------------------------------------------------------------ what a file is
def report_year(title: str, pages: list[str]) -> int | None:
    """The financial year that a report is for, from its cover. 2026 for "for the six months ended 30 June 2026"."""
    front = " ".join(pages[:6])[:12000]
    named = re.findall(r"(?:annual|interim|half[- ]year(?:ly)?)\s+(?:results|report)[^\d]{0,40}(20\d\d)|(20\d\d)(?:\s*/\s*\d\d)?\s+(?:annual|interim)\s+(?:results|report)|(?:year|months|period)\s+ended\s+(?:\d{1,2}\s+\w+|\w+\s+\d{1,2},?)\s+(20\d\d)|(20\d\d)\s*年?\s*(?:年[报報]|年度[报報]告|中期[报報]告)", f"{title} {front}", re.I)
    years = [int(year) for group in named for year in group if year]
    return max(set(years), key=lambda year: (years.count(year), year)) if years else None


def looks_like(pages: list[str]) -> str | None:
    """What a file says it is on its first pages. None if that isn't clear."""
    if is_annual_report(pages):
        return "annual_report"
    front = " ".join(pages[:4]).casefold()
    if re.search(r"(annual|final|quarterly|(first|third) quarter(ly)?) results|results announcement|results for the (year|(three|nine) months) ended", front) and "interim report" not in front:
        return "results_announcement"
    if re.search(r"interim (report|results)|half[- ]year(ly)? report|(for the )?six months ended|中期[报報]告|中期[业業][绩績]", front):
        return "interim_results"
    return None


def type_problem(chosen: str, pages: list[str]) -> str | None:
    """The type that the first pages show, if it isn't the one that was chosen. Only for reports, because the type decides how far a figure is trusted."""
    seen = looks_like(pages) if chosen in _NAMES else None
    return None if seen is None or seen == chosen or {seen, chosen} <= _ANNUAL else seen


def _names_company(case: Case, pages: list[str]) -> bool:
    words = [word for word in company_words(case.company.legal_name) if len(word) >= 3]
    text = " ".join(pages[:12]).casefold()
    code = (case.company.stock_code or "").split(".")[0].lstrip("0")
    chinese = re.search(r"[\u3400-\u9fff]{20,}", text)  # Its name can be only in Chinese there
    return not words or len(text) < 200 or bool(chinese) or any(word in text for word in words) or bool(code and re.search(rf"(?<!\d)0*{code}(?!\d)", text))


# ------------------------------------------------------------------ what is missing
def expected_years(as_of: date) -> tuple[int, int | None]:
    """(the year of the newest annual report, the year of a newer interim report or None). Hong Kong companies publish them within four and three months."""
    annual = as_of.year - 1 if as_of.month >= 5 else as_of.year - 2
    return annual, as_of.year if as_of.month >= 10 else as_of.year - 1 if as_of.month < 5 else None


def _months_on(day: date, months: int) -> date:
    year, month = divmod(day.month - 1 + months, 12)
    return (date(day.year + year + (month + 1) // 12, (month + 1) % 12 + 1, 1) - timedelta(days=1))


def reports_due(year_end: date, as_of: date) -> tuple[date | None, date | None]:
    """(a later year-end whose annual report should be out, a half-year after the newest report that should be out). From the company's own year-end: many close their books in March or June.

    Hong Kong companies publish the annual report within four months, and the interim report within three.
    """
    newest = year_end
    while _months_on(newest, 16) <= as_of:
        newest = _months_on(newest, 12)
    half = _months_on(newest, 6)
    return newest if newest > year_end else None, half if _months_on(half, 3) <= as_of else None


def needs(store: OwnerStore, case: Case, tried: dict[str, Any] | None = None, *, looked: bool = True) -> list[Need]:
    """Everything crucial that is missing now. tried: what the app's own search found out (see look_early).

    looked: False if the app hasn't looked for this company's reports yet, such as after another company was chosen on the plan page. Then it never says that they can't be found.
    """
    found: list[Need] = []
    uploads = [document for document in store.documents(case.id) if document.kind == "upload" and document.document_type in _NAMES and document.readable]
    pages = {document.id: [page.text for page in store.pages(case.id, document.id)] for document in store.documents(case.id) if document.document_type in _NAMES and document.kind in ("upload", "filing")}
    # A bank's whole report is also on its regulator's site, and is stored from there as a regulator's record. Short ones are notices, not reports
    filed = {document.id: texts for document in store.documents(case.id) if document.document_type == "regulator_record" and document.kind == "filing" and document.page_count > 10 and _names_company(case, texts := [page.text for page in store.pages(case.id, document.id)])}
    for document in uploads:
        texts = pages[document.id]
        if seen := type_problem(document.document_type, texts):
            found.append(Need(key="wrong_type", title=document.title, why="The type decides how far its figures are trusted. Only audited accounts count as fully checked.", reason=f"You chose {_NAMES[document.document_type]}, but its first pages look like {_NAMES[seen]}.",
                              without="Its figures may be trusted more or less than they should be.", document_id=document.id, suggested_type=seen))
        if not _names_company(case, texts):
            found.append(Need(key="wrong_company", title=document.title, why="Figures of another company would make the whole result wrong.", reason=f"Its first pages don't name {case.company.legal_name}.", without="Check that this is the right file.", document_id=document.id))
    if looked and case.goal in ("lender", "equity") and case.company.stock_code and not case.company.cik:
        found += _reports(store, case, {**pages, **filed}, tried or {})
    if case.goal == "equity" and case.company.stock_code:
        found += _price(case)
        found += _rate(case, pages)
    if looked and case.company_type in ("bank", "insurer") and case.goal != "startup":
        found += _capital(case, {**pages, **filed})
    if case.goal == "lender":
        found += _lender(store, case)
    if case.goal == "startup":
        found += _startup(store, case)
    return [need for need in found if NOTHING.get(need.key) not in case.assumptions]


# "None" is an answer (A1.4). It is kept among the assumptions, as the company's own claim
NOTHING = {"existing_debts": "The borrower says that it has no other debts. This is its own claim, and no document shows it.", "signed_revenue": "The company says that it has no signed revenue yet. This is its own claim."}


def _has(store: OwnerStore, case: Case, *types: str) -> bool:
    return any(document.kind == "upload" and document.readable and document.document_type in types for document in store.documents(case.id))


_MONEY = re.compile(r"\b(RMB|CNY|HKD|USD|EUR|GBP|JPY|SGD|AUD|CAD|CHF|TWD|KRW|THB|MYR|PHP|INR|IDR|ZAR|VND|MOP|KZT|MNT|BRL)\b|HK\$|US\$")
_CAPITAL = {"bank": re.compile(r"common equity tier 1|\bCET1\b|核心一[级級][资資]本", re.I), "insurer": re.compile(r"solvency|偿付能力|償付能力", re.I)}


def accounts_currency(pages: dict[str, list[str]]) -> str | None:
    """The currency that the stored reports count in: the one named most often near "million" or "thousand" on the pages of the statements."""
    counted: Counter = Counter()
    for texts in pages.values():
        for text in texts:
            head = text[:900]
            if re.search(r"statement of|income statement|balance sheet|financial (highlights|summary)", head, re.I):
                counted.update(currency_code(match) for match in re.findall(r"(HK\$|US\$|\b[A-Z]{3})\s*(?:[’'‘`]\s*000|[’'‘`(]?\s*(?:thousand|million|billion))", head, re.I) if _MONEY.fullmatch(match.upper()))
    return counted.most_common(1)[0][0] if counted else None


def _rate(case: Case, pages: dict[str, list[str]]) -> list[Need]:
    """A1.4: the exchange rate, if the accounts use another currency and the official service doesn't have it. For most currencies code reads it by itself."""
    theirs, priced = accounts_currency(pages), currency_code(case.intake.share_price_currency) or "HKD"
    known = {*config()["exchange_rates"]["columns"], "HKD"}
    if not case.intake.share_price or case.intake.fx_to_reporting_currency or theirs is None or theirs == priced or {theirs, priced} <= known:
        return []
    return [Need(key="exchange_rate", title=f"The exchange rate from {priced} to {theirs}", why=f"The price is in {priced} and the accounts are in {theirs}.", reason="The official exchange rate service doesn't have this currency.", without="The shares can't be compared with the accounts.")]


def _capital(case: Case, pages: dict[str, list[str]]) -> list[Need]:
    """A1.4: the newest capital or solvency figures of a bank or an insurer. Its reports usually have them."""
    if any(_CAPITAL[case.company_type].search(text) for texts in pages.values() for text in texts):
        return []
    words = "capital ratios" if case.company_type == "bank" else "solvency figures"
    return [Need(key="capital_figures", title=f"The newest published {words}", why=f"A {case.company_type} is judged by its {words} first.", reason="We didn't find them in the reports that we have.", without="The most important test can't be done.")]


_COUNT = r"(?<![\d,.])(\d{1,3}(?:,\d{3}){2,3})(?![\d,]|\.\d)"
# The share capital note: "Issued and fully paid" above a table that ends with "At end of period 9,092,234,841"
_CAPITAL_NOTE = re.compile(rf"^\W*(?:at|balance at|as at)\s+(?:the\s+)?end\s+of\s+(?:the\s+)?(?:financial\s+)?(?:period|year)(?:\s*/\s*(?:period|year))?\s+{_COUNT}", re.I | re.M)
# A sentence that gives the whole: "the number of total issued Shares as at 31 December 2025, being 2,641,430,142 Shares"
_WHOLE = re.compile(rf"(?:total\s+(?:number\s+of\s+)?issued\s+(?:ordinary\s+)?shares?|issued\s+share\s+capital|number\s+of\s+(?:total\s+)?(?:issued\s+)?shares(?:\s+in\s+issue)?)[^.]{{0,110}}?{_COUNT}|{_COUNT}\s+(?:ordinary\s+|issued\s+)*shares\s+(?:were\s+|are\s+)?(?:in\s+issue|issued\s+and)", re.I)


_THOUSANDS = re.compile(r"(?P<money>HK\$|US\$|RMB|\$|€|£|¥|\b[A-Z]{3})?\s*[’'‘`]\s*000\b", re.I)


def _whole_count(text: str, match: re.Match, number: str) -> int:
    """The count itself. Many tables print it in thousands: "’000 US$’000" above "2,852,822 3,654" means 2,852,822,000 shares. A live report called a company of HKD 23 billion worth HKD 23 million."""
    size = int(number.replace(",", ""))
    if re.match(r"\s*(?:,000|thousand)", text[match.start() + match[0].rfind(number) + len(number):], re.I):
        return size * 1000
    after = text[match.start() + match[0].rfind(number) + len(number):]
    if size >= 10**9 or re.match(r"\s*(?:[.;]|(?:ordinary\s+|issued\s+)*shares)", after, re.I):
        return size  # In thousands it would be more than a trillion shares, or a sentence gives the whole count in words
    rows, place = text.split("\n"), text[:match.start()].count("\n") + match[0].rstrip().count("\n")
    above = next((marks for line in reversed(rows[max(0, place - 14):place]) if (marks := [not mark["money"] for mark in _THOUSANDS.finditer(line)])), [])
    cells = re.findall(r"\(?\d[\d,]*(?:\.\d+)?\)?", rows[place])
    column = len(re.findall(r"\(?\d[\d,]*(?:\.\d+)?\)?", rows[place].split(number)[0]))
    mine = above[column] if len(above) == len(cells) and column < len(above) else bool(above) and all(above[:1])
    return size * 1000 if mine else size


# The note on earnings per share: "Weighted average number of outstanding ordinary shares (thousand shares) 25,656,635"
_AVERAGE = re.compile(r"weighted\s+average\s+number\s+of\s+(?P<words>[^\d]{0,140}?)(?P<number>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{2,6}(?:\.\d+)?)(?![\d,])", re.I)


def _average_count(pages: list[Any]) -> tuple[int, int] | None:
    """(shares, page) of the average number in issue, which the company prints beside its earnings per share. It counts every class of ordinary shares."""
    found = []
    for page in pages:
        for match in _AVERAGE.finditer(page.text):
            near = f"{page.text[max(0, match.start() - 400): match.start()]} {match['words']}"
            units = 1_000_000 if re.search(r"\(?in\s+millions?|million\s+shares|[’']?m\s+shares", match["words"], re.I) else 1000 if re.search(r"thousand|[’'‘`]\s*000", match["words"], re.I) else 1
            if units == 1 and len(match["number"].split(".")[0].replace(",", "")) < 9:  # The unit stands above the table, as in New World's "Number of shares (million)"
                units = 1000 if re.search(r"thousand\s+shares|number\s+of\s+shares\s*\(?[’'‘`]\s*000", near, re.I) else 1_000_000 if re.search(r"number\s+of\s+shares\s*\(?\s*(in\s+)?millions?|million\s+shares", near, re.I) else 0
            if units:
                found.append((int(Decimal(match["number"].replace(",", "")) * units), page.number))
    return found[0] if found else None


class ShareCount(BaseModel):
    """How many shares the company has, as its own newest report says. Price x shares stands beside the price box, so a typing mistake is easy to see (A1.2)."""
    count: str
    source: str  # Such as: Tencent Holdings interim report 2026, page 97
    printed_on: date | None = None
    per_receipt: str | None = None  # Ordinary shares behind one US receipt (ADS or ADR). A US price is for the receipt


_RECEIPT = r"(?:ADSs?|ADRs?|American\s+depositary\s+(?:shares?|receipts?))"
_NUMBER = r"(?:\d{1,3}(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|twenty|fifty|hundred|half|one-half|one-tenth)"
_RECEIPT_RATIO = re.compile(rf"(?:(?:each|one|every|(?P<many>{_NUMBER}))\s+{_RECEIPT}(?:\s*\([^)]*\))?,?\s+(?:each\s+)?(?:represent(?:s|ing)?|equals?|(?:is\s+)?equivalent\s+to)|{_RECEIPT}(?:\s*\([^)]*\))?,?\s+each\s+(?:of\s+which\s+)?represent(?:s|ing))\s+(?:the\s+right\s+to\s+receive\s+)?(?P<shares>{_NUMBER})\s+(?:of\s+(?:an?|one)\s+)?(?:Class\s+[AB]\s+|H\s+|underlying\s+|fully\s+paid\s+)*(?:ordinary\s+|common\s+)?shares?", re.I)
_WORD_NUMBERS = {word: str(number) for number, word in enumerate("one two three four five six seven eight nine ten".split(), 1)} | {"twenty": "20", "fifty": "50", "hundred": "100", "half": "0.5", "one-half": "0.5", "one-tenth": "0.1"}


def shares_per_receipt(texts: list[str]) -> str | None:
    """Read from the company's own words, such as "each ADS represents eight ordinary shares". None if the pages don't say it, or don't agree."""
    amount = lambda word: Decimal(_WORD_NUMBERS.get(word.casefold(), word))  # noqa: E731
    try:
        found = {amount(match["shares"]) / (amount(match["many"]) if match["many"] else 1) for text in texts for match in _RECEIPT_RATIO.finditer(re.sub(r"\s+", " ", text))}
    except (InvalidOperation, ZeroDivisionError):
        return None
    return format(found.pop().normalize(), "f") if len(found) == 1 else None


_CLASS = re.compile(r"(?<![\d,.])(\d{1,3}(?:,\d{3}){2,3})\s+(?:issued\s+|unlisted\s+|listed\s+)*(Class\s+[AB]|A|B|H|domestic)\s+(?:ordinary\s+)?shares\b", re.I)


def all_classes(texts: list[str]) -> int | None:
    """Every class of share together, if the report counts them apart, such as A shares on the mainland and H shares in Hong Kong. Counting one class made the value of a share five times too large."""
    for text in texts:  # One page, so that two dates are never mixed
        counts: dict[str, int] = {}
        for match in _CLASS.finditer(text):
            counts.setdefault(re.sub(r"\s+", " ", match[2]).casefold(), int(match[1].replace(",", "")))
        if len(counts) > 1:
            return sum(counts.values())
    return None


def share_count(store: OwnerStore, case: Case) -> ShareCount | None:
    """From the newest stored report that names it. The number that the report repeats most is the one in issue."""
    if case.goal != "equity":
        return None
    own = [document for document in store.documents(case.id) if document.tier in ("A", "B") and document.kind in ("upload", "filing") and document.document_type in _NAMES]
    texts = {document.id: store.pages(case.id, document.id) for document in own}
    for document in sorted(own, key=lambda document: (report_year(document.title, [page.text for page in texts[document.id][:6]]) or 0, document.document_type != "annual_report"), reverse=True):
        pages = texts[document.id]
        note = [(_whole_count(page.text, match, match[1]), page.number) for page in pages if re.search(r"issued\s+and\s+fully\s+paid|shares\s+in\s+issue|issued\s+shares", page.text, re.I) for match in _CAPITAL_NOTE.finditer(page.text)]
        # Of several sentences the largest number is the whole: the others are holdings, grants or limits
        said = [(_whole_count(page.text, match, match[1] or match[2]), page.number) for page in pages for match in _WHOLE.finditer(page.text) if not re.search(r"authori[sz]ed", match[0], re.I)]
        found = [entry for entry in note if entry[0] >= max((number for number, _ in said), default=0) / 2] or said
        # A company with two classes of shares names each class by itself. Xiaomi's 4.4 billion Class A shares were taken for all its 25.8 billion, and its value was 6 times too low
        average = _average_count(pages)
        fits = lambda number: average is None or Decimal("0.6") <= Decimal(number) / average[0] <= Decimal("1.7")  # noqa: E731
        if average and not any(fits(number) for number, _ in found):
            return ShareCount(count=str(average[0]), source=f"{document.title}, page {average[1]}, the average number of shares", printed_on=document.published_on, per_receipt=shares_per_receipt([page.text for page in pages]))
        found = [entry for entry in found if fits(entry[0])]
        if found:
            number, place = max(found, key=lambda entry: entry[0])
            if (every := all_classes([page.text for page in pages])) and every > number:
                number = every
            return ShareCount(count=str(number), source=f"{document.title}, page {place}", printed_on=document.published_on, per_receipt=shares_per_receipt([page.text for page in pages]))
    return None


def priced_shares(store: OwnerStore, case: Case) -> Decimal | None:
    """The same number in the unit of the share price, so a later split or a US receipt doesn't make the company look many times too large."""
    if (found := share_count(store, case)) is None:
        return None
    facts, documents = store.facts(case.id), {document.id: document for document in store.documents(case.id)}
    sources = {fact.id: SourceInfo(document.tier, document.published_on) for fact in facts if (document := documents.get(store.page(case.id, fact.page_id).document_id))}
    return priced_count(Decimal(found.count), found.printed_on, facts, sources, case.intake, case.company.legal_name, case.as_of_date)


def _lender(store: OwnerStore, case: Case) -> list[Need]:
    """A1.4: a smaller borrower's papers, and the loan's amount and purpose if anybody asked for a loan."""
    made, intake = [], case.intake
    if not case.company.stock_code and not case.company.cik:
        if not _has(store, case, *_ANNUAL, "bank_statements"):
            made.append(Need(key="accounts", title="Latest audited accounts, or 6 months of bank statements", why="A private company doesn't publish its accounts, so only the borrower can give them. Add the two years before as well, if they exist.", reason="They aren't among your files.", without="Most ratios can't be worked out."))
        if not _has(store, case, "loan_agreement", "facility_letter", "credit_report", "loan_application"):
            made.append(Need(key="existing_debts", title="A list of the borrower's existing debts", why="It shows what has to be paid back beside this loan.", reason="It isn't among your files.", without="Debt that isn't in the accounts can be missed.", none_is_an_answer=True))
    if about_a_loan(case, store.documents(case.id)) and not (_has(store, case, "loan_application", "facility_letter") or (intake.amount and intake.purpose)):
        lacking = " and ".join(words for words, given in (("amount", intake.amount), ("purpose", intake.purpose)) if not given)
        made.append(Need(key="loan_details", title=f"The loan's {lacking}", why="Without them the loan itself can't be tested.", reason="You gave some details of a loan, but not this.", without="The result covers the borrower only, and not this loan."))
    return made


def _startup(store: OwnerStore, case: Case) -> list[Need]:
    """A1.4: cash and spending, proof of revenue, and the terms of the round."""
    made, intake = [], case.intake
    reason = "It isn't among your files."
    if not _has(store, case, *_ANNUAL, "management_accounts", "bank_statements") and not case.company.cik:
        made.append(Need(key="cash_and_spending", title="Cash balance with its date, and monthly spending", why="They show how long the money lasts.", reason=reason, without="Nobody can say how many months are left."))
    if not _has(store, case, *_ANNUAL, "bank_statements", "loan_agreement", "other") and not case.company.cik:
        made.append(Need(key="signed_revenue", title="Proof of signed and invoiced revenue", why="A pitch deck only claims its revenue. A contract or an invoice proves it.", reason=reason, without="The revenue stays a claim.", none_is_an_answer=True))
    if not intake.proposed_amount and not intake.pre_money_valuation and not _has(store, case, "pitch_deck", "business_plan", "other"):
        made.append(Need(key="round_terms", title="The terms of this round", why="The price of the round decides what an investor can earn.", reason=reason, without="The offer itself can't be judged."))
    return made


def _reports(store: OwnerStore, case: Case, pages: dict[str, list[str]], tried: dict[str, Any]) -> list[Need]:
    held: dict[str, int] = {}
    for document in store.documents(case.id):
        if document.id not in pages or document.tier not in ("A", "B") or not document.readable:
            continue
        seen = (looks_like(pages[document.id]) if document.document_type == "regulator_record" else type_problem(document.document_type, pages[document.id])) or document.document_type
        year = report_year(document.title, pages[document.id]) or (document.published_on.year - (seen in _ANNUAL) if document.published_on else None)
        kind = "annual" if seen in _ANNUAL else "interim" if seen in _INTERIM else None
        if kind:
            held[kind] = max(held.get(kind, 0), year or case.as_of_date.year - 1)  # Without any year it gets the benefit of the doubt
    annual, interim = expected_years(case.as_of_date)
    ends = {whole: max(filter(None, (period_end(pages[document.id], whole_year=whole) for document in store.documents(case.id) if document.id in pages and document.tier in ("A", "B") and document.readable and document.document_type in (types if not whole else _ANNUAL))), default=None)
            for whole, types in ((True, _ANNUAL), (False, _INTERIM))}
    if ends[True] and ends[True] <= case.as_of_date:  # Its own year-end is known, so December isn't assumed
        later, half = reports_due(ends[True], case.as_of_date)
        annual, interim = later.year if later else held.get("annual", 0), half.year if half and not (ends[False] and ends[False] >= half) else None
        if half and held.get("interim") == half.year and ends[False] and ends[False] < half:
            held["interim"] = half.year - 1  # An older half-year that ended in the same calendar year
    unread = {entry["kind"]: entry for entry in tried.get("unread", [])}
    site = case.company.website
    home = (site if "//" in site else f"https://{site}") if site else None

    # The results announcement has the main figures, but not the notes. It is another document, so saying only "we couldn't find it" misleads
    only_results = any(document.document_type == "results_announcement" and document.id in pages and document.tier in ("A", "B") and re.search(r"annual results|final results|results for the year", " ".join(pages[document.id][:2]), re.I)
                       and (report_year(document.title, pages[document.id]) or 0) >= annual for document in store.documents(case.id))

    def why_not(kind: str) -> tuple[str, str | None]:
        if entry := unread.get(kind) or (unread.get("results") if kind == "annual" else None):
            return entry.get("reason") or "We found it, but the site that holds it doesn't allow automatic reading.", entry["url"]
        if kind == "annual" and only_results:
            return f"We have the annual results for {annual}, with the main figures. We couldn't find the full report, which also has the notes.", home
        if home and tried.get("site_problem"):
            return tried["site_problem"], home
        if tried.get("search_problem"):
            return f"{tried['search_problem']}. So we couldn't look for {'it there' if home else 'the company' + chr(39) + 's own website'}.", home
        if home:
            return "We couldn't find it on the company's own website.", home
        return "We don't know the company's own website, so there is no link we can trust.", None

    made = []
    if held.get("annual", 0) < annual:
        reason, link = why_not("annual")
        made.append(Need(key="annual_report", title=f"{annual} annual report", why="It has the audited revenue, profit, debt and cash that almost every ratio is made from, and the dates when its debt is due.", reason=reason if not held.get("annual") else f"The newest one we have is for {held['annual']}. {reason}", without="Details in the notes can be missed, such as when its debt is due." if only_results else "Most ratios can't be worked out, or they use older figures.", link=link))
    if interim and held.get("interim", 0) < interim and (ends[True] or held.get("annual", 0) < interim):
        reason, link = why_not("interim")
        made.append(Need(key="interim_report", title=f"{interim} interim report", why="It has the newest debt, cash and profit.", reason=reason if not held.get("interim") else f"The newest one we have is for {held['interim']}. {reason}", without="The ratios use figures that are up to a year older.", link=link))
    return made


def _price(case: Case) -> list[Need]:
    why, intake = "Without the price, nobody can say if the shares are worth it.", case.intake
    if not intake.share_price:
        return [Need(key="share_price", title="Share price", why=why, reason="Our AI agent can't collect live share prices, because many price websites don't allow it.", without="No return or target price can be worked out, so the result can't be Buy.")]
    if intake.share_price_date and (problem := price_problem(intake.share_price_date, case.as_of_date)):
        return [Need(key="old_price", title="A newer share price", why=why, reason=f"{problem}.", without=f"The price of {say(intake.share_price_date)} is used, and the report says so.")]
    return []


# ------------------------------------------------------------------ while the plan is made
def look_early(ctx: "Context") -> None:
    """Fetches the company's own reports before the plan is shown. What can't be read becomes a question to the person."""
    from .research import bring_own_reports

    fetch_price(ctx)
    case = ctx.case
    if case.goal == "startup" or case.company.cik or not case.company.stock_code:
        return
    ctx.say("intake", "Checking if we can read the company's newest annual and interim reports", "started")
    bring_own_reports(ctx)


NO_PRICE_GIVEN = "The share price wasn't given, so no return or target price can be worked out."


def fetch_price(ctx: "Context") -> None:
    """The share price from Yahoo Finance or the backup, if the person gave none. They see it on the plan page with its date and source, and can change it."""
    case = ctx.case
    if case.goal != "equity" or case.intake.share_price or not case.company.stock_code or not ctx.services.market.ready():
        return
    try:
        quote = ctx.services.market.closing_price(case.company.stock_code, min(case.as_of_date, date.today()))
    except NoPrice as problem:
        ctx.say("intake", f"{problem}, so we'll ask you for the share price")
        return
    intake = case.intake.model_copy(update={"share_price": quote.price, "share_price_currency": quote.currency, "share_price_date": quote.day, "share_price_source": quote.source})
    ctx.store.update_case(ctx.case_id, intake=intake, assumptions=[text for text in case.assumptions if text != NO_PRICE_GIVEN])
    ctx.say("intake", f"Found the share price of {quote.day}: {quote.currency} {quote.price}")


def company_key(case: Case) -> str:
    return f"{case.company.legal_name.casefold()}|{case.company.stock_code or ''}"


def tried_before(store: OwnerStore, case: Case) -> dict[str, Any] | None:
    """What the early look found out, if it was for the company that the case is about now."""
    run = store.latest_run(case.id)
    tried = (run or {}).get("state", {}).get("own_reports") if run else None
    if not tried or tried.get("company") != company_key(case):
        return None
    # The website can be new: without search credits nobody finds it, and the person gives it on the approval screen. Then the reports are looked for again
    fresh_site = "website" in tried and not tried.get("stored") and home_of(case.company.website) and home_of(case.company.website) != home_of(tried["website"])
    return None if fresh_site else tried


def started_without(store: OwnerStore, case: Case, *, looked: bool = True) -> list[str]:
    """One sentence for each thing that the person went on without."""
    return [f"{WITHOUT}{need.title}. {need.without}" for need in needs(store, case, tried_before(store, case), looked=looked) if not need.key.startswith("wrong_")]


def refresh_without(store: OwnerStore, case_id: str) -> None:
    """Before a new run or an update: what the person has added since is no longer "made without"."""
    case = store.get_case(case_id)
    if any(text.startswith(WITHOUT) for text in case.assumptions):
        store.update_case(case_id, assumptions=[*started_without(store, case), *(text for text in case.assumptions if not text.startswith(WITHOUT))])


def drop_early(store: OwnerStore, case: Case) -> None:
    """The person chose another company, so the reports that were fetched for the first one go.

    Before the research, everything that isn't an upload was fetched by code. The list of the last look isn't enough: after a restart in the middle of it, that list is empty.
    """
    for document in store.documents(case.id):
        if document.kind != "upload":
            store.delete_document(case.id, document.id)


