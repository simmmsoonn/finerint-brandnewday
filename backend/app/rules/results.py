"""Results over time and the latest results, line by line, for the tables and charts of a report. Code picks every figure: one source for each, one currency, and never a half-year beside a full year without its label."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from ..schemas import Case, Document, Fact
from ..settings import figure_names, report_formats
from .figures import SourceInfo, _is_year, _rank, code, fact_amount, same_company

NOT_FOUND = "Not found"
_MONTHS = {3: "Three", 6: "Six", 9: "Nine"}


@dataclass(frozen=True)
class Period:
    end: date
    start: date | None = None  # None for a full year

    @property
    def label(self) -> str:
        if self.start is None:
            return str(self.end.year) if (self.end.month, self.end.day) == (12, 31) else f"Year to {self.end:%b %Y}"
        months = round((self.end - self.start).days / 30.44)
        return f"{_MONTHS.get(months, str(months))} months to {self.end:%b %Y}"


@dataclass
class Line:
    name: str
    kind: str  # money, share or price
    values: list[Decimal | None]
    facts: list[str] = field(default_factory=list)

    def text(self, index: int, size: Decimal) -> str:
        value = self.values[index]
        if value is None:
            return NOT_FOUND
        if self.kind == "share":
            return f"{(value * 100).quantize(Decimal('0.1'))}%"
        return f"{value.normalize():,f}" if self.kind == "price" else f"{value / size:,.1f}"

    def change(self, old: int, new: int) -> str:
        """+14%, +2.1 points, or words where a percentage would mislead."""
        one, two = self.values[old], self.values[new]
        if one is None or two is None:
            return "–"
        if self.kind == "share":
            return f"{round((two - one) * 100, 1) + 0:+.1f} points".replace("-", "−")
        if one <= 0 or two < 0:
            return "Turned negative" if one > 0 > two else "Turned positive" if one < 0 < two else "–"
        return f"{(two / one - 1) * 100:+.0f}%".replace("-", "−")


@dataclass
class Results:
    periods: list[Period]
    currency: str | None
    lines: list[Line]

    @property
    def size(self) -> Decimal:
        """Billions from 100,000 million, as everywhere in the report."""
        largest = max((abs(value) for line in self.lines if line.kind == "money" for value in line.values if value is not None), default=Decimal(0))
        return Decimal(10) ** (9 if largest >= Decimal(10) ** 11 else 6)

    @property
    def unit(self) -> str:
        return f"{self.currency or ''} {'billion' if self.size == Decimal(10) ** 9 else 'million'}".strip()

    def full_years(self) -> list[int]:
        return [index for index, period in enumerate(self.periods) if period.start is None]

    def charted(self, *names: str) -> list[Line]:
        """The lines of money with at least two full years. A chart never mixes a half-year with them."""
        wanted = names or ("Revenue", "Net profit")
        return [line for line in self.lines if line.name in wanted and line.kind == "money" and sum(line.values[index] is not None for index in self.full_years()) >= 2]


def _kind(item: str) -> str:
    kind = figure_names().get(item, {}).get("kind")
    return "share" if kind == "rate" else "price" if kind == "price" else "money"


class _Facts:
    def __init__(self, facts: list[Fact], documents: dict[str, Document], case: Case):
        allowed = ("A", "B", "C", "D") if case.goal == "startup" else ("A", "B", "C")
        sources = {fact.id: SourceInfo(documents[fact.page_id].tier, documents[fact.page_id].published_on) for fact in facts if fact.page_id in documents}
        self.own = sorted((fact for fact in facts if fact.value is not None and fact.period_end and fact.period_end <= case.as_of_date and fact.scope == "group" and fact.id in sources and sources[fact.id].tier in allowed and same_company(fact.company, case.company.legal_name)),
                          key=lambda fact: _rank(fact, sources, frozenset()))
        counted = Counter(code(fact.currency) for fact in self.own if fact.currency and figure_names().get(fact.item, {}).get("kind") in ("flow", "balance"))
        self.currency = min(counted, key=lambda name: (-counted[name], str(name))) if counted else None

    def find(self, item: str, period: Period) -> Fact | None:
        flow = figure_names().get(item, {}).get("kind") == "flow"

        def fits(fact: Fact) -> bool:
            if fact.item != item or abs(fact.period_end - period.end) > timedelta(days=3) or (fact.currency and _kind(item) == "money" and code(fact.currency) != self.currency):
                return False
            if fact.period_start is None:
                return not flow or period.start is None
            return _is_year(fact) if period.start is None else abs(fact.period_start - period.start) <= timedelta(days=3)
        return next((fact for fact in self.own if fits(fact)), None)


def _line(rule: dict[str, Any], periods: list[Period], held: _Facts) -> Line:
    line = Line(rule["name"], _kind(rule["items"][0]), [])
    if rule.get("part_of"):
        line.kind = "share"
    # A company's own free cash flow often leaves out more than operating cash flow less capital spending. One row never mixes the two
    given = [any(held.find(item, period) for item in rule["items"]) for period in periods]
    worked = [all(held.find(item, period) for item in rule["less_from"]) for period in periods] if rule.get("less_from") and not rule.get("part_of") else []
    by_hand = bool(worked) and any(worked) and not all(given) and sum(worked) >= sum(given)
    if worked and any(given) and not by_hand:
        line.name = f"{line.name}, as the company states it"
    # Most companies publish no EBITDA of their own. Then it is operating profit with depreciation added back, as the calculator does. One row never mixes the two
    added_up = bool(rule.get("sum_name")) and not all(given) and sum(all(held.find(item, period) for item in rule["sum_of"]) for period in periods) >= max(1, sum(given))
    if added_up:
        line.name = rule["sum_name"]
    for period in periods:
        value, used = None, []
        if by_hand:
            one, two = (held.find(item, period) for item in rule["less_from"])
            if one and two:
                value, used = fact_amount(one) - abs(fact_amount(two)), [one.id, two.id]
        elif not added_up and (fact := next((found for item in rule["items"] if (found := held.find(item, period))), None)):
            value, used = fact_amount(fact), [fact.id]
            value = -abs(value) if fact.item == "net_debt_stated" else value
        elif rule.get("less_from") and not any(given):
            one, two = (held.find(item, period) for item in rule["less_from"])
            if one and two:
                value, used = fact_amount(one) - abs(fact_amount(two)), [one.id, two.id]
        elif rule.get("sum_of") and (added_up or not rule.get("sum_name")):
            parts = [held.find(item, period) for item in rule["sum_of"]]
            if all(parts):
                value, used = sum(fact_amount(part) for part in parts), [part.id for part in parts]
        if value is not None and rule.get("part_of"):
            whole = held.find(rule["part_of"], period)
            value, used = (value / fact_amount(whole), [*used, whole.id]) if whole and fact_amount(whole) > 0 else (None, [])
        line.values.append(value)
        line.facts += used
    return line


def _rules(case: Case) -> list[dict[str, Any]]:
    lines = report_formats()["lines"]
    return [rule for rule in lines.get(case.company_type, lines["ordinary"]) if case.goal in rule.get("goals", [case.goal])]


def _made(periods: list[Period], held: _Facts, case: Case) -> Results | None:
    lines = [_line(rule, periods, held) for rule in _rules(case)]
    lines = [line for line, rule in zip(lines, _rules(case)) if any(value is not None for value in line.values) or not rule.get("optional")]
    return Results(periods, held.currency, lines) if any(value is not None for line in lines for value in line.values) else None


def _part_year(held: _Facts, after: date | None, shortest: bool, before: date | None = None) -> Period | None:
    """The newest period that isn't a full year. Among those that end on the same day, the one with the most figures. before: only periods that end earlier."""
    parts = [fact for fact in held.own if fact.period_start and not _is_year(fact) and (after is None or fact.period_end > after) and (before is None or fact.period_end < before) and 80 <= (fact.period_end - fact.period_start).days <= 290]
    if not parts:
        return None
    end = max(fact.period_end for fact in parts)
    wanted = {item for rule in report_formats()["lines"]["ordinary"] for item in rule["items"]} | {"capital_spending", "cost_of_sales"}
    counted = Counter(fact.period_start for fact in parts if fact.period_end == end and fact.item in wanted)
    if not counted:
        return None
    return Period(end, max(counted, key=lambda start: (counted[start], start.toordinal() if shortest else -start.toordinal())))


def _years(held: _Facts, most: int = 3) -> list[Period]:
    core = {"revenue", "net_profit", "net_profit_attributable", "operating_cash_flow", "operating_profit", "pre_tax_profit"}  # Debt due in 2026 doesn't make 2026 a year with results
    ends = Counter(fact.period_end for fact in held.own if _is_year(fact) and fact.item in core)
    made: list[date] = []
    for end in sorted(ends, reverse=True):
        if all(abs((end - known).days) > 300 for known in made):
            made.append(end)
    return [Period(end) for end in sorted(made[:most])]


def history_lines(facts: list[Fact], documents: dict[str, Document], case: Case) -> Results | None:
    """Up to three full years, and the newest part of a year after them. None if nothing is stored."""
    held = _Facts(facts, documents, case)
    years = _years(held)
    after = years[-1].end if years else None
    part = _part_year(held, after, shortest=False)
    older = _part_year(held, after, shortest=False, before=part.end) if part else None
    if older and _filled(_made([older], held, case)) >= 1.5 * _filled(_made([part], held, case)):
        part = older  # A quarter with two figures says less than the half-year before it. The latest results show both
    periods = [*years, *([part] if part else [])]
    return _made(periods, held, case) if periods else None


def _filled(results: Results | None) -> int:
    return sum(value is not None for line in results.lines for value in line.values[-1:]) if results else 0


def fuller_lines(facts: list[Fact], documents: dict[str, Document], case: Case, latest: Results) -> Results | None:
    """The part of a year before the latest one, if more of its figures are stored. Beside the same months a year before."""
    held = _Facts(facts, documents, case)
    years = _years(held)
    now = _part_year(held, years[-1].end if years else None, shortest=False, before=latest.periods[-1].end)
    if now is None:
        return None
    made = _made([*_year_before(held, now), now], held, case)
    return made if _filled(made) > _filled(latest) else None


def _year_before(held: _Facts, now: Period) -> list[Period]:
    ago = next((fact for fact in held.own if fact.period_start and 350 <= (now.end - fact.period_end).days <= 380 and abs((fact.period_end - fact.period_start).days - (now.end - now.start).days) <= 4), None)
    return [Period(ago.period_end, ago.period_start)] if ago else []


def latest_lines(facts: list[Fact], documents: dict[str, Document], case: Case) -> Results | None:
    """The newest quarter or half-year beside the same months a year before. None if there is no part-year result after the last full year."""
    held = _Facts(facts, documents, case)
    years = _years(held)
    now = _part_year(held, years[-1].end if years else None, shortest=True)
    if now is None:
        return None
    return _made([*_year_before(held, now), now], held, case)


__all__ = ["Line", "NOT_FOUND", "Period", "Results", "fuller_lines", "history_lines", "latest_lines"]
