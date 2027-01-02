"""Tools that save, compare and check evidence, and the ones that plan and finish the work."""
from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field, field_validator

from ..data.quotes import about_something_else, find_quote, in_cents, in_percentage_row, is_percentage, number_in_quote, prints_nil, with_points, years_ahead
from ..data.store import NotFound, new_id
from ..data.structure import plain_row, row_of
from ..rules.agree import Side, already_happened, amounts_added, both_true, opinions_added, two_spellings
from ..rules.checks import is_forecast
from ..rules.compare import compare, compare_words
from ..rules.conditions import is_condition
from ..rules.engine import about_a_loan
from ..rules.figures import _LOOKS_AHEAD, NET_INVESTING, SCALES, company_words, fact_amount, forward_multiple, is_trailing, own_label, same_company
from ..schemas import Action, BorrowerType, Company, CompanyType, Decision, Fact, Judgement, Question, Scale, Section, SectionKey, Sentence
from ..settings import checklist, config, event_rules, figure_names, figures_for
from ..rules.claims import bare_claim
from .base import Arguments, ToolProblem, clipped, tool
from .companies import fill_in, same_record
from .services import has_id_number
from .statements import INTANGIBLES_ROW, NOT_ISSUED

if TYPE_CHECKING:
    from ..agents.context import Context

_CURRENCIES = {"CNY": "RMB", "RMB": "RMB", "¥": "RMB", "US$": "USD", "$": "USD", "USD": "USD", "HK$": "HKD", "HKD": "HKD"}
# Shown in brackets as money going out, but kept as positive amounts.
_POSITIVE = {"share_buybacks", "capital_spending", "maintenance_capex", "impairment_losses", "impairment_of_intangibles", "one_off_losses", "one_off_losses_no_cash", "lease_payments", "dividends_paid", "dividends_and_distributions", "cost_of_sales", "interest_expense", "cash_tax",
             "depreciation_amortisation", "short_term_debt", "long_term_debt", "total_debt_reported", "short_term_borrowings", "long_term_borrowings", "total_liabilities", "current_liabilities", "interest_capitalised", "unrealised_bond_losses", "interest_paid", "interest_received", "debt_due_by_year", "principal_due_12m", "debt_repayable_on_demand", "on_demand_due_after_12m", "one_off_gains_after_tax", "latest_quarter_one_off_gains"}


_UNITS = {"million": r"(?:HK\$|US\$|RMB|HKD|USD|CNY|人民币|人民幣|港币|港幣|\$)\s*(?:['’]?million|mn?\b)|\bin\s+(?:\w+\s+){0,4}millions?\b|百[万萬]元", "thousand": r"['’]000\b|\bin\s+(?:\w+\s+){0,4}thousands?\b|千元", "billion": r"(?:HK\$|US\$|RMB|HKD|USD|CNY)\s*['’]?billion|\bin\s+(?:\w+\s+){0,4}billions?\b"}


_SAYS = {"million": r"million|\dmn?\b|百[万萬]", "thousand": r"thousand|['’]000|千", "billion": r"billion|\dbn\b|十[亿億]"}  # A sentence such as "RMB69.1 billion" names its own unit


def _text_of(ctx: "Context", page_id: str) -> str:
    """The page's words. Nothing for an ID that isn't stored, which the store itself refuses with a clear message."""
    try:
        return ctx.store.page(ctx.case_id, page_id).text
    except NotFound:
        return ""


def page_scales(text: str) -> set[str]:
    """The units that a page names for its money. A page can name more than one, and then nothing is concluded from it."""
    return {scale for scale, words in _UNITS.items() if re.search(words, text, re.I)}


# Money that somebody asks for or offers. A form or a term sheet prints it in full, and no table of accounts stands around it to check it against
_ASKED_FOR = {"new_loan_amount", "collateral_value", "pre_money_valuation", "new_investment"}


def _check_asked_for(args: "SaveFact", value: str, page: str) -> None:
    """A live run saved a loan of "HK$10,000,000" as 10,000,000 million. The quote has to name the unit, or a small number has to stand on a page that names it."""
    if args.item not in _ASKED_FOR or args.scale == "one" or re.search(_SAYS.get(args.scale, r"(?!)"), args.quote, re.I):
        return
    if abs(Decimal(value)) >= 100_000 or args.scale not in page_scales(page):
        raise ToolProblem(f"Nothing in the quote says that {value} is in {args.scale}s. If the page prints the amount in full, set scale to one. If it counts in {args.scale}s, quote the words that say so")


def _summed_by_code(ctx: "Context", args: "SaveFact", value: str) -> str | None:
    """What code added up for the same figure and period, if the agent's figure is another one."""
    months = lambda start, end: round((end - start).days / 30.4) if start and end else 0  # noqa: E731
    given = Decimal(value) * SCALES[args.scale]
    for fact in ctx.store.facts(ctx.case_id):
        if fact.item == args.item and fact.saved_by == "code" and fact.value and fact.period_end == args.period_end and months(fact.period_start, fact.period_end) == months(args.period_start, args.period_end) and abs(abs(given) - fact_amount(fact)) > abs(given) / 100:
            return f"{fact.currency} {fact.value} {fact.scale}"
    return None


def clean_number(value: Any) -> Any:
    """'11,432.3' and '(55.8)' as printed in accounts become '11432.3' and '-55.8'. Floats are refused later."""
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if not isinstance(value, str):
        return value
    text = with_points(value.strip()).replace(",", "").replace("\u2212", "-").replace(" ", "")
    if match := re.fullmatch(r"\((\d+(?:\.\d+)?)\)", text):
        return f"-{match.group(1)}"
    return text.rstrip("%x") or None


def tax_sign(value: str, quote: str) -> str:
    """Income tax expense as a positive number, and a tax credit as a negative one.

    Accounts print a charge as "Tax charge | (7,310)" and a credit as "Income tax expense (benefit) | (500)". XBRL figures already
    have the right sign. Read the wrong way, a charge would add to the cash that repays a loan.
    """
    row = next((row for row in quote.split("\n") if number_in_quote(value, row)), quote).casefold()
    if "us-gaap:" in row or "ifrs-full:" in row:
        return value
    amount = value.removeprefix("-")
    # The page decides, not the agent, which often leaves the brackets out.
    printed = re.sub(r"(?<=\d),(?=\d{3})", "", row.replace("\u2212", "-"))
    in_brackets = bool(re.search(rf"[(-]\s*(?:[a-z$]+\s*)?{re.escape(amount)}(?![\d.]*\d)", printed))
    if re.search(r"\((benefit|credit|income)s?\)", row):  # "Income tax expense (benefit)": brackets are the credit
        return f"-{amount}" if in_brackets else amount
    if re.search(r"\((expense|charge)s?\)", row):  # "Income tax benefit (expense)": brackets are the charge
        return amount if in_brackets else f"-{amount}"
    if re.search(r"\b(benefit|credit)s?\b", row) and not re.search(r"\b(expense|charge)s?\b", row):
        return f"-{amount}"
    return amount


# Endings that researchers add to a figure of another period. The period has its own fields
_BEFORE = re.compile(r"^((h[12]|q[1-4]|9m|fy)_?20\d\d|20\d\d_?(h[12]|q[1-4]|9m)?)_")
_EARLIER = re.compile(r"_((prior|previous|last)(_(year|period))?|(fy_?)?20\d\d|(h[12]|q[1-4])_?20\d\d|latest(_quarter)?)$")
_LCR_TABLE = re.compile(r"liquidity coverage|high.quality liquid assets|流動性覆蓋率|流动性覆盖率|優質流動性資產|优质流动性资产", re.I)
_LCR_ROW = re.compile(r"wholesale|批發融資|批发融资", re.I)
_SHAREHOLDERS_PART = re.compile(r"attributable to|归属于|歸屬於", re.I)


def _is_shareholders_part(value: str, quote: str) -> bool:
    """True if the words just before the number say that it is only the shareholders' part of the profit."""
    plain = re.sub(r"(?<=\d),(?=\d{3})", "", quote)
    at = plain.find(value.lstrip("-"))
    before = plain[:at] if at >= 0 else ""
    named = [match.start() for match in _SHAREHOLDERS_PART.finditer(before)]
    total = [match.start() for match in re.finditer(r"net profit|profit for the (year|period)|淨利潤|净利润", before, re.I)]
    # "Net profit attributable to" names the part; "Attributable to: … Net profit" names the total.
    return bool(named) and (not total or named[-1] > total[-1] or bool(re.match(r"(的)?(淨利潤|净利润)", before[total[-1]:]) and before[max(0, total[-1] - 24): total[-1]].count("股東") + before[max(0, total[-1] - 24): total[-1]].count("股东")))


_UNFINISHED = re.compile(r"\bplaceholder\b|\bneed(s)? (the )?correct page\b|\bto be (found|confirmed|completed)\b|\bTBD\b|\bTBC\b", re.I)


def _question(ctx: "Context", question_id: str) -> Question:
    for question in ctx.store.questions(ctx.case_id):
        if question.id == question_id:
            return question
    raise ToolProblem(f"{question_id} isn't a question in this plan")


# ------------------------------------------------------------------ saving
class PartGiven(Arguments):
    label: str = Field(min_length=1, max_length=200, description="The name of the row")
    value: str = Field(description="The number exactly as printed in this row")
    page_id: str
    quote: str = Field(min_length=4, max_length=3000, description="The exact row")

    _number = field_validator("value", mode="before")(clean_number)


class SaveFact(Arguments):
    question_id: str
    item: str = Field(description="A figure name from your list, or a short plain_name for other facts", pattern=r"^[a-z0-9_]{2,80}$")
    value: str | None = Field(default=None, description="The number exactly as printed, such as 11,432.3 or (55.8). Leave out for words")
    text_value: str | None = Field(default=None, max_length=700, description="For a fact in words: one point, in one or two sentences, that the quote shows. Save a second point as a second fact")
    unit: Literal["currency", "ratio", "percent", "shares", "count", "per_share", "months"] | None = None
    currency: str | None = Field(default=None, description="RMB, HKD, USD…")
    scale: Scale = Field(default="one", description="How the page counts: one, thousand, million or billion")
    period_start: date | None = Field(default=None, description="For money over a period")
    period_end: date | None = Field(default=None, description="The end of the period, or the balance sheet date")
    scope: Literal["group", "company", "segment"] = "group"
    company: str | None = Field(default=None, description="Only if it isn't the case's company, such as a peer")
    event_rule: str | None = Field(default=None, description="The code of a warning event, if this fact is one")
    restated: bool = False
    basis: Literal["actual", "forecast", "pro_forma"] = Field(default="actual", description="forecast for a budget, a projection or a target. pro_forma for figures worked out as if a deal had already happened")
    parts: list[PartGiven] = Field(default_factory=list, max_length=12, description="Only for a figure that the page prints in several rows without a total, such as three rows of depreciation. Give every row, leave value out, and code adds them up. page_id and quote are those of the first row")
    page_id: str
    quote: str = Field(min_length=4, max_length=3000, description="Exact words or the exact table row from that page")

    _number = field_validator("value", mode="before")(clean_number)


_SAYS_NOTHING = {"and", "its", "subsidiaries", "subsidiary", "consolidated", "hkex", "sehk", "hkse", "stock", "code", "nasdaq", "nyse", "together", "with", "adr", "ads"}


_LEGAL_FORM = re.compile(r"\b(limited|ltd|inc|incorporated|corp|corporation|plc|llc|gmbh|s\.?a|n\.?v|co|company|pte|sdn|bhd)\b|公司", re.I)


def _is_longer_name(given: str, own: str) -> bool:
    """True for "Tencent Music Entertainment" in a case about Tencent Holdings. "Tencent Holdings Ltd and its subsidiaries (HKEX: 700)" is the company itself."""
    name, mine = company_words(re.sub(r"\([^)]*\)", " ", given)), company_words(own)
    return bool(mine) and mine < name and any(word not in _SAYS_NOTHING and not word.isdigit() for word in name - mine)


def _check_place(ctx: "Context", page_id: str, quote: str) -> None:
    """If the quote isn't on that page, says where it is. The fact is never moved by itself: the agent has to look at the right page."""
    try:
        page = ctx.store.page(ctx.case_id, page_id)
    except NotFound:
        return  # The store says so itself
    if find_quote(page.text, quote) is not None:
        return
    rows = [row for row in quote.split("\n") if len(row.strip()) >= 8]
    if len(rows) > 1 and all(find_quote(page.text, row) is not None for row in rows):
        raise ToolProblem("These lines are on that page, but not together. Quote one continuous passage or one table row")
    longest = max(re.findall(r"[^\s|]+", quote), key=len, default="")
    others = [other for other in ctx.store.pages(ctx.case_id) if other.id != page.id and longest in other.text and find_quote(other.text, quote) is not None]
    others.sort(key=lambda other: other.document_id != page.document_id)
    if others:
        raise ToolProblem(f"The quote isn't on that page. It is on page_id {others[0].id} (page {others[0].number} of {ctx.store.document(ctx.case_id, others[0].document_id).title[:80]}). If that is the page you mean, save it with that page_id")


def _check_column(ctx: "Context", args: "SaveFact", kind: str) -> None:
    """The year, the length and the unit have to be those of the column that the number stands in. Last year's figure was saved as this year's, and thousands as millions."""
    try:
        page = ctx.store.page(ctx.case_id, args.page_id)
    except NotFound:
        return  # The store says so itself
    if page.scanned or args.value is None or args.period_end is None:
        return
    before = next((other.text for other in ctx.store.pages(ctx.case_id, page.document_id) if other.number == page.number - 1), "")
    found = row_of(page.text, args.quote, args.value, before)
    if found is None:
        return
    unit = found["unit"]
    if unit and not re.search(r"HK\$|US\$|RMB|per share|cents?\b|%|million|billion", plain_row(found["row"]), re.I):
        given = (_CURRENCIES.get((args.currency or "").strip().upper(), (args.currency or "").strip().upper()), args.scale)
        if given[0] and given != (unit["currency"], unit["scale"]):
            raise ToolProblem(f"This table counts in {unit['currency']} {unit['scale']}: in {unit['scale']}s, not in {args.scale + 's' if given[0] == unit['currency'] else ' '.join(given)}. Save the figure with currency {unit['currency']} and scale {unit['scale']}")
    fits = lambda period: _fits(period, args.period_start if kind == "flow" else None, args.period_end, [*found["values"]])  # noqa: E731
    if re.search(r"beginning|opening|at 1 |brought forward", found["row"], re.I) or any(fits(period) for period in found["under"]):
        return
    right = next((f" The figure for the period you gave is {cell}." for period, cell in found["values"].items() if fits(period)), "")
    raise ToolProblem(f"On this page {args.value} stands under {' and '.join(found['under'])}, not under {f'{args.period_start} to ' if args.period_start and kind == 'flow' else ''}{args.period_end}.{right} Save the number with the period of its own column")


def _fits(period: str, start: date | None, end: date, columns: list[str]) -> bool:
    if re.fullmatch(r"\d{4}", period):  # Only the year is printed. A financial year that ends in January can carry the year before
        return int(period) == end.year or end.month <= 2 or str(end.year) not in columns
    days = [date.fromisoformat(day) for day in period.split(" to ")]
    return abs((days[-1] - end).days) <= 5 and (start is None or len(days) == 1 or abs((days[0] - start).days) <= 5)


_PER_YEAR = re.compile(r"\b(annual(ly|i[sz]ed)?|yearly|per (year|annum)|a year|each year|p\.?a\.?|12[\s-]months?|twelve months|year[\s-]on[\s-]year)\b|年", re.I)
_PER_MONTH = re.compile(r"\b(month(ly)?|per month|a month|each month|MRR|ARPU\s*\(monthly\))\b(?<!12 month)|月", re.I)
_COVENANT_WORDS = {"covenant_min_debt_service_cover": r"debt[\s-]+service|\bdscr\b", "covenant_min_interest_cover": r"interest[\s-]+cover|times\s+interest|ebitda\W+(to|/)\W+(\w+\s+){0,3}(interest|finance)"}


def _covenant_named(words: str, item: str) -> str | None:
    """The right name, if the loan's own words name the other kind of cover. A live run tested MGM China's interest cover limit of 2.5x on its debt service cover, and called it broken."""
    if item not in _COVENANT_WORDS or re.search(_COVENANT_WORDS[item], words, re.I):
        return None
    return next((name for name, pattern in _COVENANT_WORDS.items() if name != item and re.search(pattern, words, re.I)), None)


def _check_write_off(args: "SaveFact", value: str) -> None:
    """Impairment of intangibles has a name of its own, so the report can show it apart and it stays a cost in the EBITDA that decides."""
    rows = [f"{part.label} {part.quote}" for part in args.parts] or [row for row in args.quote.split("\n") if number_in_quote(value, row)] or [args.quote]
    label = lambda row: re.sub(r"[\d,().–—-]+$", "", " ".join(row.split())).strip()  # noqa: E731
    if args.item in ("impairment_losses", "one_off_losses", "one_off_losses_no_cash") and any(re.fullmatch(INTANGIBLES_ROW, label(row), re.I) for row in rows):
        raise ToolProblem("This row is an impairment or write-off of intangibles. Save it apart, as impairment_of_intangibles, and leave it out of this figure. It stays a cost in EBITDA, and code shows it beside the result")
    if args.item == "impairment_of_intangibles" and any(re.search(r"amorti[sz]ation", row, re.I) for row in rows):
        raise ToolProblem("This row also holds amortisation, so it already counts as depreciation_amortisation. Save it there, as one of the parts, and don't save it a second time")


@tool("save_fact", "Saves one fact with its page and an exact quote. Refused if the quote isn't on the page, the number isn't in the quote, or the document is newer than the cut-off date.", SaveFact)
def save_fact(ctx: "Context", agent: str, args: SaveFact) -> dict[str, Any]:
    _question(ctx, args.question_id)
    args = _added_up(ctx, args) if args.parts else _as_amount(ctx, args)
    kinds, value, unit, currency = figure_names(), args.value, args.unit, args.currency
    if args.item not in kinds and args.period_end and (stem := _EARLIER.sub("", _BEFORE.sub("", args.item))) in kinds:
        args = args.model_copy(update={"item": stem})  # An earlier period has the same name (TECH_SPEC 6), and its own date
    known, kept_as = kinds.get(args.item), None
    if known and known["kind"] != "text" and args.company and not args.item.startswith("peer_") and _is_longer_name(args.company, ctx.case.company.legal_name):
        raise ToolProblem(f"{args.company} seems to be another company or a subsidiary of {ctx.case.company.legal_name}. Save the group's own figure. For a peer use the names that start with peer_, and for anything else save a fact in words")
    if known and known["kind"] != "text" and args.company and not args.item.startswith("peer_") and not same_company(args.company, ctx.case.company.legal_name):
        raise ToolProblem(f"{args.company} isn't the full name of {ctx.case.company.legal_name}. If you mean that company, leave company out. A figure of its parent, its subsidiary or a sister company isn't its own: save that as a fact in words, with the company's full legal name")
    if args.company and not args.item.startswith("peer_") and company_words(args.company) < company_words(ctx.case.company.legal_name) and not _LEGAL_FORM.search(args.company):
        raise ToolProblem(f"{args.company} could be {ctx.case.company.legal_name} or its parent. If you mean {ctx.case.company.legal_name}, leave company out. If you mean another company, give its full legal name")
    if args.event_rule and args.event_rule not in event_rules():
        raise ToolProblem(f"Unknown event code {args.event_rule}. Use one of: {', '.join(event_rules())}")
    if args.item == "shares_outstanding" and NOT_ISSUED.search(args.quote) and not re.search(r"issued\s+and|in\s+issue|total\s+(number\s+of\s+)?issued", args.quote, re.I):
        raise ToolProblem("These shares may be issued, are held back or were bought back. They aren't all the shares in issue. Save the number in the note on share capital, for every class together")
    if known and args.item.startswith("covenant_m") and args.period_end is None:
        raise ToolProblem("Give period_end, the loan's final repayment date. If the loan has been repaid or its end date isn't known, don't save its covenant as a figure")
    if known and args.item.startswith("covenant_m") and (right := _covenant_named(f"{args.quote} {args.text_value or ''}", args.item)):
        raise ToolProblem(f"This loan limit is about something else. Save it as {right}")
    if args.event_rule and (words := event_rules()[args.event_rule].get("words")) and not re.search(words, args.quote, re.I):
        raise ToolProblem(f"The quote doesn't say that this happened: {event_rules()[args.event_rule]['text']}. Quote the words that do. If the page doesn't have them, save the fact without event_rule")
    if re.search(r"wholesale", args.item) and _LCR_TABLE.search(ctx.store.page(ctx.case_id, args.page_id).text) and _LCR_ROW.search(args.quote):
        raise ToolProblem("This is a line of the liquidity coverage table. It includes business customers' deposits, so it isn't the bank's wholesale borrowing. Use the balance sheet lines instead: deposits from other banks, repurchase agreements and debt securities issued")
    if args.item == "unrealised_bond_losses" and re.search(r"FVT?OCI|other comprehensive income|其他综合收益|其他綜合收益", args.quote, re.I):
        raise ToolProblem("These bonds are already at fair value in capital. This figure is for bonds held at cost: their book value less their fair value. If that isn't shown, report a gap")
    if known and known["kind"] == "text" and known["text"].casefold().startswith("yes") and not re.match(r"(yes|no)\b", (args.text_value or "").strip(), re.I):
        raise ToolProblem(f"Start text_value of {args.item} with yes or no, then say why. It means: {known['text']}")
    if args.item in ("current_liabilities", "current_assets") and re.search(r"net\s+current\s+(liabilities|assets)", args.quote, re.I):
        raise ToolProblem("Net current liabilities are current liabilities less current assets. Save the total of each from the balance sheet instead")
    if args.event_rule and known:
        raise ToolProblem(f"{args.item} is a figure, not an event. Leave event_rule out. If the event really happened, save it as a separate fact in words")
    if _UNFINISHED.search(args.text_value or ""):
        raise ToolProblem("This isn't a fact yet. Find the right page first, or report a gap")
    if has_id_number(f"{args.text_value or ''} {args.quote}"):
        raise ToolProblem("Identity card numbers aren't stored. Leave them out")
    if args.item in ("dividends_paid", "dividend_per_share") and re.search(r"non-?\s?controlling|minorit|少[数數]股[东東]|非控[制股]", args.quote, re.I) and not re.search(r"(share|stock)holders of the (company|parent|group)|company[’']s (share|stock)holders|owners of the", args.quote, re.I):
        raise ToolProblem("This went to the minority shareholders of subsidiaries, not to the company's own shareholders. Save what the company paid to its own shareholders. If it paid none, save 0 with the words that say so")
    if args.item == "segment_revenue" and (not args.text_value or len(args.text_value) > 80 or re.search(r"\d{3}", args.text_value)):
        raise ToolProblem("For segment_revenue, text_value is only the segment's name as the company prints it, such as Marketing Services. Set scope to segment")
    if args.item in ("peer_pe", "peer_ev_ebitda", "peer_price_to_book") and value is not None:
        text = ctx.store.page(ctx.case_id, args.page_id).text
        place = find_quote(text, args.quote) or (0, 0)
        around = f"{text[max(0, place[0] - 260): place[0]]} {text[place[1]: place[1] + 80]}"  # The heading of a column says which earnings it uses
        named = own_label(args.quote, value)
        if forward_multiple(args.text_value, args.quote, value=value) or (named is None and not is_trailing(args.quote, args.text_value) and forward_multiple(around)):
            raise ToolProblem("This multiple rests on forecast earnings. Save only one on past earnings (trailing, TTM or the last full year): the company itself is valued on past earnings, and the two must not be mixed. Look for another source")
        if args.period_end is None:
            raise ToolProblem("Give period_end: the day of this multiple, or the day the page was published")
    if known and known.get("named") and value is not None and not re.search(known["named"], args.quote, re.I):
        raise ToolProblem(f"The quote doesn't name this figure, so it may be another one, such as operating profit. Quote the row that prints {args.item.replace('_', ' ').replace('ebitda', 'EBITDA')} itself, or use the right item")
    if known and known["kind"] != "text" and value is None:
        raise ToolProblem(f"{args.item} needs a value. " + ("A dash in the row means zero, so send the value 0 for that period" if prints_nil(args.quote, True) or prints_nil(args.quote, False) else "If it can't be found, use report_gap"))
    if value is not None:
        if args.item in ("share_split_factor", "shares_per_receipt"):
            if problem := _ratio_problem(args.item, Decimal(value), args.quote):
                raise ToolProblem(problem)
            if args.item == "share_split_factor" and args.period_end is None:
                raise ToolProblem("Give period_end, the day the split took effect. Without it nobody can tell which share counts are from before it")
            args = args.model_copy(update={"scale": "one"})
        elif not args.parts and not number_in_quote(value, args.quote) and not _shown_otherwise(ctx, args):
            raise ToolProblem(f"The number {value} isn't in the quote. Give the number as printed on the page, and set scale to match the page")
        if args.item == "monthly_churn" and _PER_YEAR.search(args.quote) and not _PER_MONTH.search(args.quote):
            raise ToolProblem("The quote gives the share of customers lost in a year. Save it as yearly_churn, and code works out the monthly share")
        if args.item in ("monthly_net_burn", "monthly_revenue_per_customer") and _PER_YEAR.search(args.quote) and not _PER_MONTH.search(args.quote):
            raise ToolProblem("The quote gives an amount for a year, not for a month. " + ("Save it as net_burn_period with its period" if args.item == "monthly_net_burn" else "Look for the amount per month, or save this one as a fact in words"))
        if args.item == "capital_spending" and any(NET_INVESTING.search(row) and number_in_quote(value, row) for row in args.quote.split("\n")):
            raise ToolProblem("Net cash used in investing activities isn't capital spending, because sales and other investments are taken off it. Save the payments for property, equipment, land and intangibles instead")
        if args.item == "dividend_per_share" and _SPECIAL.search(args.quote) and not _NORMAL.search(args.quote):
            raise ToolProblem("This is a special dividend, which may never come again. Save it as special_dividend_per_share, and look for the ordinary one for dividend_per_share")
        _check_meaning(args)
        _check_write_off(args, value)
        _check_asked_for(args, value, _text_of(ctx, args.page_id))
        if args.item == "undrawn_committed_lines" and args.period_end and (ends := _line_ends(args.quote, value)) and ends <= args.period_end + timedelta(days=366):
            raise ToolProblem(f"This bank line ends on {ends}, within 12 months after {args.period_end}, so it can't count as cash for that year. Save it as a fact in words with its end date, and save only lines that run longer as undrawn_committed_lines")
        if args.item == "interest_expense" and not args.parts and re.search(r"\bnet\s+(finance|interest|financial)\s+(costs?|expenses?)", args.quote, re.I) and (place := _interest_rows(ctx, args.page_id)):
            raise ToolProblem(f"Interest income is already taken off this row, so the interest looks too low. Page_id {place} lists the interest itself. Save its rows as parts, or its total")
        if args.item == "adjusted_ebitda" and re.search(r"ebitda", args.quote, re.I) and not _is_adjusted(args.quote):
            raise ToolProblem("This row says EBITDA, not adjusted EBITDA, so one-off items can still be in it. Don't save it as adjusted_ebitda. Save operating_profit and depreciation_amortisation, and code works EBITDA out")
        if known is None and not args.text_value and not args.event_rule and (near := _close_names(args.item)):
            raise ToolProblem(f"The calculator doesn't know '{args.item}', so it would leave this number out. If it is one of these figures, use that name: {', '.join(near)}. If it is something else, send it again with a text_value that says in one sentence what it is")
        if args.item == "capital_spending" and (summed := _summed_by_code(ctx, args, value)):
            args = args.model_copy(update={"item": "capital_spending_stated", "text_value": args.text_value or "The company's own measure of capital spending"})
            known, kept_as = None, f"Saved as capital_spending_stated. Code has already added up all cash paid for property, land and intangibles in the cash flow statement ({summed}), and the calculator uses that (A4.7)"
        percentage = not args.parts and is_percentage(value, args.quote)
        if known and known["kind"] == "rate" and (percentage or in_percentage_row(value, args.quote) or abs(Decimal(value)) > known.get("highest_as_ratio", Decimal("Infinity"))):
            unit = "percent"
        if args.item == "cet1_requirement" and (Decimal(value) / 100 if unit == "percent" else Decimal(value)) < config()["bank"]["lowest_requirement_with_buffers"]:
            raise ToolProblem(f"{value} is the minimum without the bank's buffers. Save it as cet1_minimum, and save all the extra buffers together as capital_buffers. Code adds them up")
        if known and known["kind"] in ("flow", "balance", "price", "count") and percentage:
            raise ToolProblem(f"{value} is a percentage on that page, not an amount. Save the amount, or use a figure that is a share, such as largest_customer_share")
        if known and known["kind"] in ("flow", "balance"):
            unit = "currency"
            if args.period_end is None and args.item != "new_loan_amount":
                raise ToolProblem("Give the period_end of this figure")
            if known["kind"] == "flow" and args.period_start is None:
                raise ToolProblem("Give the period_start and period_end this figure covers")
            if args.scope == "group" and not args.parts and args.period_end and args.basis == "actual":
                _check_column(ctx, args, known["kind"])
        if args.item == "net_profit" and not args.parts and _is_shareholders_part(value, args.quote):
            args = args.model_copy(update={"item": "net_profit_attributable"})  # Total profit and the shareholders' part of it are two figures
            known = kinds["net_profit_attributable"]
        if known and known["kind"] == "price" and not currency:
            raise ToolProblem("Give the currency of this amount per share. A Hong Kong share is often priced in HKD while the company reports in RMB or USD")
        if args.item in _POSITIVE:
            value = value.lstrip("-")
        if args.item == "income_tax_expense":
            value = tax_sign(value, args.quote)
    if args.item == "debt_due_by_year" and value is not None and args.period_end:
        args = args.model_copy(update={"period_end": _due_year(args, value, ctx.case.as_of_date, _published(ctx, args.page_id))})
    if currency:
        currency = _CURRENCIES.get(currency.strip().upper(), currency.strip().upper())
    if value is not None or args.text_value:
        _check_place(ctx, args.page_id, args.quote)
    if value is None and args.text_value and not known and about_something_else(args.text_value, args.quote, ctx.case.company.legal_name):
        raise ToolProblem("This quote is about something else than your fact. Quote the words that show the fact. If this page doesn't have them, open the page that does, and save the fact with that page_id")
    if value is None and args.text_value and (problem := _not_their_words(ctx, args)):
        raise ToolProblem(problem)
    if args.item == "coming_event" and already_happened(args.text_value or ""):
        raise ToolProblem("This has already happened, so it isn't a coming event. Save it under a name of its own, such as third_quarter_sales_fall, with the day it was announced or the end of the period it is about as period_end")
    company = ctx.case.company.legal_name if not args.company or same_company(args.company, ctx.case.company.legal_name) else args.company
    numeric = bool(known and value is not None and known["kind"] in ("flow", "balance"))
    basis = "forecast" if args.basis == "actual" and numeric and args.item not in _LOOKS_AHEAD and is_forecast(args.period_end, ctx.case.as_of_date, args.quote) else args.basis
    for fact in ctx.store.facts(ctx.case_id):
        # The question is part of the comparison: one passage can answer two questions.
        if (fact.question_id, fact.item, fact.value, fact.text_value, fact.page_id, fact.period_end, fact.company, fact.event_rule) == (args.question_id, args.item, value, args.text_value, args.page_id, args.period_end, company, args.event_rule):
            return {"fact_id": fact.id, "already_saved": True}
        if (fact.item, fact.value, fact.page_id, fact.period_end, fact.company, fact.currency) == (args.item, value, args.page_id, args.period_end, company, currency) and value and currency and fact.scale != args.scale:
            raise ToolProblem(f"The same figure of this page is stored in {fact.currency} {fact.scale}, and now you say {args.scale}. A page has one unit: read it at the top of the table. If {fact.scale} is right, leave this one out")
    if value and currency and known and known["kind"] in ("flow", "balance") and (units := page_scales(_text_of(ctx, args.page_id))) and args.scale not in units and len(units) == 1 and not re.search(_SAYS.get(args.scale, r"(?!)"), args.quote, re.I):
        raise ToolProblem(f"This page gives its figures in {next(iter(units))}s, not in {args.scale}{'s' if args.scale != 'one' else ''}. Set scale to {next(iter(units))}")
    fact = ctx.store.add_fact(ctx.case_id, question_id=args.question_id, company=company, scope=args.scope, item=args.item, value=value, text_value=args.text_value, unit=unit, currency=currency, scale=args.scale,
                              period_start=args.period_start, period_end=args.period_end, event_rule=args.event_rule, page_id=args.page_id, quote=args.quote, saved_by=f"researcher_{agent}", restated=args.restated, parts=[part.model_dump() for part in args.parts], status="not_checked" if numeric else None, basis=basis)
    document = ctx.store.document(ctx.case_id, ctx.store.page(ctx.case_id, args.page_id).document_id)
    saved = {"fact_id": fact.id, "tier": document.tier, **({"hint": kept_as} if kept_as else {})}
    if args.item == "adjusted_ebitda" and _note_reconciliation(ctx, fact):
        saved["also_saved"] = "ebitda_adjustments_published, because this document reconciles adjusted EBITDA to net income"
    if args.parts:
        saved["added_up"] = args.text_value
    if basis != args.basis:
        saved["note"] = f"{args.period_end} is after the cut-off date, so this is a forecast. It never replaces a real figure"
    return saved


def _not_their_words(ctx: "Context", args: "SaveFact") -> str | None:
    """The applicant's own paper may only be quoted with what it says. A live run wrote that the application calls the instalment negligible. It never did, and the report then
    called that a contradiction. Company reports are left alone: an agent often adds a true figure there from the page before."""
    page = ctx.store.page(ctx.case_id, args.page_id)
    document = ctx.store.document(ctx.case_id, page.document_id)
    if document.kind != "upload" or document.tier != "D" or document.origin == "user_answers":  # What the user typed in
        return None
    if words := opinions_added(args.text_value or "", page.text):
        return f"This paper doesn't say {' or '.join(repr(word) for word in words)}. That is your own view, and a fact holds only what the page says. Leave it out"
    if amounts := amounts_added(args.text_value or "", page.text):
        return f"This page doesn't print {', '.join(amounts)}. If the amount is from another page, save it as a fact of that page. If you worked it out, leave it out: code does the sums"
    return None


def _published(ctx: "Context", page_id: str) -> date | None:
    try:
        return ctx.store.document(ctx.case_id, ctx.store.page(ctx.case_id, page_id).document_id).published_on
    except NotFound:
        return None  # The store says so itself


def _due_year(args: "SaveFact", value: str, as_of: date, published: date | None = None) -> date:
    """The end of the year in which this debt falls due, from the words of its row. "Over 1 to 2 years" was saved with the balance sheet date, and "Between one and two years" with a date one year too early."""
    row = next((row for row in args.quote.split("\n") if number_in_quote(value, row)), args.quote)
    band, end = years_ahead(row), args.period_end
    if band is None and end > as_of:
        return end  # A row that names its own year, such as "2028 1,200"
    if band is None or band[1] is None or band[1] - band[0] != 1:
        raise ToolProblem("debt_due_by_year is for one later year, and period_end is the end of that year. This row covers several years, or doesn't say which. Save it as a fact in words with the amount and the years")
    day = lambda year: date(year, end.month, min(end.day, 28) if end.month == 2 else end.day)  # noqa: E731
    if end > as_of:
        amounts = re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+", row)
        if amounts and amounts[0].replace(",", "") != value.replace(",", "").lstrip("-"):
            return end  # Last year's column counts from an earlier balance sheet
        newest = min(as_of, published or as_of)  # The balance sheet is the last one before the report came out
        end = day(newest.year) if day(newest.year) <= newest else day(newest.year - 1)
    return day(end.year + band[1])


# What a number on a page is not, whatever name it was given: (figures, words that show it, words that settle it, what to do)
_NOT_THIS = (
    (("short_term_debt", "long_term_debt", "total_debt_reported", "short_term_borrowings", "long_term_borrowings", "principal_due_12m"),
     r"(customer|client|member)s?['’]?\s+deposits|deposits\s+(from|of|by|due to)\s+(customers|clients|members|the public)|吸收存款|客[户戶]存款", r"\b(borrowings?|loans?|notes|bonds|debentures)\b",
     "Customer deposits of a finance business aren't the group's own borrowing. Leave them out of debt, and save them as a fact in words with the amount"),
    (("revenue", "new_recurring_revenue_period"),
     r"letters?\s+of\s+intent|\bLOIs?\b|memorand\w+\s+of\s+understanding|\bMOUs?\b|\bpilots?\b|\btrials?\b|\bpipeline\b|\bGMV\b|gross\s+merchandise|transaction\s+(value|volume)|(value|volume)\s+of\s+transactions|platform\s+(sales|volume)|\bbookings\b|\bbacklog\b|意向|成交[总總]?[额額]|交易[总總]?[额額]", r"recogni[sz]ed|audited|invoiced|(?<!not )\bearned\b",
     "This isn't earned revenue. Letters of intent, pilots, orders and the total value of sales on a platform belong in a fact in words. Save as revenue only what the company earned and invoiced in the period"),
    (("paying_customers", "new_customers"),
     r"\bfree\b|\btrials?\b|freemium|inactive|registered|sign(ed)?[\s-]?ups?|downloads?|visitors?|wait(ing)?[\s-]?list|\bbeta\b|\b(monthly|daily)\s+active\b|\b[MD]AUs?\b|免[费費]|注[册冊]|下[载載]", r"\bpaying\b|\bpaid\b(?!\s+(ads|marketing))|付[费費]",
     "These users don't pay, so they aren't customers here. Look for the number of paying customers, and save this one as a fact in words"),
)
_ONE_CLASS = re.compile(r"\b(A|B|H|domestic|class\s+[AB])[\s-]+(ordinary\s+)?shares\b|[AＨH]股|内资股|內資股", re.I)


def _check_meaning(args: "SaveFact") -> None:
    """The number in the quote has to be the thing that its name says."""
    for quote, value in [(part.quote, part.value) for part in args.parts] or [(args.quote, args.value)]:
        clause = next((line for line in re.split(r"\n|(?<=[a-z)])[.;]\s", quote) if number_in_quote(value, line)), quote)
        for items, wrong, settled, advice in _NOT_THIS:
            if args.item in items and re.search(wrong, clause, re.I) and not re.search(settled, clause, re.I):
                raise ToolProblem(advice)
    if args.item in ("shares_outstanding", "shares_diluted") and not args.parts and _ONE_CLASS.search(args.quote) and not re.search(r"total|all classes|only class|single class|[总總]股", f"{args.quote} {args.text_value or ''}", re.I):
        raise ToolProblem("This counts one class of share, such as only the Hong Kong shares. A company with more classes is worth all of them together. Give the total, or one entry in parts for every class. If it has only this class, say \"only class\" in text_value")


_MONTHS = "January February March April May June July August September October November December".split()
_DAY = rf"(?:(?P<d1>\d{{1,2}})\s+(?P<m1>{'|'.join(_MONTHS)})|(?P<m2>{'|'.join(_MONTHS)})\s+(?P<d2>\d{{1,2}})),?\s+(?P<y>20\d\d)"


def _line_ends(quote: str, value: str) -> date | None:
    """When a bank line ends, if its own row says so: its date and its length ("July 4, 2022 2,000 5 years"), or the date after "expires". A live run counted a line of five years that had nine months left."""
    row = next((row for row in quote.split("\n") if number_in_quote(value, row)), quote)
    found = list(re.finditer(_DAY, row, re.I))
    if len(found) != 1:
        return None
    day = found[0]
    signed = date(int(day["y"]), [name.casefold() for name in _MONTHS].index((day["m1"] or day["m2"]).casefold()) + 1, min(int(day["d1"] or day["d2"]), 28))
    if length := re.search(r"\b(\d{1,2})[\s-]years?\b", row[day.end():], re.I):
        return signed.replace(year=signed.year + int(length[1]))
    return signed if re.search(r"\b(?:expir|matur|until|terminat|available\s+(?:to|till)|ends?\b)[^.]{0,40}$", row[:day.start()], re.I) else None


def _interest_rows(ctx: "Context", page_id: str) -> str | None:
    """The page of the same report whose note lists the interest on loans, bonds and leases, each in its own row."""
    try:
        document_id = ctx.store.page(ctx.case_id, page_id).document_id
    except NotFound:
        return None
    for page in ctx.store.pages(ctx.case_id, document_id):
        if re.search(r"finance\s+(costs|expenses)", page.text, re.I) and len(re.findall(r"^\W*interest\s+(?:expenses?\s+)?on\b[^\n]*?\(?\d[\d,]*\)?\s+\(?\d[\d,]*\)?\s*$", page.text, re.I | re.M)) >= 2:
            return page.id
    return None


def _nil_there(ctx: "Context", args: "SaveFact") -> bool:
    """Whether the row prints a dash in the column of this year. A dash under last year says nothing about this one."""
    if args.period_end is None:
        return False
    years = {int(year) for year in re.findall(r"\b20\d\d\b", ctx.store.page(ctx.case_id, args.page_id).text) if int(year) <= ctx.case.as_of_date.year}
    return bool(years) and args.period_end.year in (max(years), max(years) - 1) and prints_nil(args.quote, newer=args.period_end.year == max(years))


def _as_amount(ctx: "Context", args: "SaveFact") -> "SaveFact":
    """Two ways of printing that aren't the amount itself: a dash, which means zero, and cents for an amount per share."""
    kind, value = (figure_names().get(args.item) or {}).get("kind"), (args.value or "").strip()
    if kind not in ("flow", "balance", "price") or not value:
        return args
    if re.fullmatch(r"[–—-]|nil|0(\.0+)?", value, re.I):
        return args.model_copy(update={"value": "0"}) if _nil_there(ctx, args) else args
    if kind == "price" and re.fullmatch(r"-?\d+(\.\d+)?", value) and number_in_quote(value, args.quote) and in_cents(value, args.quote):
        return args.model_copy(update={"value": f"{(Decimal(value) / 100).normalize():f}"})
    return args


def _shown_otherwise(ctx: "Context", args: "SaveFact") -> bool:
    """A number that the quote shows in another way: zero as a dash, or dollars as cents."""
    if not re.fullmatch(r"-?\d+(\.\d+)?", args.value or ""):
        return False
    if Decimal(args.value) == 0:
        return _nil_there(ctx, args)
    kind = (figure_names().get(args.item) or {}).get("kind")
    cents = f"{(Decimal(args.value) * 100).normalize():f}"
    return kind == "price" and number_in_quote(cents, args.quote) and in_cents(cents, args.quote)


def _added_up(ctx: "Context", args: "SaveFact") -> "SaveFact":
    """The sum of rows that the page prints without a total. Every row is checked by itself, and the sum is made here, never by the agent."""
    if len(args.parts) < 2:
        raise ToolProblem("parts is for a figure made of two or more rows. For one row, give its value and quote")
    if len({(part.label.casefold(), part.value, part.page_id) for part in args.parts}) < len(args.parts):
        raise ToolProblem("The same row is given twice")
    for part in args.parts:
        if not number_in_quote(part.value, part.quote):
            raise ToolProblem(f"The number {part.value} isn't in the quote of {part.label}. Give the exact row with its number as printed")
        _check_place(ctx, part.page_id, part.quote)
    amounts = [Decimal(part.value) for part in args.parts]
    if args.item in _POSITIVE or all(amount < 0 for amount in amounts):
        amounts = [abs(amount) for amount in amounts]
    for amount, part in zip(amounts, args.parts):
        rest = sum(amounts) - amount
        if len(amounts) > 2 and abs(rest - amount) <= 2:
            raise ToolProblem(f"{part.label} is already the total of the other rows. Save it alone as the value")
    total = format(sum(amounts), "f")
    if args.value is not None and abs(Decimal(args.value)) != abs(Decimal(total)):
        raise ToolProblem(f"These rows come to {total}, not {args.value}. Leave value out, and check that every row is there once")
    return args.model_copy(update={"value": total, "page_id": args.parts[0].page_id, "quote": args.parts[0].quote, "text_value": args.text_value or "Code added up these rows: " + " + ".join(f"{part.label} {part.value.lstrip('-')}" for part in args.parts)[:600]})


_COUNT_WORDS = {word: number for number, words in enumerate(("one 一 壹", "two 二 两 兩", "three 三", "four 四", "five 五", "six 六", "seven 七", "eight 八", "nine 九", "ten 十"), 1) for word in words.split()} | {"half": 0.5, "twenty": 20, "fifty": 50, "hundred": 100}
_BONUS = re.compile(r"bonus|capitali[sz]ation issue|红股|紅股|送股|转增|轉增", re.I)
_MERGED = re.compile(r"consolidat|reverse|合并|合併", re.I)


def _ratio_problem(item: str, value: Decimal, quote: str) -> str | None:
    """What is wrong with a split or receipt ratio. Its page says "every 10 shares into 1" or "one new share for every two held", so the result itself often isn't printed."""
    numbers = {Decimal(number.replace(",", "")) for number in re.findall(r"(?<![\d.])\d[\d,]*(?:\.\d+)?", quote)}
    numbers |= {Decimal(str(number)) for word, number in _COUNT_WORDS.items() if re.search(rf"\b{word}\b" if word.isascii() else word, quote, re.I)} | {Decimal(1)}  # "a 4-for-1 split", "each share"
    numbers = {number for number in numbers if 0 < number <= 1000}
    bonus, merged = item == "share_split_factor" and bool(_BONUS.search(quote)), item == "share_split_factor" and bool(_MERGED.search(quote))
    possible = {(new + old) / old if bonus else new / old for new in numbers for old in numbers}
    if merged and value >= 1:
        return "In a consolidation there are fewer shares afterwards, so the factor is below 1. For 10 old shares into 1 new share, give 0.1"
    if value <= 0 or not any(abs(value - number) <= Decimal("0.0005") * number for number in possible):
        return f"The quote doesn't show {value}. Quote the words with both numbers. " + ("Give the shares after the change for each share before it: one bonus share for every two held is 1.5, and 10 old shares into 1 is 0.1" if item == "share_split_factor" else "Give the ordinary shares that one receipt stands for")
    return None


# Words that show that a company took one-off items out of its EBITDA
_SPECIAL = re.compile(r"\bspecial\b|one-?(off|time)|特別|特别", re.I)
_NORMAL = re.compile(r"\b(ordinary|final|interim|regular|normal|annual|first|second|third|fourth|quarterly)\b|末期|中期|普通", re.I)
_MEANING = re.compile(r"[(（](?=[^()（）]*\b(earnings|profit|loss|income)\b)[^()（）]*[)）]|(?<=ebitda)\W{0,3}\b(is|means|refers to|represents|defined as)\b[^.]*|\b(earnings|profit|loss)\s*(/\s*\(loss\)\s*)?before\s+(net\s+)?(interest|finance|tax|income tax|depreciation)[^.\d]*", re.I)


def _is_adjusted(row: str) -> bool:
    """Whether the row itself says that one-offs are out. Words that only explain what EBITDA stands for ("earnings before interest...") prove nothing."""
    explained = [found[0] for found in _MEANING.finditer(row)]
    if any(re.search(r"exceptional|one-?off|non-?recurring|special items|impairment|fair value|share-based", part, re.I) for part in explained):
        return True
    return bool(_ADJUSTED.search(_MEANING.sub(" ", row)))


_ADJUSTED = re.compile(r"adjust|经调整|經調整|non-?gaap|underlying|normali[sz]ed|exclud|before|core|recurring|comparable|headline|exceptional|one-?off|special items", re.I)
_BRIDGE = ("depreciation", "amorti", "interest", "income tax", "share-based", "impairment")


def reconciliation_row(text: str) -> str | None:
    """The adjusted EBITDA row of a table that gets there from net income, or None if the page has no such table."""
    lines = [line for line in text.split("\n") if " | " in line and re.search(r"\d", line)]
    rows = [line.casefold() for line in lines]
    target = next((line for line in reversed(lines) if re.match(r"\W*adjusted ebitda\b(?! margin)", line, re.I)), None)
    starts = any(re.match(r"\W*(net\s+\(?(income|loss|profit)|\(?(loss|profit)\)?\s.*for the (year|period))", row) for row in rows)
    return target if target and starts and sum(any(word in row for row in rows) for word in _BRIDGE) >= 3 else None


def read_by_column(text: str, target: str, known: dict[str, set[Decimal]]) -> tuple[str, str] | None:
    """The target row's figure in the column where at least two known figures stand, and the table's scale. None if that isn't certain.

    Every row of a reconciliation has the same columns: quarters, years, percentages and US dollars. This year's depreciation and net
    profit are in one of them, so the figure beside them is for the same year and in the same currency.
    """
    def cells(line: str) -> list[str]:
        return [cell.strip() for cell in line.split(" | ")][1:]

    def number(cell: str) -> Decimal | None:
        value = clean_number(cell) if re.search(r"\d", cell) and "%" not in cell else None
        return abs(Decimal(value)) if value and re.fullmatch(r"-?\d+(\.\d+)?", value) else None

    wanted = cells(target)
    rows = [cells(line) for line in text.split("\n") if line != target and " | " in line]
    rows = [row for row in rows if len(row) == len(wanted)]
    found = set()
    for scale, size in (("thousand", Decimal(1000)), ("million", Decimal(1000000)), ("one", Decimal(1))):
        for column, printed in enumerate(wanted):
            column_values = [value for row in rows if (value := number(row[column])) is not None]
            # Counted by figure, because one figure can be stored twice with different rounding.
            matches = sum(any(abs(value * size - abs(amount)) <= size / 2 for value in column_values for amount in amounts if abs(amount) > size * 10) for amounts in known.values())
            if matches >= 2 and number(printed):
                found.add((printed, scale))
    return found.pop() if len(found) == 1 else None


_DEPOSITS = re.compile(r"^\W*(due to customers|deposits from customers|customer (deposits|accounts)|客[户戶]存款)(?!.{0,3}(净|淨|net))", re.I)
_LARGE = re.compile(r"\d{1,3}(?:,\d{3}){2,}")
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_FULL_DATE = re.compile(rf"(\d{{1,2}}) ({'|'.join(_MONTHS)}) (20\d\d)|({'|'.join(_MONTHS)}) (\d{{1,2}}), (20\d\d)|(20\d\d)\s*年\s*(\d{{1,2}})\s*月\s*(\d{{1,2}})\s*日", re.I)


def full_dates(text: str) -> list[date]:
    """Every complete date in English or Chinese, in the order it is first printed."""
    found = []
    for match in _FULL_DATE.finditer(text):
        one = match.groups()
        year, month, day = (one[2], _MONTHS.index(one[1].lower()) + 1, one[0]) if one[0] else (one[5], _MONTHS.index(one[3].lower()) + 1, one[4]) if one[3] else one[6:9]
        try:
            found.append(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return list(dict.fromkeys(found))


def dated_deposits(pages: list[tuple[str, str]]) -> dict[date, tuple[str, str, str]]:
    """A bank's customer deposits by date: (figure as printed, page ID, row), read from its own reports. pages: (page ID, text).

    A balance sheet has two dated columns, the newer one first. Other tables use the same label for cash flows or for undiscounted
    amounts. So a figure counts only if another page confirms it for the same date, and no other figure is confirmed as often.
    """
    votes: dict[date, dict[str, int]] = {}
    places: dict[tuple[date, str], tuple[str, str]] = {}
    for page_id, text in pages:
        dates = full_dates(text)
        for row in text.split("\n"):
            numbers = _LARGE.findall(row) if _DEPOSITS.match(row) else []
            if len(dates) == 2 and dates[0] > dates[1] and len(numbers) == 2:
                for day, number in zip(dates, numbers):
                    places.setdefault((day, number), (page_id, row))
            elif len(dates) == 1 and numbers and len(parts := re.findall(r"\d{1,3}(?:,\d{3})+", row)) >= 4 and parts[-1] == numbers[-1]:
                numbers = numbers[-1:]  # One date, split by term or currency. The last column is the total
            else:
                continue
            for day, number in zip(dates, numbers):
                votes.setdefault(day, {})[number] = votes.get(day, {}).get(number, 0) + 1
    sure = {}
    for day, counted in votes.items():
        ranked = sorted(counted.items(), key=lambda item: -item[1])
        if ranked[0][1] >= 2 and (len(ranked) == 1 or ranked[1][1] < ranked[0][1]) and (day, ranked[0][0]) in places:
            sure[day] = (ranked[0][0], *places[(day, ranked[0][0])])
    return sure


_RATIO_ROWS = {
    "cet1_ratio": (re.compile(r"^\W*\d*\W*(common equity tier 1|cet1|core tier 1|核心一[级級])\s*(capital\s*)?(adequacy\s*)?(ratio|[资資]本充足率)", re.I), 4, 45),
    "lcr": (re.compile(r"^\W*\d*\W*(liquidity coverage ratio|lcr|流[动動]性覆[盖蓋]率)", re.I), 60, 900),
    "nsfr": (re.compile(r"^\W*\d*\W*(net stable funding ratio|nsfr|[净淨][稳穩]定[资資]金比[例率])", re.I), 60, 400),
    "bad_loan_ratio": (re.compile(r"^\W*\d*\W*(non-performing loans?\s*(\(\W*npls?\W*\)\s*)?ratio|npl ratio|(classified|impaired) loan ratio|不良[贷貸]款率)", re.I), 0, 30),
}
_REQUIRED = re.compile(r"requirement|minimum|buffer|surcharge|available|要求|附加|最低|[缓緩][冲衝]", re.I)
_CN_DAY, _CN_YEAR = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日"), re.compile(r"(20\d\d)\s*年")
_EN_DAY = re.compile(rf"(?:(\d{{1,2}})\s+({'|'.join(_MONTHS)})|({'|'.join(_MONTHS)})\s+(\d{{1,2}}))(?!\s*,?\s*20\d\d)", re.I)


def _column_days(rows: list[str], index: int) -> list[date] | None:
    """The dates of the columns above a row: written in full on one line, or the years on one line and the days on the next."""
    for at in range(index - 1, -1, -1):
        full = [match for match in _FULL_DATE.finditer(rows[at])]
        if len(full) >= 2:
            return full_dates(rows[at]) if len(full_dates(rows[at])) == len(full) else None
        for one, two in ((rows[at - 1] if at else "", rows[at]), (rows[at], rows[at - 1] if at else "")):
            years = _CN_YEAR.findall(one) or re.findall(r"\b(20\d\d)\b", one)
            days = [(int(month), int(day)) for month, day in _CN_DAY.findall(two)] or [(_MONTHS.index((match[2] or match[3]).lower()) + 1, int(match[1] or match[4])) for match in _EN_DAY.finditer(two)]
            if len(years) >= 2 and len(years) == len(days):
                try:
                    return [date(int(year), *day) for year, day in zip(years, days)]
                except ValueError:
                    return None
    return None


def dated_ratios(pages: list[tuple[str, str]]) -> dict[str, dict[date, tuple[str, str, str]]]:
    """A bank's CET1, liquidity and bad loan ratios by date, as item -> date -> (figure as printed, page ID, row), from its own reports.

    Banks print them in one table with a column for each quarter end (KM1 in the Pillar 3 report). A row counts only if it has exactly one
    figure for each dated column. If two tables disagree on a date, neither is used.
    """
    found: dict[str, dict[date, tuple[str, str, str]]] = {}
    doubtful: set[tuple[str, date]] = set()
    for page_id, text in pages:
        rows = [" ".join(row.split()) for row in text.split("\n")]
        for index, row in enumerate(rows):
            for item, (label, least, most) in _RATIO_ROWS.items():
                if not (match := label.match(row)) or _REQUIRED.search(row):
                    continue
                printed = re.findall(r"(?<![\d(])\d{1,3}(?:\.\d{1,2})?(?![\d)])", re.sub(r"\((\d+|i+|%)\)|（[^）]*）", " ", row[match.end():]))
                days = _column_days(rows, index)
                if not days or len(printed) != len(days) or not all(least <= Decimal(figure) <= most for figure in printed):
                    continue
                for day, figure in zip(days, printed):
                    old = found.setdefault(item, {}).setdefault(day, (figure, page_id, row))
                    if Decimal(old[0]) != Decimal(figure):
                        doubtful.add((item, day))
    return {item: {day: entry for day, entry in by_day.items() if (item, day) not in doubtful} for item, by_day in found.items()}


_AT_COST = re.compile(r"(measured at amorti[sz]ed cost|at amorti[sz]ed cost|held.to.maturity|以?[摊攤][余餘]成本[计計]量的?(金融投[资資]|[债債][务務]工具|[债債]券))", re.I)
_CARRYING, _FAIR = re.compile(r"carrying\s+(amount|value)|book value|[账賬帳]面(价值|價值|余额|餘額|金额|金額)", re.I), re.compile(r"fair value|公允(价值|價值)", re.I)


def bonds_at_cost(pages: list[tuple[str, str]]) -> dict[date, tuple[str, str, str, str]]:
    """Bonds held at cost by date: (book value, fair value, page ID, row), from the note on fair values. pages: (page ID, text).

    A row is used only if it proves itself: the fair value is the sum of its three levels. Or the page has two columns only, book value first.
    """
    found: dict[date, tuple[str, str, str, str]] = {}
    for page_id, text in pages:
        if not (_CARRYING.search(text) and _FAIR.search(text) and _AT_COST.search(text)):
            continue
        day: date | None = None
        for row in text.split("\n"):
            if (named := full_dates(row)) and len(named) == 1:
                day = named[0]
            numbers = re.findall(r"\d{1,3}(?:,\d{3})+|(?<![\d,.])[–—-](?![\d,.])", row)
            if day is None or day in found or not _AT_COST.search(row) or len([number for number in numbers if number[0].isdigit()]) < 2:
                continue
            sizes = [Decimal(number.replace(",", "")) if number[0].isdigit() else Decimal(0) for number in numbers]
            book, fair = None, None
            if len(sizes) == 5 and sizes[1] == sum(sizes[2:]):
                book, fair = numbers[0], numbers[1]  # Book value, fair value, then the three levels
            elif len(sizes) == 5 and sizes[4] == sum(sizes[1:4]):
                book, fair = numbers[0], numbers[4]  # Book value, the three levels, then their total
            elif len(sizes) == 2 and _CARRYING.search(text).start() < _FAIR.search(text).start() and "level 1" not in text.casefold():
                book, fair = numbers
            if book and fair and Decimal("0.5") < Decimal(fair.replace(",", "")) / Decimal(book.replace(",", "")) < 2:
                found[day] = (book, fair, page_id, row)
    return found


def coming_buffer(pages: list[tuple[str, str]], as_of: date) -> tuple[date, str, str, str, str] | None:
    """A capital buffer that changes on a known later date: (date, new level, level today, page ID, passage). None unless one sentence has all of it."""
    for page_id, text in pages:
        for match in _FULL_DATE.finditer(text):
            later = full_dates(match.group(0))
            if not later or not 0 < (later[0] - as_of).days <= 730:
                continue
            end = re.compile(r"。|(?<=[a-z%)])\.(\s|$)").search(text, match.end())
            passage = text[match.start(): min(end.end() if end else len(text), match.end() + 400)].strip()
            before = re.split(r"。|\.\s", text[max(0, match.start() - 160): match.start()])[-1]
            shares = re.findall(r"(\d{1,2}(?:\.\d+)?)\s*%", passage)
            if len(set(shares)) == 2 and re.search(r"buffer|surcharge|additional capital|附加[资資]本|[缓緩][冲衝][资資]本|[储儲][备備][资資]本", re.sub(r"\s+", " ", before + passage), re.I):
                new = shares[0]  # The new level follows the later date. The other one applies until then
                return later[0], new, next(share for share in shares if share != new), page_id, passage
    return None


def _note_reconciliation(ctx: "Context", fact: Fact) -> bool:
    """Code looks for the reconciliation table, because it decides which EBITDA sets the level (TECH_SPEC 7.1)."""
    if any(other.item == "ebitda_adjustments_published" and re.match(r"(yes|no)\b", (other.text_value or "").strip(), re.I) for other in ctx.store.facts(ctx.case_id)):
        return False
    document_id = ctx.store.page(ctx.case_id, fact.page_id).document_id
    for page in ctx.store.pages(ctx.case_id, document_id):
        if target := reconciliation_row(page.text):
            ctx.store.add_fact(ctx.case_id, question_id=fact.question_id, company=fact.company, scope=fact.scope, item="ebitda_adjustments_published", text_value="yes", page_id=page.id, quote=target[:400], saved_by="code")
            return True
    return False


def _close_names(item: str) -> list[str]:
    """Calculator names that share most of their words with a made-up one."""
    words = set(item.split("_")) - {"total", "and", "of", "the"}
    scored = [(len(words & set(name.split("_"))) / len(words | set(name.split("_"))), name) for name in figure_names()] if words else []
    return [name for score, name in sorted(scored, reverse=True)[:3] if score >= 0.3]


class SaveClaim(Arguments):
    question_id: str
    text: str = Field(min_length=5, max_length=600, description="The statement to test, in one sentence")
    page_id: str
    quote: str = Field(min_length=4, max_length=3000, description="Exact words from the page")
    key: bool = Field(default=False, description="True if the decision depends on this claim")
    label: Literal["untested", "proven", "unproven", "contradicted"] = Field(default="untested", description="proven needs a signed document or an independent source")
    evidence_fact_ids: list[str] = Field(default_factory=list, description="Facts that prove or contradict the claim")
    reason: str | None = Field(default=None, max_length=600)


@tool("save_claim", "Saves a statement from an application or pitch deck, to be tested. Always Tier D. Call it again with the same text to update its label.", SaveClaim)
def save_claim(ctx: "Context", agent: str, args: SaveClaim) -> dict[str, Any]:
    _question(ctx, args.question_id)
    facts = {fact.id: fact for fact in ctx.store.facts(ctx.case_id)}
    if unknown := set(args.evidence_fact_ids) - set(facts):
        raise ToolProblem(f"Unknown fact IDs: {', '.join(sorted(unknown))}")
    _check_evidence(ctx, args.label, [facts[fact_id] for fact_id in args.evidence_fact_ids], args.text)
    # Without a reason, a live report had "Proven" beside a dash. The evidence then speaks in its own words
    reason = args.reason or next((fact.text_value or f"The source says: “{' '.join(fact.quote.split())[:500]}”" for fact in (facts[fact_id] for fact_id in args.evidence_fact_ids)), None)
    changes = {"label": args.label, "evidence_fact_ids": args.evidence_fact_ids, "reason": reason, "key": args.key}
    for claim in ctx.store.claims(ctx.case_id):
        if claim.text.casefold() == args.text.casefold():
            return {"claim_id": ctx.store.update_claim(ctx.case_id, claim.id, **changes).id, "updated": True}
    return {"claim_id": ctx.store.add_claim(ctx.case_id, question_id=args.question_id, text=args.text, page_id=args.page_id, quote=args.quote, **changes).id, "tier": "D"}


_BY_THE_COMPANY = {"company_announcement", "marketing", "web_page", "social_post", "pitch_deck", "business_plan", "loan_application", "forecast", "management_accounts", "wealth_statement"}
_CLAIM_WORDS = {"company", "founder", "founders", "their", "which", "with", "from", "that", "have", "been", "this", "were", "will", "over", "more", "than", "business", "group", "million", "billion", "limited"}


def _stems(text: str) -> set[str]:
    return {word[:6] for word in re.findall(r"[a-z]{4,}", text.lower()) if word not in _CLAIM_WORDS} | set(re.findall(r"[\u4e00-\u9fff]{2}", text)) | {number.replace(",", "") for number in re.findall(r"\d[\d,]*(?:\.\d+)?", text) if len(number) > 1}


def _check_proof(ctx: "Context", claim: str, evidence: list[Fact]) -> None:
    """"Proven" needs someone other than the company, or a signed or audited document, and it has to be about the claim itself."""
    words = _stems(claim)
    independent = [fact for fact in evidence if ctx.store.document(ctx.case_id, ctx.store.page(ctx.case_id, fact.page_id).document_id).document_type not in _BY_THE_COMPANY]
    if not independent:
        raise ToolProblem("The company's own press release, website or deck can't prove its own claim. 'proven' needs an independent source, or a signed or audited document. Use 'unproven' until there is some")
    if not any(len(words & _stems(f"{fact.item.replace('_', ' ')} {fact.text_value or ''} {fact.quote} {fact.value or ''}")) >= min(2, len(words)) for fact in independent):
        raise ToolProblem("This fact is about something else than the claim. Cite a fact that shows the claim itself, or use 'unproven'")


def _check_evidence(ctx: "Context", label: str, evidence: list[Fact], claim: str = "") -> None:
    if label in ("proven", "contradicted") and not {_tier(ctx, fact) for fact in evidence} & {"A", "B", "C"}:
        raise ToolProblem(f"'{label}' needs evidence from outside the pitch or application. Use 'unproven' until there is some")
    if label == "proven":
        _check_proof(ctx, claim, evidence)


class LabelClaim(Arguments):
    claim_id: str
    label: Literal["proven", "unproven", "contradicted"] = Field(description="proven needs a signed document or an independent source. unproven: looked for, and nothing shows it")
    evidence_fact_ids: list[str] = Field(default_factory=list, description="Saved facts about this same claim that prove or contradict it")
    reason: str = Field(min_length=10, max_length=600, description="What the evidence shows about this claim, or where you looked")


@tool("label_claim", "Sets the result of testing one claim that was saved earlier. It can't change the claim's words or whether it is key.", LabelClaim)
def label_claim(ctx: "Context", agent: str, args: LabelClaim) -> dict[str, Any]:
    facts = {fact.id: fact for fact in ctx.store.facts(ctx.case_id)}
    if unknown := set(args.evidence_fact_ids) - set(facts):
        raise ToolProblem(f"Unknown fact IDs: {', '.join(sorted(unknown))}")
    told = next((claim.text for claim in ctx.store.claims(ctx.case_id) if claim.id == args.claim_id), None)
    if told is None:
        raise ToolProblem(f"{args.claim_id} isn't a claim in this case")
    _check_evidence(ctx, args.label, [facts[fact_id] for fact_id in args.evidence_fact_ids], told)
    claim = ctx.store.update_claim(ctx.case_id, args.claim_id, label=args.label, evidence_fact_ids=args.evidence_fact_ids, reason=_without_ids(args.reason) or args.reason)
    return {"claim_id": claim.id, "label": claim.label}


def _tier(ctx: "Context", fact: Fact) -> str:
    return ctx.store.document(ctx.case_id, ctx.store.page(ctx.case_id, fact.page_id).document_id).tier


class ReportGap(Arguments):
    question_id: str
    item: clipped(200) = Field(min_length=2, max_length=200, description="What is missing")
    reason: Literal["not_found", "no_access", "not_disclosed"] = Field(default="not_found", description="not_disclosed: the company's own report says or shows that it doesn't publish this. Then nobody has to look for it")
    tried: list[str] = Field(min_length=1, max_length=12, description="Where you looked")
    request: clipped(500) = Field(min_length=5, max_length=500, description="What to ask the user or the company for")


_TYPED_IN = {"new_loan_amount": "amount", "new_loan_rate": "interest_rate", "new_loan_years": "tenor_months", "loan_amount": "amount", "loan_purpose": "purpose", "share_price": "share_price", "collateral_value": "collateral", "collateral": "collateral"}


@tool("report_gap", "Records what couldn't be found, and where you looked. Never guess instead.", ReportGap)
def report_gap(ctx: "Context", agent: str, args: ReportGap) -> dict[str, Any]:
    _question(ctx, args.question_id)
    if (given := _TYPED_IN.get(args.item.strip().casefold().replace(" ", "_"))) and getattr(ctx.case.intake, given, None) is not None:
        raise ToolProblem("The user gave this in the application, so it isn't missing. Don't report it")
    for gap in ctx.store.gaps(ctx.case_id):
        if (gap.question_id, gap.item.casefold()) == (args.question_id, args.item.casefold()):
            return {"gap_id": gap.id, "already_saved": True}
    return {"gap_id": ctx.store.add_gap(ctx.case_id, **args.model_dump()).id}


# ------------------------------------------------------------------ intake
class PlannedQuestion(Arguments):
    id: str = Field(description="An ID from the checklist, or USER-1, USER-2 for an extra question")
    text: str | None = Field(default=None, max_length=600, description="Only for an extra question, or to make a checklist question more specific")
    researcher: Literal["financial", "legal", "business", "goal"] | None = None


class SavePlan(Arguments):
    company_match: int | None = Field(default=None, ge=0, description="The number of the best match from find_company")
    borrower_type: BorrowerType | None = Field(default=None, description="Lender only, for an unlisted company: sme, startup, new_business (under 1 year old) or large")
    company_type: CompanyType | None = Field(default=None, description="bank or insurer, if this company is one. They are tested with other ratios")
    assumptions: list[str] = Field(default_factory=list, max_length=20, description="One sentence for each unknown answer")
    questions: list[PlannedQuestion] = Field(min_length=1, max_length=30, description="Every checklist question, ordered by effect on the decision")


NO_RECORD = "No public record has exactly this name"


def adopt_match(ctx: "Context", match: Company) -> None:
    """Uses a public record for the user's company, but only if the name is the same. "Prenetics Global" isn't "Prenetics":
    a parent or sister company never replaces the one the user typed. They choose it themselves if they meant it.

    A company that the user already confirmed stays as it is. A record of the same company only fills in what is missing."""
    case = ctx.case
    if case.company.confirmed_by_user:
        if same_record(case.company, match) and not (match.stock_code and case.company.stock_code and match.stock_code != case.company.stock_code):
            ctx.store.update_case(ctx.case_id, company=fill_in(case.company, match).model_copy(update={"confirmed_by_user": True}))
        return
    if company_words(match.legal_name) == company_words(case.company.legal_name):
        ctx.store.update_case(ctx.case_id, company=match.model_copy(update={"stock_code": match.stock_code or case.company.stock_code, "confirmed_by_user": False}))
        return
    place = f", registered in {match.place_of_registration}" if match.place_of_registration else ""
    note = f"{NO_RECORD}. The closest is {match.legal_name}{place}. Confirm which company you mean."
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*case.assumptions, note])))


def plan_rules(ctx: "Context") -> list[dict[str, Any]]:
    """The checklist for this case. Without a loan request, the questions about one are left out, because they can't be answered (A2.3, TECH_SPEC 5)."""
    case = ctx.case
    asked = about_a_loan(case, ctx.store.documents(ctx.case_id))
    return [rule for rule in checklist(case.goal) if asked or not rule.get("needs_loan_request")]


_LOAN_TERMS = re.compile(r"\b(loan|facility|tenor|repayment source|unsecured|collateral|guarant(or|ee)|draw-?down)\b", re.I)
# Words about a loan that somebody asked for. A company's existing loans and facilities are its own business, and stay.
_ABOUT_ONE_LOAN = re.compile(
    r"\b(requested|proposed|our) (facility|loan)\b|\bif the (facility|loan|lender)\b|\bidentity of the lend|\b(lending|signing) (entity|institution)\b"
    r"|\bdraw-?down\b[^.]{0,40}\b(should|must|until|before)\b|\bbefore (any )?(draw-?down|payout)\b|\bexposure (cannot|can't|can not) be sized\b|\btreat(s|ed)?\b[^.]{0,60}\bunsecured\b"
    r"|\b(purpose|amount|tenor|repayment source|security|collateral|guarant\w+)\b[^.]{0,90}\b(not|n't)( been)? (provided|supplied|given|named|found|stated|known|on file)\b"
    r"|\bno (security|guarant\w+|collateral|facility|loan)\b[^.]{0,70}\b(found|named|provided|offered|given|supplied|requested)\b"
    r"|\b(provide|confirm|obtain|get|request|ask for|state)\b[^.]{0,40}\b(facility|loan)('s)? (type|amount|terms?|purpose|request)\b", re.I)


_EXAMPLES = re.compile(r"\s*\((?:e\.g\.|such as|for example|including)[^()]*\)", re.I)


def _without_examples(text: str, known: str) -> str:
    """A question without examples that come from the model's memory. A live plan asked about "the founders' (e.g. Philip Ching, Zack Li) experience", and no document names either."""
    unknown = lambda match: any(name.casefold() not in known for name in re.findall(r"\b[A-Z][A-Za-z]{2,}", match[0][1:].partition(" ")[2]))  # noqa: E731
    return re.sub(r"\s+", " ", _EXAMPLES.sub(lambda match: "" if unknown(match) else match[0], text)).strip()


@tool("save_plan", "Saves the company match, assumptions and ordered questions for the user to approve. Research can't start until they do.", SavePlan)
def save_plan(ctx: "Context", agent: str, args: SavePlan) -> dict[str, Any]:
    case = ctx.case
    rules, everything = {rule["id"]: rule for rule in plan_rules(ctx)}, {rule["id"] for rule in checklist(case.goal)}
    asked = about_a_loan(case, ctx.store.documents(ctx.case_id))
    if missing := set(rules) - {question.id for question in args.questions}:
        raise ToolProblem(f"The plan leaves out checklist questions: {', '.join(sorted(missing))}")
    questions = []
    known = " ".join([case.model_dump_json(), *(page.text for page in ctx.store.pages(ctx.case_id))]).casefold()
    for order, planned in enumerate(args.questions):
        rule = rules.get(planned.id)
        if rule is None and planned.id in everything:
            continue  # A question about a loan that nobody asked for
        if rule is None and not (planned.id.startswith("USER-") and planned.text and planned.researcher):
            raise ToolProblem(f"{planned.id} isn't in the checklist. An extra question needs an ID such as USER-1, its text and a researcher")
        questions.append(Question(id=planned.id, text=_without_examples(planned.text, known) if planned.text else rule["text"], order=order, researcher=rule["researcher"] if rule else planned.researcher, critical=bool(rule and rule["critical"])))
    if args.company_match is not None:
        if args.company_match >= len(case.company_matches):
            raise ToolProblem("There is no company match with that number")
        adopt_match(ctx, case.company_matches[args.company_match])
    case = ctx.case
    if case.goal == "lender":
        listed = ctx.case.company.listed_on_hkex or ctx.case.company.stock_code
        ctx.store.update_case(ctx.case_id, borrower_type="large" if listed else args.borrower_type or case.borrower_type)
    if args.company_type and case.company_type == "ordinary":  # Never undoes the user's own choice. They confirm the plan either way
        ctx.store.update_case(ctx.case_id, company_type=args.company_type)
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*case.assumptions, *(text for text in args.assumptions if case.goal != "lender" or asked or not _LOAN_TERMS.search(text))])))
    ctx.store.set_questions(ctx.case_id, questions)
    ctx.inbox["plan_saved"] = True
    return {"status": "saved. The user now confirms the company and the plan"}


# ------------------------------------------------------------------ supervisor
class NoArguments(Arguments):
    pass


@tool("get_progress", "Shows each question with its status, facts, gaps and conflicts, and the limits left.", NoArguments)
def get_progress(ctx: "Context", agent: str, args: NoArguments) -> dict[str, Any]:
    facts, gaps, conflicts = ctx.store.facts(ctx.case_id), ctx.store.gaps(ctx.case_id), ctx.store.conflicts(ctx.case_id)
    limits = config()["limits"]
    names, mine = figure_names(), [fact for fact in facts if fact.scope == "group"]
    lists = {rule["id"]: figures_for(rule, ctx.case.company_type) for rule in checklist(ctx.case.goal)}
    held, doubted = {fact.item for fact in mine}, {fact.item for fact in mine if fact.status == "disagrees"}

    def figures(question: Question) -> dict[str, list[str]]:
        """Which figures of this question nobody has, and which don't agree with the others. These are what is worth another look."""
        wanted = [name for name in lists.get(question.id, []) if name in names and name not in ("share_price", "fx_rate_closing")]
        found = {"figures_not_found": [name for name in wanted if name not in held and not names[name].get("rare")][:12], "figures_that_dont_agree": [name for name in wanted if name in doubted]}
        return {name: value for name, value in found.items() if value}

    return {"round": ctx.round, "rounds_allowed": limits["research_rounds"], "assignments_left": limits["researchers_at_once"] - len(ctx.assignments),
            "questions": [{"id": question.id, "text": question.text, "critical": question.critical, "best_researcher": question.researcher, "status": question.status, "facts": sum(fact.question_id == question.id for fact in facts),
                           "gaps": [gap.item for gap in gaps if gap.question_id == question.id][:8], "open_conflicts": sum(conflict.question_id == question.id and conflict.state == "open" for conflict in conflicts), **figures(question)}
                          for question in ctx.store.questions(ctx.case_id)]}


class AssignResearch(Arguments):
    researcher: Literal["financial", "legal", "business", "goal"]
    question_ids: list[str] = Field(min_length=1, description="One to three questions")
    focus: clipped(2000) = Field(default="", max_length=2000, description="What is still missing, and where to look next. Two sentences at most")


@tool("assign_research", "Gives one to three questions to one researcher for this round. Up to four researchers work at once.", AssignResearch)
def assign_research(ctx: "Context", agent: str, args: AssignResearch) -> dict[str, Any]:
    from ..agents.context import Assignment

    limits = config()["limits"]
    if ctx.round > limits["research_rounds"]:
        raise ToolProblem("The research rounds are used up. Call finish_research")
    if len(ctx.assignments) >= limits["researchers_at_once"]:
        raise ToolProblem(f"All {limits['researchers_at_once']} researchers are busy in this round")
    if len(set(args.question_ids)) > limits["questions_per_assignment"] and ctx.round > 1:
        raise ToolProblem(f"Give at most {limits['questions_per_assignment']} questions at a time")
    if any(assignment.researcher == args.researcher for assignment in ctx.assignments):
        raise ToolProblem(f"The {args.researcher} researcher already has work in this round")
    for question_id in args.question_ids:
        _question(ctx, question_id)
    ctx.assignments.append(Assignment(args.researcher, list(dict.fromkeys(args.question_ids)), args.focus))
    return {"status": "assigned", "assignments_left": limits["researchers_at_once"] - len(ctx.assignments)}


class FinishResearch(Arguments):
    reason: clipped(500) = Field(min_length=5, max_length=500)


@tool("finish_research", "Ends the research stage. Questions that are still open are recorded as gaps.", FinishResearch)
def finish_research(ctx: "Context", agent: str, args: FinishResearch) -> dict[str, Any]:
    if ctx.assignments:
        raise ToolProblem("You already assigned work in this round. Let it finish first")
    ctx.finished_reason = args.reason
    return {"status": "research finished"}


# ------------------------------------------------------------------ cross-checker
class ListFacts(Arguments):
    question_id: str | None = None
    item: str | None = None
    period_end: date | None = None


@tool("list_facts", "Lists stored facts and claims, by question, item or period.", ListFacts)
def list_facts(ctx: "Context", agent: str, args: ListFacts) -> dict[str, Any]:
    facts = [fact for fact in ctx.store.facts(ctx.case_id) if (args.question_id in (None, fact.question_id)) and (args.item in (None, fact.item)) and (args.period_end in (None, fact.period_end))]
    claims = [claim for claim in ctx.store.claims(ctx.case_id) if args.item is None and args.period_end is None and args.question_id in (None, claim.question_id)]
    sources = page_sources(ctx)
    return {"facts": [describe_fact(fact, sources) for fact in facts[:120]], "claims": [{"claim_id": claim.id, "text": claim.text, "label": claim.label, "key": claim.key, "page_id": claim.page_id} for claim in claims], "total": len(facts)}


def page_sources(ctx: "Context") -> dict[str, Any]:
    documents = {document.id: document for document in ctx.store.documents(ctx.case_id)}
    return {page_id: (documents[document_id], number) for page_id, document_id, number in ctx.store.page_places(ctx.case_id) if document_id in documents}


def describe_fact(fact: Fact, sources: dict[str, Any]) -> dict[str, Any]:
    """A fact with its source, and without who saved it: checkers never see the researcher's side."""
    document, number = sources[fact.page_id]
    shown = {"fact_id": fact.id, "question_id": fact.question_id, "item": fact.item, "value": f"{fact.value} {fact.currency or ''} {fact.scale if fact.scale != 'one' else ''}".strip() if fact.value else None, "words": fact.text_value,
             "status": {"checked": "checked", "disagrees": "doesn't agree"}.get(fact.status or "", "not checked") if fact.status else None, "check": fact.check, "basis": fact.basis if fact.basis != "actual" else None, "parts": [part.model_dump() for part in fact.parts] or None,
             "period": " to ".join(str(day) for day in (fact.period_start, fact.period_end) if day) or None, "scope": fact.scope if fact.scope != "group" else None, "company": fact.company, "event": fact.event_rule,
             "quote": fact.quote[:400], "page_id": fact.page_id, "source": f"{document.title}, page {number}", "origin": document.origin, "tier": document.tier, "published_on": str(document.published_on)}
    return {name: value for name, value in shown.items() if value is not None}


class CompareFacts(Arguments):
    first: list[str] = Field(min_length=1, max_length=6, description="Fact IDs. Several are added together")
    second: list[str] = Field(min_length=1, max_length=6)


def _facts(ctx: "Context", fact_ids: list[str]) -> list[Fact]:
    known = {fact.id: fact for fact in ctx.store.facts(ctx.case_id)}
    if unknown := set(fact_ids) - set(known):
        raise ToolProblem(f"Unknown fact IDs: {', '.join(sorted(unknown))}")
    return [known[fact_id] for fact_id in fact_ids]


def stored_rates(ctx: "Context") -> dict[tuple[str, str], Decimal]:
    rates = {}
    for fact in ctx.store.facts(ctx.case_id):
        if fact.item in ("fx_rate_average", "fx_rate_closing") and "/" in (fact.text_value or "") and (value := fact_amount(fact)):
            base, quote = (_CURRENCIES.get(part.strip().upper(), part.strip().upper()) for part in fact.text_value.split("/", 1))
            rates[(base, quote)], rates[(quote, base)] = value, 1 / value
    return rates


@tool("compare_facts", "Code converts units and currency, checks period and scope, and returns the difference. Rounding differences are labelled as harmless.", CompareFacts)
def compare_facts(ctx: "Context", agent: str, args: CompareFacts) -> dict[str, Any]:
    result = compare(_facts(ctx, args.first), _facts(ctx, args.second), stored_rates(ctx))
    return {"same": result.same, "harmless": result.harmless, "cause": result.cause, "difference": format(result.difference, "f") if result.difference is not None else None,
            "relative": f"{(result.relative * 100).quantize(Decimal('0.0001'))}%" if result.relative is not None else None, "checks": [check.model_dump() for check in result.checks], "summary": result.summary}


# In a live run, "these bonds are filed under what the bank owes" was logged, and the report then explained it to the reader.
_RECORD_KEEPING = re.compile(r"\b(filed|label(l)?ed|saved|stored|tagged|placed|recorded|classified) (under|as|in)\b[^.]{0,60}\b(LEN|COM|EQ|STA|USER)-\d|\bfact(s)? label(l)?ed\b|\bfact_[0-9a-f]{6}|\bquestion (LEN|COM|EQ|STA)-\d|\b(extraction|recording|transcription|data[- ]entry|unit|scale)([- ]unit)? (error|mistake)\b|\bstored (figure|value|amount|unit|scale)\b|\b(wrongly|incorrectly) (stored|saved|recorded)\b|\b(is|are|was|were) (stored|saved) (once|twice|two|again|under|with)\b|\bmis-?dated (fact|record|entry)|\bcorrect the [\w-]+ (fact|record|entry)\b", re.I)


_SECURITY = r"(bonds?|notes?|debentures?|shares|securities)"
_DAY_NAMED = rf"\b(in|on)\s+(\d{{1,2}}\s+)?({'|'.join(_MONTHS)})\s+(\d{{1,2}},?\s+)?20\d\d\b"
_ISSUED_THEN = re.compile(rf"{_DAY_NAMED}[^.;]{{0,60}}\b(issued|raised|sold|placed|launched)\b[^;]{{0,160}}{_SECURITY}|\b(issued|raised|sold|placed|launched)\b[^;]{{0,160}}{_SECURITY}[^;]{{0,80}}{_DAY_NAMED}", re.I)
_LATER_ACT = re.compile(r"adjustments?\s+(to|of)|conversion price|redemption|redeem|repurchase|buy-?back|cancellation|interest payment|repayment|maturity|voting results", re.I)
_ISSUE_WORDS = re.compile(r"\bissu(ed|ance|ing)\b|\bissue of\b|\bcompleti(on|ng)\b|\bcompleted\b|\bplac(ed|ing|ement)\b|\braised\b|\bsold\b|\blaunch|发行|發行", re.I)


def wrong_act(text: str, quotes: list[str]) -> str | None:
    """A later step, such as a new conversion price, read as the day the bonds were issued. A live run said that ANTA issued bonds in May 2026,
    from a notice about their conversion price. They were issued in December 2024."""
    if _ISSUED_THEN.search(text) and any(_LATER_ACT.search(quote) for quote in quotes) and not any(_ISSUE_WORDS.search(quote) for quote in quotes):
        return "The passage gives the date of a later step, such as a change of the conversion price. It doesn't say when they were issued"
    return None


class LogConflict(Arguments):
    question_id: str
    type: Literal["number", "status", "story", "timing", "omission"]
    fact_ids: list[str] = Field(default_factory=list)
    claim_ids: list[str] = Field(default_factory=list)
    likely_explanation: str = Field(min_length=10, max_length=800)
    settling_action: str = Field(min_length=10, max_length=500, description="The one action that would settle it")
    state: Literal["explained", "open"]


@tool("log_conflict", "Records a contradiction between two sources, after harmless causes are ruled out. Code sets the severity.", LogConflict)
def log_conflict(ctx: "Context", agent: str, args: LogConflict) -> dict[str, Any]:
    _question(ctx, args.question_id)
    if _RECORD_KEEPING.search(args.likely_explanation) or _RECORD_KEEPING.search(args.settling_action):
        raise ToolProblem("This is about how a fact was stored, not about the company. A conflict needs two sources that disagree about the company itself")
    facts = _facts(ctx, args.fact_ids)
    if problem := wrong_act(args.likely_explanation, [fact.quote for fact in facts]):
        raise ToolProblem(f"{problem}. Find the day they were issued first, or don't log this")
    claims = [claim for claim in ctx.store.claims(ctx.case_id) if claim.id in args.claim_ids]
    if args.type != "number":
        _check_story(ctx, args, facts, [claim.quote for claim in claims])
    why = agreement(facts, claims) if args.state == "open" else None
    if why:
        args = args.model_copy(update={"state": "explained", "likely_explanation": f"{why}. {args.likely_explanation}"[:800]})
    involved = set(args.fact_ids) | set(args.claim_ids)
    for conflict in ctx.store.conflicts(ctx.case_id):
        if involved == set(conflict.fact_ids) | set(conflict.claim_ids):
            changes = {"state": args.state, "likely_explanation": args.likely_explanation, "settling_action": args.settling_action}
            return {"conflict_id": ctx.store.update_conflict(ctx.case_id, conflict.id, **changes).id, "updated": True, **({"note": _EXPLAINED} if why else {})}
    if len(facts) >= 2 and args.type == "number":
        result = compare(facts[:1], facts[1:2], stored_rates(ctx))
        if result.harmless:
            raise ToolProblem(f"Not a contradiction. {result.summary}")
        checks = result.checks
    else:
        quotes = [fact.quote for fact in facts] + [claim.quote for claim in ctx.store.claims(ctx.case_id) if claim.id in args.claim_ids]
        checks = compare_words(facts, translated=len({bool(re.search(r"[\u3400-\u9fff]", quote)) for quote in quotes}) > 1)
    pages = {fact.page_id for fact in facts} | {claim.page_id for claim in ctx.store.claims(ctx.case_id) if claim.id in args.claim_ids}
    if len(pages) < 2 and args.type != "story":
        raise ToolProblem("A conflict needs two passages from different pages")
    conflict = ctx.store.add_conflict(ctx.case_id, harmless_causes_checked=checks, **args.model_dump())
    return {"conflict_id": conflict.id, "note": _EXPLAINED if why else "Code sets the severity"}


_EXPLAINED = "Saved as explained, because both statements can be true. It doesn't make the question conflicting"


def agreement(facts: list[Fact], claims: list[Any] = ()) -> str | None:
    """Why these records can all be true, or None."""
    sides = [Side(fact.item, fact_amount(fact), fact.text_value or "", fact.quote) for fact in facts] + [Side("", None, claim.text, claim.quote) for claim in claims]
    return both_true(sides) if len(sides) >= 2 else None


def _check_story(ctx: "Context", args: "LogConflict", facts: list[Fact], claim_quotes: list[str]) -> None:
    """Refuses a contradiction that rests on a word which only an agent said, or on one person with two spellings of the name."""
    quoted = "\n".join([*(ctx.store.page(ctx.case_id, fact.page_id).text for fact in facts), *claim_quotes])
    told = " ".join(fact.text_value or "" for fact in facts)
    if words := [word for word in opinions_added(told, quoted) if re.search(rf"\b{re.escape(word)}\b", args.likely_explanation, re.I)]:
        raise ToolProblem(f"No source says {' or '.join(repr(word) for word in words)}. That word is from a saved fact, not from the page. Two sources have to disagree, so don't log this")
    if same := two_spellings([f"{fact.quote}\n{fact.text_value or ''}" for fact in facts], args.likely_explanation, [page.text for page in ctx.store.pages(ctx.case_id)]):
        name, characters, other = same
        raise ToolProblem(f"A stored page prints {characters} beside {name}. {other} may be the same person, with the same characters spelled in Mandarin. If it is, don't log this. If it is somebody else, give the Chinese characters of both names in likely_explanation")


class SetQuestionStatus(Arguments):
    question_id: str
    status: Literal["verified", "single_source", "conflicting", "not_found", "no_access"]
    reason: clipped(500) = Field(min_length=5, max_length=500)


def evidence_status(ctx: "Context", question_id: str) -> tuple[bool, bool, int]:
    """Whether 'verified' is allowed (PRD section 8), whether a conflict is open, and how many facts there are."""
    sources = page_sources(ctx)
    facts = [fact for fact in ctx.store.facts(ctx.case_id) if fact.question_id == question_id and not (ctx.case.goal == "lender" and fact.item == "fx_rate_closing")]  # An exchange rate proves nothing about the borrower
    used = [sources[fact.page_id][0] for fact in facts if sources[fact.page_id][0].tier != "D"]
    open_conflict = any(conflict.question_id == question_id and conflict.state == "open" for conflict in ctx.store.conflicts(ctx.case_id))
    # "One Tier A source with nothing against it" (PRD section 8). An explained conflict still stands against it if the other side isn't Tier A.
    known = {fact.id: fact for fact in ctx.store.facts(ctx.case_id)}
    against = any(sources[known[fact_id].page_id][0].tier != "A" for conflict in ctx.store.conflicts(ctx.case_id) if conflict.question_id == question_id for fact_id in conflict.fact_ids if fact_id in known)
    clean_a = any(document.tier == "A" for document in used) and not open_conflict and not against
    return (clean_a or (len({document.origin for document in used}) >= 2 and not open_conflict)) and not main_facts_missing(ctx, question_id), open_conflict, len(facts)


def main_facts_missing(ctx: "Context", question_id: str) -> list[str]:
    """The main figures of a question that nobody saved from a source above Tier D. One small official fact never makes the whole question Verified (A2.3)."""
    case = ctx.case
    rule = next((rule for rule in checklist(case.goal) if rule["id"] == question_id), None)
    if rule is None:
        return []
    asked, sources = set(figures_for(rule, case.company_type)), page_sources(ctx)
    saved = {fact.item for fact in ctx.store.facts(ctx.case_id) if fact.value is not None and fact.status != "disagrees" and sources[fact.page_id][0].tier != "D" and same_company(fact.company, case.company.legal_name)}
    given = {"share_price"} if case.intake.share_price else set()
    return [group[0] for group in config()["key_figures"][case.goal].get(case.company_type, []) if set(group) & asked and not set(group) & (saved | given)]


def _usable_facts(ctx: "Context", question_id: str) -> bool:
    """Facts from a source above Tier D."""
    sources = page_sources(ctx)
    return any(fact.question_id == question_id and sources[fact.page_id][0].tier != "D" for fact in ctx.store.facts(ctx.case_id))


@tool("set_question_status", "Sets a question's final status. 'verified' is refused unless two independent sources agree, or one Tier A source has nothing against it.", SetQuestionStatus)
def set_question_status(ctx: "Context", agent: str, args: SetQuestionStatus) -> dict[str, Any]:
    _question(ctx, args.question_id)
    may_verify, open_conflict, count = evidence_status(ctx, args.question_id)
    if args.status == "verified" and not may_verify:
        missing = main_facts_missing(ctx, args.question_id)
        raise ToolProblem((f"The main figures of this question aren't saved yet: {', '.join(missing)}. " if missing else "") + "'verified' needs two independent sources, or one Tier A source with nothing against it. Use another status")
    if args.status == "single_source" and count == 0:
        raise ToolProblem("There is no fact for this question. Use not_found or no_access, and report a gap")
    if args.status == "conflicting" and not open_conflict:
        raise ToolProblem("Log the open conflict first")
    if args.status in ("not_found", "no_access") and _usable_facts(ctx, args.question_id):
        raise ToolProblem("There are usable facts for this question, so it isn't 'not found'. Code calculates the ratios later, so a missing ratio isn't a gap. Use verified, single_source or conflicting")
    if args.status in ("not_found", "no_access") and not any(gap.question_id == args.question_id for gap in ctx.store.gaps(ctx.case_id)):
        raise ToolProblem("Report the gap first, with where you looked")
    ctx.store.set_question_status(ctx.case_id, args.question_id, args.status, args.reason)
    return {"status": args.status}


# ------------------------------------------------------------------ decision, report and citations
class SubmitDecision(Arguments):
    judgements: list[Judgement] = Field(description="One for every finding")
    verdict: str
    reasons_for: list[str] = Field(min_length=1, max_length=3)
    reasons_against: list[str] = Field(min_length=1, max_length=3)
    would_change_verdict: list[str] = Field(min_length=1, max_length=5)


@tool("submit_decision", "Submits a judgement for every finding, the draft verdict and the reasons. Code checks it against the limits.", SubmitDecision)
def submit_decision(ctx: "Context", agent: str, args: SubmitDecision) -> dict[str, Any]:
    check = ctx.inbox.get("decision_check")
    if check is None:
        raise ToolProblem("No decision is being made now")
    decision = Decision(id=new_id("dec"), run_number=ctx.inbox["run_number"], **args.model_dump())
    problems = check(decision)
    ctx.inbox["decision"] = decision.model_copy(update={"problems": problems})
    return {"accepted": not problems, "problems": problems}


class NewSentence(Arguments):
    text: str = Field(min_length=2, max_length=900)
    kind: Literal["fact", "judgement"]
    fact_ids: list[str] = Field(default_factory=list)
    ratio_ids: list[str] = Field(default_factory=list)
    conflict_ids: list[str] = Field(default_factory=list)
    cells: dict[str, str] = Field(default_factory=dict, max_length=6, description="Only if the section has columns: the other cells of this row, by the name of their column. Each in a few words")


class CreateChart(Arguments):
    words: str = Field(min_length=10, max_length=240, description="What the chart shows, in one sentence without any figure")


@tool("create_chart", "Adds the second chart, results over time, if it helps the reader. Code finds the figures and draws it. It refuses if there are fewer than two that can be compared. Call it before submit_section.", CreateChart)
def create_chart(ctx: "Context", agent: str, args: CreateChart) -> dict[str, Any]:
    from ..rules.results import history_lines

    if (ctx.inbox.get("format") or {}).get("key") != "results_over_time":
        raise ToolProblem("Only the section Results over time can have this chart")
    if re.search(r"\d", args.words):
        raise ToolProblem("Leave every figure out. Code adds them to the chart")
    facts = [fact for fact in ctx.store.facts(ctx.case_id)]
    table = history_lines(facts, {page: source[0] for page, source in page_sources(ctx).items()}, ctx.case)
    if table is None or not table.charted():
        raise ToolProblem("There are fewer than two full years of revenue or profit in one currency, so there is nothing to compare. Explain the figures in words")
    ctx.inbox["chart"] = args.words
    return {"accepted": True}


class SubmitSection(Arguments):
    key: SectionKey
    sentences: list[NewSentence] = Field(default_factory=list, max_length=60)
    actions: list[Action] = Field(default_factory=list, max_length=20)


_RECORD_ID = r"(?:(?:fact|find|conf|ratio|page|doc|gap|claim|sent)_[0-9a-f]{6,}|(?:facts?|findings?|conflicts?|ratios?|pages?|gaps?|claims?) (?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{12})"


def _without_ids(text: str) -> str:
    """Record IDs belong in the citation, not in the words a reader sees."""
    text = re.sub(rf"\s*[(\[][^()\[\]]*{_RECORD_ID}[^()\[\]]*[)\]]", "", text)
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(rf"\s*\b(?:(?:fact|finding|conflict|ratio) )?{_RECORD_ID}\b", "", text)).strip()


_VAGUE = re.compile(r"\b(monitor|watch|keep an eye|follow)\b[^.]{0,30}\b(closely|carefully|situation|developments?)\b", re.I)


def _cells(rules: dict[str, Any], sentence: NewSentence, ids: dict[str, list[str]]) -> tuple[dict[str, str], str | None]:
    """The other cells of a row, and what is wrong with them. A row is never lost for a cell: what is missing shows a dash."""
    if not rules.get("columns"):
        return {}, None
    names = [name for name in rules["columns"] if name != rules.get("words")]
    given = {name: _without_ids(" ".join(str(sentence.cells.get(name, "")).split()))[:240] for name in names}
    choices = rules.get("choices", {})
    wrong = None
    if missing := [name for name in names if not given[name]]:
        wrong = f"fill in the cells {', '.join(missing)}"
    elif bad := next((name for name in names if name in choices and given[name] not in choices[name]), None):
        wrong = f"{bad} has to be one of: {', '.join(choices[bad])}"
    elif rules.get("table") == "checks" and len(ids["ratio"]) != 1:
        wrong = "a row is about exactly one ratio, so cite one ratio_id"
    elif re.search(r"\d", " ".join(value for name, value in given.items() if name not in ("Date", "When"))) and not any(ids.values()):
        wrong = "a cell has a figure, so the row needs an ID"
    return {name: value if name not in choices or value in choices[name] else "–" for name, value in ((name, given[name] or "–") for name in names)}, wrong


def _too_many(rules: dict[str, Any], sentences: list[Sentence]) -> tuple[str, list[Sentence]] | None:
    """More points than the section may have. What has to appear doesn't count, and the first points are kept: they are the most important ones."""
    needed = lambda sentence: bool({*sentence.fact_ids, *sentence.ratio_ids, *sentence.conflict_ids} & rules["needed"])  # noqa: E731
    most = rules["most"] + (1 if rules["key"] == "decision_summary" else 0)  # Its one line isn't a point
    free = [sentence for sentence in sentences if not needed(sentence)]
    if len(free) <= most:
        return None
    cut = {sentence.id for sentence in free[most:]}
    return f"This section takes at most {most} points, and has {len(free)}. Keep the most important ones", [sentence for sentence in sentences if sentence.id not in cut]


@tool("submit_section", "Submits one report section. Every factual sentence needs a real fact, ratio or conflict ID. Unknown IDs are refused.", SubmitSection)
def submit_section(ctx: "Context", agent: str, args: SubmitSection) -> dict[str, Any]:
    report = ctx.store.report(ctx.case_id)
    if report is None or report.state != "writing":
        raise ToolProblem("No report is being written now")
    ratios = ctx.store.ratios(ctx.case_id)
    codes: dict[str, str] = {ratio.code: ratio.id for ratio in reversed(ratios) if ratio.case_name == "base" and ratio.variant == "main"}
    known = {"fact": {fact.id for fact in ctx.store.facts(ctx.case_id)}, "ratio": {ratio.id for ratio in ratios}, "conflict": {conflict.id for conflict in ctx.store.conflicts(ctx.case_id)}}
    findings = {finding.id for finding in ctx.store.findings(ctx.case_id)} | {question.id for question in ctx.store.questions(ctx.case_id)}
    problems, sentences, rules = [], [], ctx.inbox.get("format") or {}
    if rules and rules["key"] != args.key:
        raise ToolProblem(f"You write the section {rules['key']}")
    no_loan = ctx.case.goal == "lender" and not about_a_loan(ctx.case, ctx.store.documents(ctx.case_id))
    first = not ctx.inbox.get("section_tries", {}).get(args.key)
    for number, sentence in enumerate(args.sentences, 1):
        ids = {"fact": sentence.fact_ids, "ratio": [codes.get(name, name) for name in sentence.ratio_ids], "conflict": sentence.conflict_ids}
        if unknown := [name for kind, names in ids.items() for name in names if name not in known[kind]]:
            problems.append(f"Sentence {number} uses unknown IDs: {', '.join(unknown)}")
        elif sentence.kind == "fact" and not any(ids.values()):
            problems.append(f"Sentence {number} is a fact without an ID. Cite its source, or mark it as a judgement")
        elif no_loan and _ABOUT_ONE_LOAN.search(sentence.text):
            problems.append(f"Sentence {number} is about a loan, but nobody asked for one. Write about the borrower only, or leave it out")
        elif sentence.kind == "judgement" and re.search(r"\d", sentence.text) and not any(ids.values()):
            problems.append(f"Sentence {number} has a figure, so it needs an ID")
        elif sentence.kind == "judgement" and not any(ids.values()) and bare_claim(sentence.text):
            problems.append(f"Sentence {number} states a fact, so it can't be a judgement: \"{sentence.text[:80]}\". Cite its source and set kind to fact, or leave it out")
        elif args.key == "conditions" and sentence.cells and (_VAGUE.search(sentence.text) or not is_condition(sentence.text)):
            problems.append(f"Sentence {number} isn't a condition. Say what the borrower or owner has to do or keep to, so that somebody can check it")
        elif rules and (stray := [name for name in ids["fact"] if name not in rules["allowed"] | rules["needed"]]):
            problems.append(f"Sentence {number} uses facts that don't belong in this section: {', '.join(stray)}. They stand in the appendix")
        else:
            cells, wrong = _cells(rules, sentence, ids)
            if wrong:
                problems.append(f"Sentence {number}: {wrong}")
                if first:
                    continue
            kind = "fact" if sentence.kind == "judgement" and any(ids.values()) and bare_claim(sentence.text) else sentence.kind  # It is checked against its source like any other fact
            sentences.append(Sentence(id=new_id("sent"), text=_without_ids(sentence.text), kind=kind, fact_ids=ids["fact"], ratio_ids=ids["ratio"], conflict_ids=ids["conflict"], cells=cells))
    if rules and (trouble := _too_many(rules, sentences)):
        problems.append(trouble[0])
        sentences = trouble[1]
    if rules.get("key") == "decision_summary" and not rules.get("rewrite") and first:
        parts = [sentence.cells.get("Part") for sentence in sentences]
        if parts.count("One line") != 1 or parts.count("Reason") != 3 or "Main risk" not in parts:
            problems.append("Our view needs one row with Part One line, three with Part Reason, one with Main risk and one with What would change it")
    if first and rules.get("peers") and not rules.get("rewrite"):
        told = [sentence.cells.get("Company", "") for sentence in sentences]
        if without := [name for name in rules["peers"] if not any(same_company(name, company) for company in told if company)]:
            problems.append(f"Add a row that says why it is fair to compare with: {', '.join(without)}")
    actions = []
    for action in args.actions:
        if action.finding_id not in findings:
            problems.append(f"The action '{action.what[:40]}' names an unknown finding or question")
        elif no_loan and _ABOUT_ONE_LOAN.search(action.what):
            problems.append(f"The action '{action.what[:40]}' is about a loan, but nobody asked for one")
        elif _VAGUE.search(action.what):
            problems.append(f"'{action.what[:60]}' isn't an action. Name what to do")
        else:
            actions.append(action)
    # The first try goes back with its problems. After that the sentences that pass are kept, and the others are never stored.
    tried = ctx.inbox.setdefault("section_tries", {})
    tried[args.key] = tried.get(args.key, 0) + 1
    if problems and (tried[args.key] == 1 or not (sentences or actions)):
        raise ToolProblem("; ".join(problems[:8]) + ". Correct these and submit the whole section again")
    if not sentences and not actions:
        raise ToolProblem("The section is empty")
    if args.key == "actions":
        sentences = [sentence for sentence in sentences if sentence.kind == "judgement"][:2] if actions else sentences  # The table of actions is the section
    elif sentences:
        actions = []  # Actions belong in their own section
    if args.key == "results_over_time" and (words := ctx.inbox.pop("chart", None)):
        sentences.append(Sentence(id=new_id("sent"), text=words, kind="judgement", cells={"chart": "results"}))
    ctx.store.save_section(ctx.case_id, report.id, Section(key=args.key, sentences=sentences, actions=actions))
    return {"accepted": args.key, **({"left_out": problems[:8]} if problems else {})}


class MarkCitation(Arguments):
    sentence_id: str
    result: Literal["supported", "partly_supported", "unsupported"]
    reason: clipped(500) = Field(min_length=3, max_length=500)


@tool("mark_citation", "Marks whether the cited passages support a sentence, with a reason.", MarkCitation)
def mark_citation(ctx: "Context", agent: str, args: MarkCitation) -> dict[str, Any]:
    if (mine := ctx.inbox.get("sentence_id")) and args.sentence_id != mine:
        raise ToolProblem(f"You are checking {mine}. Mark that one")
    ctx.store.update_sentence(ctx.case_id, args.sentence_id, citation_result=args.result, citation_reason=args.reason)
    return {"status": args.result}
