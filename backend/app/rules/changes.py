"""What changed since the last annual accounts: the newest part-year results beside the same months a year before.

A live report on Tencent praised the free cash flow of the last full year, and left out that it had turned negative in the newest quarter.
Code works these lines out, so a newer and worse figure can't be forgotten.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..schemas import Fact
from .figures import SourceInfo, _is_year, _rank, code, fact_amount, same_company

_LINES = (  # (key, name on the screen, item names, True if more is better)
    ("revenue", "Revenue", r"revenue|quarter_revenue", True),
    ("profit", "Net profit", r"net_profit|net_profit_attributable|latest_quarter_profit", True),
    ("free_cash_flow", "Free cash flow", r"free_cash_flow", True),
    ("capital_spending", "Capital spending", r"capital_spending", None),
    ("net_cash", "Net cash", r"net_cash_stated|net_debt_stated", True),  # Net debt is net cash below zero, so the two are one line
)


@dataclass
class Change:
    key: str
    name: str
    period: str  # "three months to 30 September 2026", or "30 September 2026" for a balance
    now: Decimal
    before: Decimal | None
    currency: str | None
    facts: list[str] = field(default_factory=list)
    worse: bool | None = None  # None: can't be said, or neither good nor bad
    turned: bool = False  # It went from above zero to below
    why: str = ""  # The cause, if other saved figures show it

    @property
    def words(self) -> str:
        then = ""
        if self.before is not None:
            then = f", against {say(self.before, self.currency)} a year earlier"
        if self.key == "net_cash" and self.now < 0:
            before = "" if self.before is None else f", against net {'cash' if self.before >= 0 else 'debt'} of {say(abs(self.before), self.currency)} a year earlier"
            return f"Net debt was {say(abs(self.now), self.currency)} at {self.period}{before}."
        when = f"at {self.period}" if self.key.startswith("net_") else f"in the {self.period}"
        return f"{self.name} was {say(self.now, self.currency)} {when}{then}.{f' {self.why}' if self.why else ''}"


def say(amount: Decimal, currency: str | None) -> str:
    size, word = (Decimal(10) ** 9, "billion") if abs(amount) >= Decimal(10) ** 11 else (Decimal(10) ** 6, "million")
    return f"{'-' if amount < 0 else ''}{currency or ''} {abs(amount) / size:,.1f} {word}".replace("- ", "-")


def _day(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def _months(fact: Fact) -> int:
    return round((fact.period_end - fact.period_start).days / 30.44)


_COUNT = {3: "three", 6: "six", 9: "nine"}


def latest_changes(facts: list[Fact], sources: dict[str, SourceInfo], company: str, company_type: str = "ordinary") -> list[Change]:
    """Only from the company's own or official documents, and only for dates after the last full year. Money of one currency is never compared with another."""
    own = [fact for fact in facts if fact.value is not None and fact.period_end and fact.scope == "group" and sources.get(fact.id, SourceInfo("D")).tier in ("A", "B") and same_company(fact.company, company)]
    years = [fact.period_end for fact in own if _is_year(fact) and re.fullmatch(_LINES[0][2] + "|net_profit|operating_cash_flow", fact.item)]
    if not years:
        return []
    closed = max(years)
    own.sort(key=lambda fact: _rank(fact, sources, frozenset()))

    def pair(pattern: str, balance: bool) -> tuple[Fact, Fact | None] | None:
        named = [fact for fact in own if re.fullmatch(pattern, fact.item) and (balance or (fact.period_start and not _is_year(fact)))]
        new = [fact for fact in named if fact.period_end > closed]
        if not new:
            return None
        end = max(fact.period_end for fact in new)
        # The shortest period says most about what changed: a quarter, not the nine months that hold it
        now = min((fact for fact in new if fact.period_end == end), key=lambda fact: 0 if balance else (fact.period_end - fact.period_start).days)
        old = [fact for fact in named if 350 <= (end - fact.period_end).days <= 380 and code(fact.currency) == code(now.currency) and (fact.item == now.item or balance) and (balance or abs((fact.period_end - fact.period_start).days - (now.period_end - now.period_start).days) <= 4)]
        return now, old[0] if old else None

    made: list[Change] = []
    lender_like = company_type in ("bank", "insurer")  # Its loans and deposits run through its cash flow, so free cash flow and net cash say nothing about it (A4.9)
    for key, name, pattern, better in _LINES[:2] if lender_like else _LINES:
        found = pair(pattern, key.startswith("net_"))
        if not found:
            continue
        now, old = found
        amount, then = _signed(now), _signed(old) if old else None
        made.append(_change(key, "Net profit attributable to shareholders" if now.item == "net_profit_attributable" else name, _when(now, key), amount, then, code(now.currency), [now.id, *([old.id] if old else [])], better))
    if not lender_like and not any(change.key == "free_cash_flow" for change in made) and (worked := _free_cash(own, closed)):
        made.insert(2, worked)
    if not lender_like and (taxed := _cash_and_tax(own, closed)):
        made.insert(min(2, len(made)), taxed)
    return made


def when_words(fact: Fact) -> str:
    """"year to 31 December 2025", or "six months to 30 June 2026"."""
    return f"year to {_day(fact.period_end)}" if _is_year(fact) else _when(fact, "")


def _cash_and_tax(own: list[Fact], closed: date) -> Change | None:
    """Less operating cash, mostly because more income tax was paid. That says something else than a business which brings in less.

    A live report warned about the fall in cash, and had both tax figures, but never said that they explain most of it.
    """
    def pair(item: str, like: Fact | None = None) -> tuple[Fact, Fact] | None:
        for now in sorted((fact for fact in own if fact.item == item and fact.period_start and not _is_year(fact) and fact.period_end > closed and (like is None or (fact.period_start, fact.period_end) == (like.period_start, like.period_end))), key=lambda fact: (-fact.period_end.toordinal(), (fact.period_end - fact.period_start).days)):
            old = next((fact for fact in own if fact.item == item and fact.period_start and 350 <= (now.period_end - fact.period_end).days <= 380 and abs(_months(fact) - _months(now)) == 0 and code(fact.currency) == code(now.currency)), None)
            if old:
                return now, old
        return None

    cash = pair("operating_cash_flow")
    tax = pair("cash_tax", cash[0]) if cash else None
    if not tax or code(tax[0].currency) != code(cash[0].currency):
        return None
    fall, more = fact_amount(cash[1]) - fact_amount(cash[0]), abs(fact_amount(tax[0])) - abs(fact_amount(tax[1]))
    if fall <= 0 or fact_amount(cash[1]) <= 0 or fall < fact_amount(cash[1]) / 10 or more < fall / 4:
        return None
    currency = code(cash[0].currency)
    share = f"{more / fall * 100:.0f}% of the fall" if more < fall else "the whole fall"
    made = _change("operating_cash", "Operating cash flow", _when(cash[0], ""), fact_amount(cash[0]), fact_amount(cash[1]), currency, [cash[0].id, cash[1].id, tax[0].id, tax[1].id], True)
    made.why = f"Income tax paid was {say(abs(fact_amount(tax[0])), currency)}, against {say(abs(fact_amount(tax[1])), currency)}, which explains {share}."
    return made


def _signed(fact: Fact) -> Decimal:
    return -abs(fact_amount(fact)) if fact.item == "net_debt_stated" else fact_amount(fact)


def _when(fact: Fact, key: str) -> str:
    return _day(fact.period_end) if key.startswith("net_") else f"{_COUNT.get(_months(fact), str(_months(fact)))} months to {_day(fact.period_end)}"


def _change(key: str, name: str, period: str, now: Decimal, before: Decimal | None, currency: str | None, facts: list[str], better: bool | None) -> Change:
    worse = None if before is None or better is None or now == before else (now < before) == better
    if better and now < 0 and worse is None:
        worse = True
    return Change(key, name, period, now, before, currency, facts, worse, turned=before is not None and before > 0 > now)


def _free_cash(own: list[Fact], closed: date) -> Change | None:
    """Operating cash flow less capital spending, for the same months of both years, if the company doesn't state it."""
    def both(end_from: date | None, like: Fact | None) -> tuple[Fact, Fact] | None:
        flows = [fact for fact in own if fact.item == "operating_cash_flow" and fact.period_start and not _is_year(fact) and (fact.period_end > closed if like is None else 350 <= (like.period_end - fact.period_end).days <= 380 and abs(_months(fact) - _months(like)) == 0)]
        for flow in sorted(flows, key=lambda fact: (-fact.period_end.toordinal(), (fact.period_end - fact.period_start).days)):
            spent = next((fact for fact in own if fact.item == "capital_spending" and (fact.period_start, fact.period_end) == (flow.period_start, flow.period_end) and code(fact.currency) == code(flow.currency)), None)
            if spent:
                return flow, spent
        return None

    now = both(closed, None)
    if not now:
        return None
    old = both(None, now[0])
    amount = fact_amount(now[0]) - abs(fact_amount(now[1]))
    then = fact_amount(old[0]) - abs(fact_amount(old[1])) if old else None
    return _change("free_cash_flow", "Free cash flow (operating cash flow less capital spending)", _when(now[0], "free_cash_flow"), amount, then, code(now[0].currency), [fact.id for fact in [*now, *(old or ())]], True)
