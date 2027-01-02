"""Exact figures with their sources, and the periods they belong to (Finance Reference A2.1).

Everything is Decimal in whole currency units. Each result remembers the facts it came from, whether any part was an
estimate, and any notes, so a ratio can always show its inputs.
"""
from __future__ import annotations

import re
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable

from ..schemas import Fact
from ..settings import config, figure_names

SCALES = {"one": Decimal(1), "thousand": Decimal(1000), "million": Decimal(1000000), "billion": Decimal(1000000000)}
TIER_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3}
HUNDRED = Decimal(100)


def D(value: object) -> Decimal:
    """Decimal from text, int or Decimal. A float is a programming error and is refused."""
    if isinstance(value, float):
        raise TypeError("floating point is not allowed for financial values")
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _merge(first: Iterable[str], second: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*first, *second]))


@dataclass(frozen=True)
class Fig:
    value: Decimal
    facts: tuple[str, ...] = ()
    estimate: bool = False
    notes: tuple[str, ...] = ()

    def _with(self, other: "Fig | Decimal | int", value: Decimal) -> "Fig":
        if not isinstance(other, Fig):
            return replace(self, value=value)
        return Fig(value, _merge(self.facts, other.facts), self.estimate or other.estimate, _merge(self.notes, other.notes))

    def __add__(self, other: "Fig | Decimal | int") -> "Fig":
        return self._with(other, self.value + amount(other))

    def __sub__(self, other: "Fig | Decimal | int") -> "Fig":
        return self._with(other, self.value - amount(other))

    def __mul__(self, other: "Fig | Decimal | int") -> "Fig":
        return self._with(other, self.value * amount(other))

    def __truediv__(self, other: "Fig | Decimal | int") -> "Fig":
        return self._with(other, self.value / amount(other))

    def noted(self, *notes: str, estimate: bool = False) -> "Fig":
        return replace(self, notes=_merge(self.notes, notes), estimate=self.estimate or estimate)


def amount(value: "Fig | Decimal | int") -> Decimal:
    return value.value if isinstance(value, Fig) else D(value)


def lowest(first: Fig, second: Fig) -> Fig:
    return first if first.value <= second.value else second


def plus(*parts: Fig | None) -> Fig | None:
    """Adds the parts that exist. None if there are none."""
    known = [part for part in parts if part is not None]
    if not known:
        return None
    total = known[0]
    for part in known[1:]:
        total = total + part
    return total


@dataclass
class Figures:
    """All figures for one period, in one currency."""
    label: str = "latest"
    values: dict[str, Fig] = field(default_factory=dict)
    currency: str | None = None
    period_end: date | None = None
    balance_date: date | None = None  # Later than period_end if the last 12 months end after the financial year
    inside: frozenset[str] = frozenset()  # Debt that the borrowings line holds already, such as convertible_bonds. Never added to it again

    @classmethod
    def of(cls, values: dict[str, str], scale: str = "one", label: str = "latest", **rest: object) -> "Figures":
        """For tests and simple callers. Money is scaled; shares of something, prices and counts are not."""
        kinds = figure_names()
        money = {"flow", "balance"}
        return cls(label, {name: Fig(D(value) * (SCALES[scale] if kinds[name]["kind"] in money else 1), (f"fact_{name}",)) for name, value in values.items()}, **rest)

    def get(self, name: str) -> Fig | None:
        if name not in figure_names():
            raise KeyError(f"{name} is not a known figure name")
        return self.values.get(name)

    def first(self, *names: str) -> Fig | None:
        for name in names:
            if (found := self.get(name)) is not None:
                return found
        return None

    def __contains__(self, name: str) -> bool:
        return name in self.values


@dataclass
class History:
    """The latest period, earlier years (newest first), words, and the facts that were chosen."""
    current: Figures
    earlier: list[Figures] = field(default_factory=list)
    words: dict[str, tuple[str, str]] = field(default_factory=dict)  # item -> (text, fact ID)
    peers: dict[str, dict[str, Fig]] = field(default_factory=dict)
    rates: dict[tuple[str, str], Fig] = field(default_factory=dict)  # (currency, average or closing) -> units of the accounts' currency
    covenants: dict[str, list[tuple[date | None, date | None, Fig]]] = field(default_factory=dict)  # item -> (applies from, loan ends, limit)
    schedule: dict[int, Fig] = field(default_factory=dict)  # Principal due in year 2, 3… after the balance sheet date
    chosen: dict[tuple[str, str], str] = field(default_factory=dict)  # (item, period label) -> fact ID
    notes: list[str] = field(default_factory=list)
    spans: dict[str, tuple[date, date]] = field(default_factory=dict)  # item -> the first and last day that the figure used covers, if the source says so
    dates: dict[str, date] = field(default_factory=dict)  # item -> the date of the figure used in `current`
    price_currencies: dict[str, str | None] = field(default_factory=dict)  # A price or an amount per share -> its own currency. None: the source doesn't say
    closing: dict[str, list[tuple[date | None, Fig]]] = field(default_factory=dict)  # currency -> dated closing rates into the accounts' currency
    full_year: Figures | None = None  # The last full financial year, also when `current` holds the last 12 months
    part_now: Figures | None = None  # The newest part-year since then, and the same part of the year before
    part_before: Figures | None = None
    newer: Figures | None = None  # A balance sheet that is newer than the one behind the ratios. L8 and L9 are shown at its date too (A2.1)
    part_year_loss: Fig | None = None  # A loss without cash in the newest part-year, inside the last 12 months, that the full-year figures don't have
    closed_years: set[date] = field(default_factory=set)  # Year ends in which the authorities closed the business, if that has ended (A4.7)

    told: dict[str, tuple[str | None, date | None]] = field(default_factory=dict)  # fact ID -> its currency and its date

    @property
    def before(self) -> Figures | None:
        return self.earlier[0] if self.earlier else None

    def borrowings_hold(self, kinds: Iterable[str]) -> None:
        """Marks, for every date, which debt the borrowings line holds already. A company's accounts are laid out the same way each year."""
        held = frozenset(f"{kind}_{when}" for kind in kinds for when in ("current", "noncurrent"))
        for figures in filter(None, (self.current, *self.earlier, self.full_year, self.part_now, self.part_before, self.newer)):
            figures.inside = held

    def leases_apart(self) -> None:
        """Takes lease liabilities out of a stated debt total if the lines of the balance sheet prove that they are inside it. They are counted on their own (A2.1).

        A live report on a company whose total was "bank borrowings and lease liabilities" showed a gross leverage of 3.08x instead of 2.81x.
        """
        for figures in {id(each): each for each in filter(None, (self.current, *self.earlier, self.full_year, self.part_now, self.part_before, self.newer))}.values():
            held = {"short": (figures.get("short_term_borrowings"), figures.get("lease_liabilities_due_12m")), "long": (figures.get("long_term_borrowings"), figures.get("lease_liabilities_noncurrent"))}
            whole = [amount for pair in held.values() for amount in pair]
            sides = (("short_term_debt", held["short"]), ("principal_due_12m", held["short"]), ("long_term_debt", held["long"]),
                     ("total_debt_reported", (whole[0] + whole[2], whole[1] + whole[3]) if all(whole) else (None, None)))
            for name, (loans, leases) in sides:
                stated = figures.get(name)
                if not (stated and loans and leases and leases.value > 0):
                    continue
                room = stated.value * config()["compare"]["debt_parts_tolerance"]
                if leases.value > room and abs(stated.value - loans.value - leases.value) <= room:
                    figures.values[name] = (stated - leases).noted("The company's own total holds lease liabilities. They are counted apart, so they are taken out here")

    def of_year(self, figures: Figures, earlier: list[Figures]) -> "History":
        """An earlier year by itself, for the comparison with this one. It keeps each figure's currency and the exchange rates: without them, Alibaba's dividend
        of US$0.13 was compared with earnings in RMB, and its dividend cover seemed to fall by 88%."""
        kinds = figure_names()
        found = {item: self.told.get(fig.facts[0], (None, None)) for item, fig in figures.values.items() if fig.facts}
        return History(figures, earlier, self.words, rates=self.rates, closing=self.closing, price_currencies={item: money for item, (money, _) in found.items() if kinds[item]["kind"] == "price"}, dates={item: day for item, (_, day) in found.items() if day})

    @property
    def full_years(self) -> list[Figures]:
        """Full financial years, newest first."""
        return [self.full_year or self.current, *self.earlier]

    def said(self, item: str) -> str:
        return self.words[item][0].strip().lower() if item in self.words else ""

    def said_yes(self, item: str) -> bool:
        return self.said(item).startswith(("yes", "true"))


_ANSWER = re.compile(r"\s*(yes|no|true|false)\b", re.I)
_COMPANY_NOISE = re.compile(r"\b(the|limited|ltd|holdings?|inc|incorporated|corp|corporation|company|co|group|plc|adr|ads)\b|[^\w\s]", re.I)


def company_words(name: str) -> set[str]:
    return set(_COMPANY_NOISE.sub(" ", name).casefold().split())


# Words beside a name that don't make it another company
_BESIDE_A_NAME = {"and", "its", "subsidiaries", "subsidiary", "consolidated", "hkex", "sehk", "hkse", "hk", "stock", "code", "nasdaq", "nyse", "together", "with", "adr", "ads"}


def same_company(first: str, second: str) -> bool:
    """One and the same legal entity. "Tencent Holdings Ltd (HKEX: 700)" is Tencent Holdings. "Tencent Music Entertainment" isn't, and a parent isn't its subsidiary either, however much of the name they share."""
    def words(name: str) -> set[str]:
        return {word for word in company_words(name) if word not in _BESIDE_A_NAME and not (word.isdigit() and len(word) <= 6)}

    one, two = words(first), words(second)
    if not one or not two:
        return first.strip().casefold() == second.strip().casefold()
    return one == two


def similar_company(first: str, second: str) -> bool:
    """One name holds the other. Only good enough to offer a choice of companies, never to use a figure."""
    one, two = company_words(first), company_words(second)
    return one <= two or two <= one if one and two else same_company(first, second)


def fact_amount(fact: Fact) -> Decimal | None:
    """The value in whole units. 24.01 percent becomes 0.2401."""
    if fact.value is None:
        return None
    value = D(fact.value) * SCALES[fact.scale]
    return value / HUNDRED if fact.unit == "percent" else value


WORKED_OUT = "Worked out by code, because the accounts print no such line"


def is_worked_out(fact: Fact) -> bool:
    return fact.saved_by == "code" and (fact.text_value or "").startswith(WORKED_OUT)


def one_row_of(fact: Fact, whole: Fact) -> bool:
    """True if this figure is only one of the rows that code added up for the other one: one write-off of 530, beside all three of 28,713."""
    if not whole.parts or fact.parts or fact.value is None or (fact.item, fact.period_start, fact.period_end, fact.scope, fact.company, fact.currency) != (whole.item, whole.period_start, whole.period_end, whole.scope, whole.company, whole.currency):
        return False
    return any(abs(D(part.value)) * SCALES[whole.scale] == abs(D(fact.value)) * SCALES[fact.scale] and (part.page_id, " ".join(part.quote.split())) == (fact.page_id, " ".join(fact.quote.split())) for part in whole.parts)


def leaves_out_rows(fact: Fact, whole: Fact) -> bool:
    """True if both were added up, and this one misses a row that the other one has. Depreciation of 719.8 without the 398.2 of property beside all three rows of 1,118.0."""
    if fact is whole or len(whole.parts) <= len(fact.parts) or not fact.parts or (fact.item, fact.period_start, fact.period_end, fact.scope, fact.company, fact.currency) != (whole.item, whole.period_start, whole.period_end, whole.scope, whole.company, whole.currency):
        return False
    rows, held = ([D(part.value) * SCALES[one.scale] for part in one.parts] for one in (whole, fact))
    return all(held.count(amount) <= rows.count(amount) for amount in held)


@dataclass(frozen=True)
class SourceInfo:
    tier: str
    published_on: date | None = None


def _is_year(fact: Fact) -> bool:
    return bool(fact.period_start and fact.period_end and 350 <= (fact.period_end - fact.period_start).days <= 380)


# When two facts tie on scope, tier and date, the more cautious one is used, so the result never depends on chance.
_LARGER_IS_CAUTIOUS = {"interest_expense", "interest_capitalised", "short_term_debt", "long_term_debt", "total_debt_reported", "short_term_borrowings", "long_term_borrowings", "finance_leases_current", "finance_leases_noncurrent",
                       "convertible_bonds_current", "convertible_bonds_noncurrent", "lease_liabilities", "lease_liabilities_due_12m", "lease_liabilities_noncurrent", "total_liabilities", "current_liabilities", "principal_due_12m",
                       "capital_spending", "cash_tax", "income_tax_expense", "guarantees_given", "loans_to_outside_parties", "unhedged_foreign_debt", "floating_rate_debt", "one_off_gains", "largest_customer_revenue", "largest_customer_share",
                       "interest_received", "one_off_gains_after_tax", "latest_quarter_one_off_gains", "debt_repayable_on_demand", "uninsured_deposits", "perpetual_securities", "prior_ranking_debt", "dividends_and_distributions", "dividends_paid", "fixed_commitments", "monthly_net_burn", "one_off_revenue",
                       "current_tax_charge", "related_party_sales", "owner_loans", "paid_into_associates", "lease_interest", "one_off_gains_in_operating_profit", "income_that_may_not_last", "pre_sale_deposits", "pre_sale_cash_included", "share_based_pay",
                       "debt_repaid_after_year_end", "fines_unpaid", "fines_last_12_months_and_open", "other_equity_payments", "other_equity_instruments"}


def _caution(fact: Fact) -> Decimal:
    value = fact_amount(fact) or Decimal(0)
    return -value if fact.item in _LARGER_IS_CAUTIOUS else value


def _own_label(fact: Fact) -> bool:
    """True if the quoted row is named after the figure: "Total equity | …" for total_equity, not "Shareholders' equity | …"."""
    return fact.item.replace("_", " ") in fact.quote[:120].casefold().replace("-", " ")


# The balance sheet line that a figure means, where the notes print a similar one. A live run took long-term borrowings from a note
# that still held the part due this year, and counted that part twice.
_RIGHT_ROW = {"long_term_borrowings": re.compile(r"exclud\w* (the )?current|non-?current|less:? (the )?current", re.I),
              "short_term_borrowings": re.compile(r"current (portion|part|maturit)", re.I)}


NET_INVESTING = re.compile(r"net cash[^|\n]*invest", re.I)


_PAYMENTS = re.compile(r"\b(purchases?|payments?|prepayments?|additions?|acquisitions?)\b[^\n|]{0,30}\b(of|for|to|on)\b", re.I)


def _measure(fact: Fact) -> int:
    """Capital spending is all cash paid, from the cash flow statement (A4.7): first what code added up there, then a payment row, then the company's own measure.

    Tencent's own measure leaves out what it pays for content. One run used that, and the next one only the payments for property.
    """
    return 0 if fact.item != "capital_spending" or fact.saved_by == "code" else 1 if _PAYMENTS.search(fact.quote) else 2


def _wrong_row(fact: Fact) -> bool:
    if fact.item == "capital_spending":
        return bool(NET_INVESTING.search(fact.quote))  # Sales and other investments are netted in it
    return fact.item in _RIGHT_ROW and not _RIGHT_ROW[fact.item].search(fact.quote)


def _rank(fact: Fact, sources: dict[str, SourceInfo], prefer: frozenset[str]) -> tuple:
    source = sources.get(fact.id, SourceInfo("D"))
    newest = -(source.published_on.toordinal() if source.published_on else 0)
    return (fact.id not in prefer, {"group": 0, "company": 1, "segment": 2}[fact.scope], _wrong_row(fact), TIER_ORDER[source.tier], _measure(fact), not fact.restated, fact.status not in (None, "checked"), newest, not _own_label(fact), _caution(fact), fact.id)


_FORWARD = re.compile(r"\b(forward|fwd|forecast\w*|estimate[ds]?|projected|prospective|consensus|ntm|next[- ](twelve|12|year)\w*|expected earnings|one-year ahead)\b|\b(20[2-9]\d|fy\s?\d\d)\s?[ef]\b|预测|預測|预期|預期|动态市盈率|動態市盈率", re.I)
_TRAILING = re.compile(r"\b(ttm|ltm|trailing|historical?|last (twelve|12) months|latest (twelve|12) months|past earnings)\b|静态|靜態|滚动|滾動|历史|歷史", re.I)


def is_trailing(*said: str | None) -> bool:
    return bool(_TRAILING.search(" ".join(text for text in said if text)))


_MULTIPLE = re.compile(r"\bp\s?/\s?e\b|\bpe\b|\bprice[- ]to[- ]|\bprice[- ]earnings|\bev\s?/\s?ebitda|\benterprise value|\bp\s?/\s?b\b|\bpb\b|市盈率|市净率|市淨率|企业价值|企業價值", re.I)
_FIGURE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+|(?=\s?(?:x\b|×|倍|times\b)))")
_THEN_FORWARD = re.compile(r"^\s?(?:x\b|×|倍|times\b)?\s?(?:,|on|of|based on|using)?\s?(?:its|the|their)?\s?(?:forward|expected|forecast|estimated|projected|consensus|(?:20[2-9]\d|fy\s?\d\d)\s?[ef])\s+(?:net )?(?:earnings|profits?|eps)\b", re.I)


def own_label(text: str, value: str | None) -> str | None:
    """The words that name this one multiple: from the figure before it up to itself. None if they don't name one.

    Data sites print "P/E 11.3x" right above "Fwd P/E 10.7x". Read as one text, the past ratio looked like a forecast, and a live run lost two good peers that way.
    """
    if not value:
        return None
    wanted, last = Decimal(value), 0
    for found in _FIGURE.finditer(text):
        label = text[last:found.start()]
        last = found.end()
        if Decimal(found[0].replace(",", "")) == wanted and _MULTIPLE.search(label):
            return label + (" forward" if _THEN_FORWARD.search(text[found.end(): found.end() + 60]) else "")
    return None


def forward_multiple(*said: str | None, value: str | None = None) -> bool:
    """Whether a multiple rests on forecast earnings. Such a one is never set against the company's past earnings (A4.4). value: the multiple itself, so that only its own label counts."""
    words = " ".join(own_label(text, value) or text for text in said if text)
    return bool(_FORWARD.search(words)) and not (_TRAILING.search(words) and not re.search(r"\bforward\b|\b20[2-9]\d\s?[ef]\b", words, re.I))


def peer_name(known: dict[str, dict[str, Fig]], company: str, item: str, value: Decimal) -> str:
    """One name for each peer. "Baidu (9888.HK)" and "Baidu (SEHK:9888)" are one company, and so are "Kuaishou" and "Kuaishou Technology" with the same ratio. Counted twice, a peer would move the median."""
    bare = lambda name: company_words(re.sub(r"\s*\([^)]*\)", "", name))  # noqa: E731
    mine = bare(company)
    for name, values in known.items():
        words = bare(name)
        if words and mine and (words == mine or ((words <= mine or mine <= words) and item in values and values[item].value == value)):
            return name
    return company


def build_history(facts: list[Fact], sources: dict[str, SourceInfo], company: str, *, allow_claims: bool = False, prefer: Iterable[str] = (), years: int = 4) -> History:
    """Picks one fact for each figure and period: group scope first, then the best tier, then the newest source."""
    kinds = figure_names()
    preferred = frozenset(prefer)
    request_items = {"new_loan_amount", "new_loan_rate", "new_loan_years", "collateral_value", "pre_money_valuation", "new_investment", "option_pool_new"}
    history = History(Figures())
    usable: list[Fact] = []
    left_out: list[Fact] = []
    for fact in facts:
        if fact.item not in kinds:
            continue
        tier = sources.get(fact.id, SourceInfo("D")).tier
        if fact.item.startswith("peer_"):
            if fact.item in ("peer_pe", "peer_ev_ebitda", "peer_price_to_book") and forward_multiple(fact.text_value, fact.quote, value=fact.value):
                history.notes.append(f"{fact.company}: a multiple of forecast earnings isn't used")
                continue
            if (value := fact_amount(fact)) is not None:
                history.peers.setdefault(peer_name(history.peers, fact.company, fact.item, value), {}).setdefault(fact.item, Fig(value, (fact.id,)))
            continue
        if not same_company(fact.company, company) or fact.scope == "segment":
            continue
        if fact.status == "disagrees" or (fact.basis != "actual" and fact.item not in _LOOKS_AHEAD and fact.item not in request_items):
            left_out.append(fact)  # A forecast never stands in for a real year
            continue
        if tier == "D" and not allow_claims and fact.item not in request_items:
            continue  # A claim to test, never proof (PRD section 6)
        if fact.item == "closed_by_authorities" and fact.period_end and tier in ("A", "B") and (fact.text_value or "").strip().lower().startswith("yes"):
            history.closed_years.add(fact.period_end)
        if fact.item.startswith("waived_limit_"):
            continue  # Read with their own words, see findings.waiver_is_settled
        if fact.value is None:
            earlier = history.words.get(fact.item)
            if earlier is None or (_ANSWER.match(fact.text_value or "") and not _ANSWER.match(earlier[0]) and kinds[fact.item]["text"].casefold().startswith("yes")):
                history.words[fact.item] = (fact.text_value or "", fact.id)  # A clear yes or no beats a sentence that gives none
        elif fact.item.startswith("covenant_"):
            history.covenants.setdefault(fact.item, []).append((fact.period_start, fact.period_end, Fig(fact_amount(fact), (fact.id,))))
        else:
            usable.append(fact)
    usable = [fact for fact in usable if not any(one_row_of(fact, whole) or leaves_out_rows(fact, whole) for whole in usable if whole.parts)]
    printed = {(fact.item, fact.period_start, fact.period_end) for fact in usable if not is_worked_out(fact)}
    usable = [fact for fact in usable if not is_worked_out(fact) or (fact.item, fact.period_start, fact.period_end) not in printed]  # The company's own figure always comes first
    usable.sort(key=lambda fact: _rank(fact, sources, preferred))
    yearly_debt = [fact for fact in usable if fact.item == "debt_due_by_year"]
    usable = [fact for fact in usable if fact.item != "debt_due_by_year"]

    # The currency most of the accounts are in. Convenience translations into another currency are left out.
    counted = Counter(fact.currency for fact in usable if fact.currency and kinds[fact.item]["kind"] in ("flow", "balance"))
    currency = min(counted, key=lambda name: (-counted[name], name)) if counted else None  # A tie never depends on which fact was saved first
    rates = history.rates = _rates(usable, currency)

    def choose(item: str, matches: list[Fact], label: str) -> Fig | None:
        if item == "one_off_losses_no_cash" and len(matches) > 1:
            return _each_loss_once(matches, lambda fact: choose(item, [fact], label))
        same = [fact for fact in matches if fact.currency in (None, currency) or kinds[item]["kind"] not in ("flow", "balance")]
        for fact in same or matches:
            value, notes = fact_amount(fact), []
            if is_worked_out(fact):
                notes.append(f"{item.replace('_', ' ').capitalize()} isn't printed, so code worked it out from the profit before tax")
            if item in _ONE_OFF_LOSSES:
                value = abs(value)  # A loss can be saved with a minus or in brackets. It is a loss either way
            if fact not in same:
                rate = rates.get((fact.currency, "average" if kinds[item]["kind"] == "flow" else "closing"))
                if rate is None:
                    history.notes.append(f"{item} is in {fact.currency} and no exchange rate was found, so it isn't used")
                    continue
                value = value * rate.value
                notes.append(f"{item} converted from {fact.currency} at {rate.value.normalize():f}")
            if fact.scope == "company":
                notes.append(f"{item} is for the company alone, not the group")
            if sources.get(fact.id, SourceInfo("D")).tier == "D":
                notes.append(f"{item} is the company's own claim (Tier D)")
            if item == "depreciation_amortisation" and "covers intangible assets only" in (fact.text_value or ""):
                notes.append(f"Amortisation for the part-year to {fact.period_end} covers intangible assets only, without land use rights")
            history.chosen[(item, label)] = fact.id
            return Fig(value, (fact.id,), False, tuple(notes))
        return None

    ends = _year_ends(usable, kinds)
    dated = {"flow", "balance", "count"}
    for index, end in enumerate(ends[:years]):
        label = f"year to {end}"
        values: dict[str, Fig] = {}
        for item in {fact.item for fact in usable}:
            if kinds[item]["kind"] == "flow":
                matches = [fact for fact in usable if fact.item == item and fact.period_end and abs(fact.period_end - end) <= timedelta(days=3) and (_is_year(fact) or fact.period_start is None)]
            else:
                matches = [fact for fact in usable if fact.item == item and fact.period_end and abs(fact.period_end - end) <= timedelta(days=3)]
            if matches and (found := choose(item, matches, label)):
                values[item] = found
        figures = Figures(label, values, currency, end)
        if index == 0:
            history.current = figures
        else:
            history.earlier.append(figures)

    # Undated items (a price, a rate, a loan request) and anything only known at another date, newest first.
    history.current.currency = currency
    start = ends[0] if ends else None
    for item in dict.fromkeys(fact.item for fact in usable):
        if item in history.current.values:
            continue
        kind = kinds[item]["kind"]
        if item in _LOOKS_AHEAD and start:
            # Due or planned in the year after the accounts. The closest date to that year wins, not the furthest one.
            matches = [fact for fact in usable if fact.item == item and (fact.period_end is None or start <= fact.period_end <= start + timedelta(days=372))]
            if matches and (found := choose(item, matches, "next 12 months")):
                history.current.values[item] = found
            continue
        matches = [fact for fact in usable if fact.item == item and (fact.period_end is None or start is None or fact.period_end >= start or kind not in dated)]
        if kind == "balance" and start and item not in _ANY_DATE:
            matches = [fact for fact in matches if fact.period_end is None]  # Never mix two balance sheet dates
        if kind == "flow":  # Never mix a half-year or a quarter into a full-year ratio
            matches = [fact for fact in matches if item in _ANY_LENGTH or fact.period_start is None or _is_year(fact)]
        matches.sort(key=lambda fact: -(fact.period_end.toordinal() if fact.period_end else 0))
        if matches and (found := choose(item, matches, "latest")):
            other = matches[0].period_end
            history.current.values[item] = found.noted(f"{item} is dated {other}") if other and start and (kind in dated or kind == "rate") and other != start else found
    for figures in (history.current, *history.earlier):
        for item in _ONE_OFF_LOSSES:
            if (lost := figures.values.get(item)) and lost.value > 0 and figures.period_end and lost.facts:
                span = next(((fact.period_start, fact.period_end) for fact in usable if fact.id == lost.facts[0]), (None, None))
                if all(span) and _sits_below(usable, choose, span, lost):
                    del figures.values[item]
                    if figures is history.current:
                        history.notes.append(f"A loss of {(lost.value / 10**6).quantize(Decimal('0.1')):,f} million ({item.replace('_', ' ')}) stands below operating profit, so it isn't added back to EBITDA")
    history.full_year = Figures(history.current.label, dict(history.current.values), currency, history.current.period_end)
    _part_year_results(history, usable, choose, start)
    _last_twelve_months(history, usable, kinds, choose, start)
    _newer_balance(history, usable, kinds, choose)
    _debt_schedule(history, yearly_debt, currency, history.current.balance_date or start)  # Counted from the debt that the tests use
    _latest_quarter(history, usable, choose)
    _quarter_sales(history, usable, choose)
    _runway_figures(history, usable, choose)
    _one_off_share(history, usable, choose)
    _newest_round(history, usable, choose)
    _newest_at_a_date(history, usable, choose)
    _part_years(history, usable)
    _intangibles_once(history, usable)
    ends_of = {fact.id: fact.period_end for fact in usable}
    used_date = history.current.balance_date or history.current.period_end
    for item in ("funds_raised_after_year_end", "funds_raised_as_shares", "debt_repaid_after_year_end"):
        held = history.current.values.get(item)
        if held and held.facts and used_date and (day := ends_of.get(held.facts[0])) and day <= used_date:
            del history.current.values[item]
            history.notes.append(f"{item.replace('_', ' ')} is dated {day}, so the balance sheet of {used_date} already has it")
    currencies = {fact.id: code(fact.currency) for fact in usable}
    used = {(fact.item, fact.period_end) for fact in usable}
    for fact in left_out:  # Only if nothing else stands in its place. Otherwise the right figure was used and there is nothing to tell
        if (fact.item, fact.period_end) not in used:
            used.add((fact.item, fact.period_end))
            history.notes.append(f"{fact.item.replace('_', ' ')}{f' for {fact.period_end}' if fact.period_end else ''} isn't used: " + ("it is a forecast, not a result" if fact.basis != "actual" else (fact.check or "it doesn't agree with the accounts")[:1].lower() + (fact.check or "it doesn't agree with the accounts")[1:]))
    history.price_currencies = {item: currencies.get(fig.facts[0]) for item, fig in history.current.values.items() if kinds[item]["kind"] == "price" and fig.facts}
    history.told = {fact.id: (currencies[fact.id], fact.period_end) for fact in usable}
    history.closing = _closing_rates(usable, currency)
    whole = {fact.id: (fact.period_start, fact.period_end) for fact in usable if fact.period_start and fact.period_end}
    history.spans = {item: whole[fig.facts[0]] for item, fig in history.current.values.items() if fig.facts and fig.facts[0] in whole}
    history.dates = {item: ends_of[fig.facts[0]] for item, fig in history.current.values.items() if fig.facts and ends_of.get(fig.facts[0])}
    return history


# Regulatory ratios and the figures behind them stand at one date, so the newest one counts, not the one in the last full-year accounts.
# In a live run on ICBC the table showed December 2025 although September 2026 was stored.
_NEWEST = (("cet1_ratio",), ("cet1_capital",), ("cet1_requirement",), ("cet1_minimum",), ("capital_buffers",), ("lcr",), ("nsfr",), ("liquidity_maintenance_ratio",), ("core_funding_ratio",), ("bad_loan_ratio",), ("bad_loans", "total_loans"), ("solvency_ratio",),
           ("solvency_capital_base", "solvency_prescribed_capital"), ("bonds_at_cost_book_value", "bonds_at_cost_fair_value"))


def percent(value: Decimal) -> str:
    return f"{(value * HUNDRED).normalize():f}%"


def _newest_at_a_date(history: History, usable: list[Fact], choose) -> None:
    values, ends = history.current.values, {fact.id: fact.period_end for fact in usable}
    for items in _NEWEST:
        held = [{fact.period_end for fact in usable if fact.item == item and fact.period_end} for item in items]
        if not (shared := set.intersection(*held)):
            continue
        newest = max(shared)
        for item in items:
            old = values.get(item)
            old_date = ends.get(old.facts[0]) if old and old.facts else None
            if old_date and old_date >= newest and len(items) == 1:
                continue
            found = choose(item, [fact for fact in usable if fact.item == item and fact.period_end == newest], "newest")
            if found:
                earlier = f". It was {percent(old.value)} at {old_date}" if old and old_date and old_date < newest and old.value < 10 else ""
                values[item] = found.noted(f"At {newest}{earlier}") if len(items) == 1 else found
    # The stated ratio is used first, unless the parts it is made of are newer.
    stated, parts = values.get("bad_loan_ratio"), values.get("bad_loans")
    if stated and parts and stated.facts and parts.facts and "total_loans" in values and (ends.get(parts.facts[0]) or date.min) > (ends.get(stated.facts[0]) or date.min):
        del values["bad_loan_ratio"]


def _part_years(history: History, usable: list[Fact]) -> None:
    """A ratio over a period is compared for full years. A newer part-year figure is shown beside it."""
    for item in ("cost_to_income", "return_on_equity"):
        held = history.current.values.get(item)
        used = next((fact for fact in usable if held and held.facts and fact.id == held.facts[0]), None)
        newer = [fact for fact in usable if fact.item == item and used and used.period_end and fact.period_end and fact.period_end > used.period_end and not _is_year(fact)]
        if newer:
            latest = max(newer, key=lambda fact: fact.period_end)
            history.current.values[item] = held.noted(f"For the year to {used.period_end}. It was {percent(fact_amount(latest))} for the part-year to {latest.period_end}, which isn't compared with a full year")


# Facts about an offer, a loan or a line, not balance sheet lines. A later date is fine, and is noted.
_ANY_DATE = {"deposits", "uninsured_deposits", "undrawn_committed_lines", "undrawn_lines_unconfirmed", "funds_raised_after_year_end", "new_loan_amount", "collateral_value", "prior_ranking_debt", "pre_money_valuation", "new_investment", "fixed_commitments",
             "unrealised_bond_losses", "cet1_capital_raised_after", "cash_balance", "client_money", "customer_prepayments",
             "funds_raised_as_shares", "debt_repaid_after_year_end", "fines_unpaid", "fines_last_12_months_and_open", "undrawn_owner_loan", "renewed_loan_amount"}
# Dated in the year after the accounts, so they never say which year the accounts are for.
_LOOKS_AHEAD = {"capex_next_12m", "principal_due_12m", "debt_due_by_year"}  # Dated in the future, and still no forecast
# A bank's latest quarter, which is never part of a full year's figures.
_QUARTER = {"latest_quarter_profit", "latest_quarter_one_off_gains", "quarter_revenue", "quarter_revenue_prior_year"}


def _year_ends(usable: list[Fact], kinds: dict) -> list[date]:
    """Financial year ends, newest first. The newest is one with at least half as many figures as the best-covered year,
    so one stray figure can't replace a full set of accounts."""
    held: dict[date, set[str]] = {}
    for fact in usable:
        if fact.item not in _LOOKS_AHEAD and kinds[fact.item]["kind"] == "flow" and _is_year(fact):
            held.setdefault(fact.period_end, set()).add(fact.item)
    if not held:
        for fact in usable:
            if fact.item not in _LOOKS_AHEAD and kinds[fact.item]["kind"] == "balance" and fact.period_end:
                held.setdefault(fact.period_end, set()).add(fact.item)
    for fact in usable:
        if kinds[fact.item]["kind"] == "balance" and fact.period_end in held:
            held[fact.period_end].add(fact.item)
    if not held:
        return []
    enough = max(len(items) for items in held.values()) / 2
    newest = max(end for end, items in held.items() if len(items) >= enough)
    return sorted((end for end in held if end <= newest), reverse=True)


# These are defined over their own period, so a full year isn't needed.
_ANY_LENGTH = {"monthly_net_burn", "net_burn_period", "new_recurring_revenue_period", "bank_receipts_6m", "bank_payments_6m", "bank_statement_tax_paid", "monthly_revenue_per_customer",
               "sales_marketing_spend", "capex_next_12m", "dividends_and_distributions", *_QUARTER}
_CORE_FLOWS = ("revenue", "operating_profit", "depreciation_amortisation", "adjusted_ebitda", "interest_expense", "net_profit", "operating_cash_flow", "capital_spending", "income_tax_expense")  # Not cash_tax: a half-year's shortened cash flow statement rarely has that line
_SAME_DEBT = {"short_term_debt": "short_term_borrowings", "short_term_borrowings": "short_term_debt", "long_term_debt": "long_term_borrowings", "long_term_borrowings": "long_term_debt"}
_IMPAIRMENTS = ("impairment_losses", "impairment_of_intangibles")
_ONE_OFF_LOSSES = ("one_off_losses_no_cash", *_IMPAIRMENTS)  # Losses that are added back to EBITDA
_ONE_DATE = ("cash_unrestricted", "short_term_debt", "short_term_borrowings", "long_term_debt", "long_term_borrowings", "total_equity", "total_assets")


def _month_days(year: int, month: int) -> int:
    return monthrange(year, month)[1]


def _wont_repeat(usable: list[Fact], loss: Fig) -> bool:
    return all(_WONT_REPEAT.search(f"{fact.quote} {fact.text_value or ''}") for fact in usable if fact.id in loss.facts)


def _part_year_results(history: History, usable: list[Fact], choose, year_end: date | None) -> None:
    """Results published for part of the year since the last accounts, beside the same part of the year before (A2.2)."""
    parts = [fact for fact in usable if year_end and fact.item in _CORE_FLOWS and fact.period_start and fact.period_end and not _is_year(fact) and abs(fact.period_start - year_end) <= timedelta(days=3)]
    if not parts:
        return
    end = max(fact.period_end for fact in parts)
    history.part_now, history.part_before = Figures(f"part-year to {end}", {}, None, end), Figures("the same part of the year before", {}, None, end)
    for item in ("revenue", "operating_profit", "one_off_gains_in_operating_profit"):
        new = [fact for fact in usable if fact.item == item and fact.period_end == end and fact.period_start and abs(fact.period_start - year_end) <= timedelta(days=3)]
        old = [fact for fact in usable if fact.item == item and fact.period_start and fact.period_end and not _is_year(fact)
               and 350 <= (end - fact.period_end).days <= 380 and abs((end - year_end) - (fact.period_end - fact.period_start)).days <= 4]
        for figures, matches in ((history.part_now, new), (history.part_before, old)):
            if matches and (found := choose(item, matches, figures.label)):
                figures.values[item] = found


def _quarter_sales(history: History, usable: list[Fact], choose) -> None:
    """S9: the latest quarter's sales, and those of the same quarter a year earlier. Never two quarters that don't match."""
    values, held = history.current.values, [fact for fact in usable if fact.item == "quarter_revenue" and fact.period_end]
    if not held:
        return
    end = max(fact.period_end for fact in held)
    before = [fact for fact in usable if fact.item in ("quarter_revenue", "quarter_revenue_prior_year") and fact.period_end and 350 <= (end - fact.period_end).days <= 380]
    now, old = choose("quarter_revenue", [fact for fact in held if fact.period_end == end], "latest quarter"), choose("quarter_revenue_prior_year", before, "same quarter last year") if before else None
    values.pop("quarter_revenue_prior_year", None)
    if now:
        values["quarter_revenue"] = now
    if old:
        values["quarter_revenue_prior_year"] = old


# A note of this kind belongs to one calculation. The next one writes its own
LEFT_OUT = re.compile(r"\(.+\), so the last (full year is|12 months to [\d-]+ are) used$")


def is_in_sector(text: str | None, sector: str) -> bool:
    rule = config()["sector_words"]
    words = text or ""
    found = re.search(rule[sector]["words"], words, re.I)
    return bool(found) and (not re.search(rule["serves_it"], words, re.I) or bool(re.search(rule[sector]["runs_it"], words, re.I)))


_WONT_REPEAT = re.compile(r"non-?recurring|one-?off|one-?time|won['’]?t (repeat|recur)|(not|isn['’]?t|aren['’]?t) (expected|likely) to (repeat|recur)|(no longer|never) (arise|recur|repeat)|exceptional|非(经常|經常)性|一次性", re.I)


def _each_loss_once(matches: list[Fact], choose) -> Fig | None:
    """Adds up different losses of one period. The same loss on two pages counts once, and so does a total beside its own parts."""
    label = lambda fact: re.sub(r"[\W\d_]+", " ", fact.quote.split("\n")[0]).casefold().strip()[:60]  # noqa: E731
    kept: list[tuple[Fact, Fig]] = []
    for fact in matches:
        found = choose(fact)
        if found is None or any(abs(found.value - other.value) <= Decimal("0.005") * other.value or label(fact) == label(one) and len(label(fact)) > 11 for one, other in kept):
            continue
        kept.append((fact, found))
    whole = next((found for _, found in kept if len(kept) > 2 and abs(sum(other.value for _, other in kept) - 2 * found.value) <= Decimal("0.005") * found.value), None)
    if whole or len(kept) < 2:
        return whole or (kept[0][1] if kept else None)
    return plus(*(found for _, found in kept)).noted(f"{len(kept)} different losses without cash are added up")


def _losses_in(history: History, usable: list[Fact], choose, item: str, begin: date, end: date, label: str) -> Fig | None:
    """The losses of one stretch of time. A half-year's loss counts inside nine months too, but two periods that overlap never count twice."""
    held = [fact for fact in usable if fact.item == item and fact.period_start and fact.period_end and begin - timedelta(days=3) <= fact.period_start and fact.period_end <= end + timedelta(days=3)]
    taken: list[tuple[date, date]] = []
    total: list[Fig] = []
    for span in sorted({(fact.period_start, fact.period_end) for fact in held}, key=lambda pair: (pair[0] - pair[1], pair[0])):
        if any(span[0] < last and first < span[1] for first, last in taken):
            continue
        if found := choose(item, [fact for fact in held if (fact.period_start, fact.period_end) == span], label):
            taken.append(span)
            if found.value > 0 and _sits_below(usable, choose, span, found):
                note = f"A loss of {(found.value / 10**6).quantize(Decimal('0.1')):,f} million ({item.replace('_', ' ')}, {span[0]} to {span[1]}) stands below operating profit, so it isn't added back to EBITDA"
                if note not in history.notes:
                    history.notes.append(note)
                continue
            total.append(found)
    return plus(*total)


def _sits_below(usable: list[Fact], choose, span: tuple[date, date], loss: Fig) -> bool:
    """True if costs about as large as the loss stand between operating profit and the profit before tax, apart from interest. Then operating profit never held it."""
    def at(item: str) -> Fig | None:
        found = [fact for fact in usable if fact.item == item and fact.period_start == span[0] and fact.period_end == span[1]]
        return choose(item, found, "check") if found else None

    operating, before_tax, interest = at("operating_profit"), at("pre_tax_profit"), at("interest_expense")
    if not (operating and before_tax and interest):
        return False
    return operating.value - before_tax.value - abs(interest.value) >= loss.value * Decimal("0.9")


_LOST = re.compile(r"impair|write-?\s?off|written[- ]?off", re.I)
_INTANGIBLE = re.compile(r"intangible|software|development (cost|expenditure)|trade ?mark|patent|licen[cs]e", re.I)
_OTHER_ASSET = re.compile(r"property|plant|equipment|right-of-use|goodwill|\bland\b|lease|building|construction|mining|vessel|aircraft|stores?\b", re.I)


def _holds_intangibles(fact: Fact) -> bool:
    """True if this figure already has the write-off of intangibles in it, or could have it because its row names no kind of asset."""
    if fact_amount(fact) == 0:
        return False
    rows = [f"{part.label} {part.quote}" for part in fact.parts] or fact.quote.split("\n")
    lost = [row for row in rows if _LOST.search(row)]
    if fact.item == "depreciation_amortisation":  # Such as "Amortisation/write-off of intangible assets"
        return any(_INTANGIBLE.search(row) or not _OTHER_ASSET.search(row) for row in lost)
    return any(_INTANGIBLE.search(row) for row in lost) or not any(_OTHER_ASSET.search(row) for row in rows)


def _intangibles_once(history: History, usable: list[Fact]) -> None:
    """Impairment of intangibles is never added back twice. If another figure already holds it, or may hold it, nothing is shown apart."""
    item, by_id = "impairment_of_intangibles", {fact.id: fact for fact in usable}
    for figures in {id(each): each for each in filter(None, (history.current, *history.earlier, history.full_year, history.part_now, history.part_before))}.values():
        held = figures.values.get(item)
        if held is None or held.value <= 0:
            continue
        inside = next((other for other in ("depreciation_amortisation", "impairment_losses", "one_off_losses_no_cash") if other in figures.values and any(_holds_intangibles(by_id[fact]) for fact in figures.values[other].facts if fact in by_id)), None)
        if inside:
            del figures.values[item]
            if figures is history.current:
                history.notes.append(f"Impairment of intangibles isn't shown apart, because {inside.replace('_', ' ')} already has it in it, or may have it")


def _last_twelve_months(history: History, usable: list[Fact], kinds: dict, choose, year_end: date | None) -> None:
    """Latest year + latest part-year - same part of last year (A2.1 #2). Used only if every main figure allows it."""
    if year_end is None:
        return
    parts = [fact for fact in usable if kinds[fact.item]["kind"] == "flow" and fact.period_start and fact.period_end and not _is_year(fact)
             and abs(fact.period_start - year_end) <= timedelta(days=3) and fact.item in _CORE_FLOWS]
    if not parts:
        return
    left_out, used = [], "the last full year is used"
    for end in sorted({fact.period_end for fact in parts}, reverse=True):  # The newest period that is complete: nine months, or else the half-year (A2.1)
        problem = _twelve_months_to(end, parts, history, usable, kinds, choose, year_end)
        if problem is None:
            used = f"the last 12 months to {end} are used"
            break
        left_out.append(problem)
    if history.current.balance_date is None and (later := [fact for fact in usable if fact.item in _ONE_OFF_LOSSES and fact.period_start and abs(fact.period_start - year_end) <= timedelta(days=3) and not _is_year(fact)]):
        history.notes.append(f"A loss without cash after the accounts ({', '.join(sorted({f'{fact.value} {fact.currency} {fact.scale}' for fact in later}))}, to {max(fact.period_end for fact in later)}) isn't in the ratios, because they are for the full year")
    history.notes += [f"{problem}, so {used}" for problem in left_out]  # Newer figures that the ratios leave out are always named


def _twelve_months_to(end: date, parts: list[Fact], history: History, usable: list[Fact], kinds: dict, choose, year_end: date) -> str | None:
    """Brings the figures to the 12 months that end on this day. Returns what is incomplete if it can't, and then changes nothing."""
    needed = [item for item in _CORE_FLOWS if item in history.current.values]
    updated: dict[str, Fig] = {}
    for item in needed:
        new = [fact for fact in parts if fact.item == item and fact.period_end == end]
        old = [fact for fact in usable if fact.item == item and fact.period_start and fact.period_end and not _is_year(fact)
               and 350 <= (end - fact.period_end).days <= 380 and abs((end - year_end) - (fact.period_end - fact.period_start)).days <= 4]
        if not new or not old:
            return f"Interim figures to {end} are incomplete ({item} is missing)"
        now_part, old_part = choose(item, new, "part-year"), choose(item, old, "part-year before")
        if now_part is None or old_part is None:
            return f"Interim figures to {end} are incomplete ({item} is in another currency)"
        updated[item] = history.current.values[item] + now_part - old_part
    if not needed:
        return "No figure of the last full year can be brought up to date"
    at_end = {fact.item for fact in usable if fact.period_end == end and kinds[fact.item]["kind"] == "balance"}
    if missing := [item for item in _ONE_DATE if item in history.current.values and not {item, _SAME_DEBT.get(item, item)} & at_end]:
        return f"The balance sheet of {end} is incomplete ({', '.join(missing)})"
    # The other flows follow where they can. One that can't keeps its full-year figure, and says so.
    for item, held in list(history.current.values.items()):
        whole_year = item == "dividends_and_distributions" and any(fact.id in held.facts and _is_year(fact) for fact in usable)  # A full year of dividends follows too. A single declared dividend doesn't
        if kinds[item]["kind"] != "flow" or item in updated or (item in _ANY_LENGTH and not whole_year):
            continue
        new = [fact for fact in usable if fact.item == item and fact.period_end == end and fact.period_start and abs(fact.period_start - year_end) <= timedelta(days=3)]
        old = [fact for fact in usable if fact.item == item and fact.period_start and fact.period_end and not _is_year(fact)
               and 350 <= (end - fact.period_end).days <= 380 and abs((end - year_end) - (fact.period_end - fact.period_start)).days <= 4]
        now_part, old_part = choose(item, new, "part-year") if new else None, choose(item, old, "part-year before") if old else None
        if item in _ONE_OFF_LOSSES:
            continue  # Below
        updated[item] = held + now_part - old_part if now_part and old_part else held.noted(f"{item} is for the last full year, not the last 12 months")
    # Losses without cash, by one rule: each loss once, and only what falls in these 12 months
    day_after = lambda day: day + timedelta(days=1)  # noqa: E731
    for item in _ONE_OFF_LOSSES:
        held = history.current.values.get(item)
        year_before = date(end.year - 1, end.month, min(end.day, 28)) + (timedelta(days=0) if end.day <= 28 else timedelta(days=min(end.day, _month_days(end.year - 1, end.month)) - 28))
        now_part = _losses_in(history, usable, choose, item, day_after(year_end), end, "part-year")
        old_part = _losses_in(history, usable, choose, item, day_after(year_end) - timedelta(days=366), year_before, "part-year before") if held else None
        if held:
            left = held
            if old_part:
                left = Fig(max(Decimal(0), held.value - old_part.value), _merge(held.facts, old_part.facts), held.estimate, held.notes).noted(f"The part of {item} that is older than 12 months is taken off")
            elif held.value:
                left = held.noted(f"{item} holds the loss of the last full year. No source shows how much of it is older than 12 months")
            updated[item] = left + now_part if now_part else left
        elif now_part and (item in _IMPAIRMENTS or _wont_repeat(usable, now_part)):
            updated[item] = now_part
        elif now_part:  # No source says that it won't repeat, so it is shown beside the ratios that decide
            history.part_year_loss = now_part
    history.current.values.update(updated)
    for item, other in _SAME_DEBT.items():
        if item not in at_end and other in at_end:
            history.current.values.pop(item, None)  # The year-end figure under the other name
    if "total_debt_reported" not in at_end:
        history.current.values.pop("total_debt_reported", None)  # Beside newer debt, the larger old total would win
    for item, held in list(history.current.values.items()):
        if kinds[item]["kind"] == "balance" and item not in at_end and item not in _LOOKS_AHEAD and any(fact.id in held.facts and fact.period_end == year_end for fact in usable):
            history.current.values[item] = held.noted(f"{item} is dated {year_end}, because no figure for {end} was found")
    history.current.label = f"last 12 months to {end}"
    history.current.balance_date = end
    for item in {fact.item for fact in usable if kinds[fact.item]["kind"] in ("balance", "count")}:
        matches = [fact for fact in usable if fact.item == item and fact.period_end == end]
        if matches and (found := choose(item, matches, history.current.label)):
            history.current.values[item] = found
    if "principal_due_12m" in history.current.values:  # A schedule from the year-end starts at another date than this balance sheet
        fresh = [fact for fact in usable if fact.item == "principal_due_12m" and fact.period_end and 350 <= (fact.period_end - end).days <= 380]
        if fresh and (found := choose("principal_due_12m", fresh, history.current.label)):
            history.current.values["principal_due_12m"] = found
        elif {"short_term_debt", "short_term_borrowings"} & at_end:
            del history.current.values["principal_due_12m"]
    return None


def _newer_balance(history: History, usable: list[Fact], kinds: dict, choose) -> None:
    """The newest balance sheet after the one that the ratios use, if it has what L8 or L9 needs."""
    used = history.current.balance_date or history.current.period_end
    if used is None:
        return
    for day in sorted({fact.period_end for fact in usable if kinds[fact.item]["kind"] == "balance" and fact.item not in _LOOKS_AHEAD and fact.item not in _ANY_DATE and fact.period_end and fact.period_end > used}, reverse=True):
        held = {fact.item for fact in usable if fact.period_end == day and kinds[fact.item]["kind"] == "balance"}
        debt = {"short_term_debt", "short_term_borrowings"} & held and {"long_term_debt", "long_term_borrowings"} & held
        if not ({"total_equity", "cash_unrestricted"} <= held and debt) and not {"total_assets", "total_liabilities"} <= held:
            continue
        figures = Figures(f"at {day}", {}, history.current.currency, day)
        for item in held:
            if found := choose(item, [fact for fact in usable if fact.item == item and fact.period_end == day], figures.label):
                figures.values[item] = found
        history.newer = figures
        return


def _debt_schedule(history: History, facts: list[Fact], currency: str | None, start: date | None) -> None:
    """Principal due in each later year, for T3 (A3.10). Facts are ranked already, so the first one for a year wins."""
    for fact in facts:
        if start is None or fact.period_end is None or fact.period_end <= start or fact.currency not in (None, currency):
            continue
        year = -(-(fact.period_end - start).days // 366)  # 1 to 366 days after the balance sheet date is year 1
        if year >= 2:
            history.schedule.setdefault(year, Fig(fact_amount(fact), (fact.id,)))


def _profit_of_the_newest_quarter(usable: list[Fact], choose) -> Fig | None:
    """Many banks print profit only since the start of the year. The newest quarter is then nine months less six months, or a half-year less a quarter."""
    since = [fact for fact in usable if fact.item == "net_profit" and fact.period_start and fact.period_end]
    if not since:
        return None
    end = max(fact.period_end for fact in since)
    now = [fact for fact in since if fact.period_end == end]
    before = [fact for fact in since if fact.period_start == now[0].period_start and 75 <= (end - fact.period_end).days <= 107]
    if (end - now[0].period_start).days <= 107:
        return choose("net_profit", now, "latest quarter")
    whole, part = choose("net_profit", now, "latest quarter"), choose("net_profit", before, "latest quarter, taken off") if before else None
    return (whole - part).noted(f"Profit of the quarter to {end}: the figure since the start of the year less the one a quarter earlier") if whole and part else None


def _latest_quarter(history: History, usable: list[Fact], choose) -> None:
    """A4.9: the change in a bank's deposits over its latest quarter, from two dated balances. Also keeps profit and gains on one quarter."""
    values = history.current.values
    ends = {fact.id: fact.period_end for fact in usable}
    profit, gains = values.get("latest_quarter_profit"), values.get("latest_quarter_one_off_gains")
    if profit and gains and ends.get(profit.facts[0]) != ends.get(gains.facts[0]):
        del values["latest_quarter_one_off_gains"]
    if "latest_quarter_profit" not in values and (derived := _profit_of_the_newest_quarter(usable, choose)):
        values["latest_quarter_profit"] = derived
    held = [fact for fact in usable if fact.item == "deposits" and fact.period_end]
    if not held or "deposits_change_quarter" in values:
        return
    end = max(fact.period_end for fact in held)
    latest = choose("deposits", [fact for fact in held if fact.period_end == end], "latest quarter")
    before = [fact for fact in usable if fact.item in ("deposits", "deposits_prior_quarter") and fact.period_end]
    for days, note in ((range(75, 107), None), (range(165, 200), "The change is over the latest half-year, because no quarterly figure was found")):
        matches = [fact for fact in before if (end - fact.period_end).days in days]
        if note is None and not matches:  # Named as the earlier quarter, but saved with the later quarter's date
            matches = [fact for fact in before if fact.item == "deposits_prior_quarter" and fact.period_end == end]
        old = choose("deposits_prior_quarter", matches, "one quarter earlier") if matches else None
        if latest and old and old.value > 0:
            change = (latest - old) / old
            values["deposits_change_quarter"] = change.noted(note) if note else change
            values["deposits"] = latest
            return


def _runway_figures(history: History, usable: list[Fact], choose) -> None:
    """A start-up's newest cash, with what comes off it at the same date, and the cash burned in the period that ends then (A5.2).

    A live run took off customers' prepaid money of June 2021 from the cash of December 2020, though the cash of June was stored too.
    """
    values = history.current.values
    held = [fact for fact in usable if fact.item in ("cash_balance", "cash_unrestricted") and fact.period_end]
    if not held or "cash_balance" not in {fact.item for fact in held}:
        return
    day = max(fact.period_end for fact in held)
    label = f"at {day}"
    cash = choose("cash_balance", sorted((fact for fact in held if fact.period_end == day), key=lambda fact: fact.item != "cash_balance"), label)
    if cash is None:
        return
    values["cash_balance"] = cash.noted(f"Cash is dated {day}")
    for item in ("cash_restricted", "client_money", "customer_prepayments"):
        dated = [fact for fact in usable if fact.item == item and fact.period_end]
        nearest = max((fact.period_end for fact in dated if fact.period_end <= day), default=None)
        if nearest and (found := choose(item, [fact for fact in dated if fact.period_end == nearest], label)):
            values[item] = found if nearest == day else found.noted(f"{item} is dated {nearest}")
    if "monthly_net_burn" in values or (day == (history.current.balance_date or history.current.period_end) and "operating_cash_flow" in values and "capital_spending" in values):  # With the whole cash flow for the year, that one counts
        return
    # The newest cash is later than the accounts, so the burn has to be too.
    # Of several periods that end that day, the longest with its capital spending. Without it a live run gave 58 months instead of 27
    bought_in = {(fact.period_start, fact.period_end) for fact in usable if fact.item == "capital_spending"}
    flows = [fact for fact in usable if fact.item == "operating_cash_flow" and fact.period_end == day and fact.period_start]
    for flow in sorted(flows, key=lambda fact: ((fact.period_start, day) not in bought_in, fact.period_start)):
        months = round((day - flow.period_start).days / Decimal("30.4375"))
        spent = [fact for fact in usable if fact.item == "capital_spending" and (fact.period_start, fact.period_end) == (flow.period_start, day)]
        used, bought = choose("operating_cash_flow", [flow], label), choose("capital_spending", spent, label) if spent else None
        if used and months:
            burn = (bought - used if bought else (used * -1).noted("Capital spending not found, so not included")) / months
            values["monthly_net_burn"] = burn.noted(f"Burn is for the {months} months to {day}")
            return
    values["cash_balance"] = values["cash_balance"].noted("The cash is newer than the burn, because no cash flow to that date was found")


def _one_off_share(history: History, usable: list[Fact], choose) -> None:
    """Revenue that won't last, against all revenue of the same period, for the newest period that has both (S7).

    A live run divided the COVID revenue of 2020 by the revenue of the 12 months to June 2021 and said 26.8%. In the newest half-year it was 94%.
    """
    spans = {(fact.period_start, fact.period_end) for fact in usable if fact.item == "revenue" and fact.period_start and fact.period_end}
    for part in sorted((fact for fact in usable if fact.item == "one_off_revenue" and (fact.period_start, fact.period_end) in spans), key=lambda fact: (fact.period_end, fact.period_end - fact.period_start), reverse=True):
        label = f"{part.period_start} to {part.period_end}"
        once = choose("one_off_revenue", [part], label)
        whole = choose("revenue", [fact for fact in usable if fact.item == "revenue" and (fact.period_start, fact.period_end) == (part.period_start, part.period_end)], label)
        if once and whole and whole.value > 0:
            history.current.values["one_off_share"] = (once / whole).noted(f"Both for {label}")
            return


def _newest_round(history: History, usable: list[Fact], choose) -> None:
    """The terms of the newest round. An earlier round's value can carry the date of the newest balance sheet: Prenetics' $850 million of June 2021 was added to the money of December."""
    for item in ("pre_money_valuation", "new_investment", "option_pool_new"):
        dated = [fact for fact in usable if fact.item == item and fact.period_end]
        if not dated:
            continue
        day = max(fact.period_end for fact in dated)
        newest = [fact for fact in dated if fact.period_end == day]
        if found := choose(item, sorted(newest, key=lambda fact: -fact_amount(fact)) if item == "new_investment" else newest, "this round"):
            amounts = {fact_amount(fact) for fact in newest}
            history.current.values[item] = found.noted(f"{item} is dated {day}", *(["The documents give more than one amount of new money. The largest is used, so the whole round can be larger"] if item == "new_investment" and len(amounts) > 1 else []))


_SAME_CURRENCY = {"CNY": "RMB", "CNH": "RMB", "¥": "RMB", "HK$": "HKD", "US$": "USD", "$": "USD"}


def code(currency: str | None) -> str | None:
    """One name for each currency. CNY and RMB are the same money."""
    name = (currency or "").strip().upper()
    return _SAME_CURRENCY.get(name, name) or None


def _closing_rates(facts: list[Fact], currency: str | None) -> dict[str, list[tuple[date | None, Fig]]]:
    """Every closing rate into the accounts' currency, with its date. A price needs the one closest to its own day."""
    found: dict[str, list[tuple[date | None, Fig]]] = {}
    for fact in facts:
        if fact.item == "fx_rate_closing":
            for (other, _), rate in _rates([fact], currency).items():
                found.setdefault(other, []).append((fact.period_end, rate))
    # EUR and RMB are both printed against HKD. Of the same day, they give EUR against RMB
    for fact in facts:
        if fact.item != "fx_rate_closing" or "/" not in (fact.text_value or "") or not (value := fact_amount(fact)) or value <= 0:
            continue
        base, quote = (code(part) for part in fact.text_value.split("/", 1))
        ours = next((pair for pair in found.get(quote, []) if pair[0] == fact.period_end), None) if quote != code(currency) and base != code(currency) else None
        if ours and not any(day == fact.period_end for day, _ in found.get(base, [])):
            found.setdefault(base, []).append((fact.period_end, Fig(value * ours[1].value, (fact.id, *ours[1].facts))))
    return found


def into_accounts(history: History, currency: str | None, day: date | None) -> Fig | None:
    """How much of the accounts' currency one unit of another currency is worth. None if no rate is known: never 1 to 1 by default."""
    theirs, ours = code(currency), code(history.current.currency)
    if theirs is None:
        return None
    if theirs == ours:
        return Fig(Decimal(1))
    peg = Decimal(config()["usd_hkd_peg"])
    if {theirs, ours} == {"HKD", "USD"}:
        return Fig(1 / peg if theirs == "HKD" else peg, notes=(f"Converted from {theirs} to {ours} at {peg.normalize():f} HKD for 1 USD, which assumes that the peg holds",))

    def closest(name: str) -> tuple[date | None, Fig] | None:
        dated = history.closing.get(name, [])
        return min(dated, key=lambda pair: abs((pair[0] - day).days) if pair[0] and day else 10**6, default=None)

    found, words = closest(theirs), ""
    twin = {"HKD": "USD", "USD": "HKD"}.get(theirs)
    if found is None and twin and (other := closest(twin)):
        found, words = (other[0], other[1] / peg if theirs == "HKD" else other[1] * peg), f", worked out from the {twin} rate and the peg"
    if found is None:
        return None
    when, rate = found
    return rate.noted(f"Converted from {theirs} to {ours} at {rate.value.quantize(Decimal('0.0001')).normalize():f}{words}{f', the rate of {when}' if when else ''}")


def _rates(facts: list[Fact], currency: str | None) -> dict[tuple[str, str], Fig]:
    """Rates into the reporting currency. A pair is written BASE/QUOTE: HKD/RMB 0.92 means 1 HKD = 0.92 RMB."""
    rates: dict[tuple[str, str], Fig] = {}
    for fact in facts:
        if not fact.item.startswith("fx_rate_") or "/" not in (fact.text_value or ""):
            continue
        base, quote = [code(part) for part in fact.text_value.split("/", 1)]
        value, when = fact_amount(fact), fact.item.removeprefix("fx_rate_")
        if value is None or not Decimal("0.000001") < value < 1000000:
            continue  # Zero, negative or misread
        if quote == code(currency):
            rates.setdefault((base, when), Fig(value, (fact.id,)))
        elif base == code(currency):
            rates.setdefault((quote, when), Fig(1 / value, (fact.id,)))
    twin = {"HKD": "USD", "USD": "HKD"}.get(code(currency) or "")
    if twin:  # The peg, if no document gives a rate
        peg = Decimal(config()["usd_hkd_peg"])
        for when in ("average", "closing"):
            rates.setdefault((twin, when), Fig(peg if twin == "USD" else 1 / peg, notes=("Converted at the peg of 7.8 HKD for 1 USD",)))
    return rates
