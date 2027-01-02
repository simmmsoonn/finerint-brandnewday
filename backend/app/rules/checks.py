"""Checks by code between the saved figures of a company. Each figure is checked, not checked, or doesn't agree with the accounts.

Nothing is changed or deleted here. The calculator leaves out a figure that doesn't agree, and the agents and the report see why.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from decimal import Decimal

from ..schemas import Fact
from ..settings import figure_names
from .figures import SourceInfo, code, fact_amount, leaves_out_rows, same_company

_NEAR = Decimal("0.005")  # Rounding, such as 83.1 billion beside 83,074,555 thousand
_JUMP = (Decimal(300), Decimal(3000))  # Thousands read as millions, or the other way round
# (one name, another name, which amounts can't both be right)
TWO_NAMES = (("customer_advances", "customer_prepayments", lambda one, two: not _close(one, two), "both names mean the same line"),
             ("short_term_debt", "short_term_borrowings", lambda one, two: one < two and not _close(one, two), "the total can't be smaller than one of its lines"),
             ("long_term_debt", "long_term_borrowings", lambda one, two: one < two and not _close(one, two), "the total can't be smaller than one of its lines"))


def _close(one: Decimal, two: Decimal, room: Decimal = _NEAR) -> bool:
    return abs(one - two) <= room * max(abs(one), abs(two))


def _months(fact: Fact) -> int:
    return round((fact.period_end - fact.period_start).days / Decimal("30.4")) if fact.period_start and fact.period_end else 0


def _words(fact: Fact) -> str:
    return f"{fact.value} {fact.currency or ''}{f' {fact.scale}' if fact.scale != 'one' else ''}".strip()


def judge(facts: Iterable[Fact], sources: Mapping[str, SourceInfo], company: str) -> dict[str, tuple[str, str | None]]:
    """Fact ID -> (status, what it was compared with), for every amount that the calculator can use."""
    kinds = figure_names()
    mine = [fact for fact in facts if fact.value is not None and fact.item in kinds and kinds[fact.item]["kind"] in ("flow", "balance") and fact.period_end and same_company(fact.company, company) and sources.get(fact.id, SourceInfo("D")).tier != "D"]
    result: dict[str, tuple[str, str | None]] = {fact.id: ("checked", fact.check) if fact.status == "checked" and fact.saved_by == "code" else ("not_checked", None) for fact in mine}
    group = [fact for fact in mine if fact.scope == "group" and fact.basis == "actual"]
    published = lambda fact: sources.get(fact.id, SourceInfo("D")).published_on or date.min  # noqa: E731
    sure = lambda fact: result[fact.id][0] == "checked"  # noqa: E731

    periods: dict[tuple, list[Fact]] = defaultdict(list)
    for fact in group:
        periods[fact.item, code(fact.currency), fact.period_end, _months(fact)].append(fact)
    for same in periods.values():
        for fact in same:
            if not sure(fact) and any(other.page_id != fact.page_id and _close(abs(fact_amount(fact)), abs(fact_amount(other))) for other in same):
                result[fact.id] = ("checked", "The same amount stands on another page")

    # Assets are liabilities and equity. If all three were saved and fit, all three were read right.
    at: dict[tuple, dict[str, Fact]] = defaultdict(dict)
    for fact in sorted(group, key=sure):
        at[fact.period_end, code(fact.currency)][fact.item] = fact
    for held in at.values():
        three = [held.get(item) for item in ("total_assets", "total_liabilities", "total_equity")]
        if all(three) and _close(fact_amount(three[0]), fact_amount(three[1]) + fact_amount(three[2])):
            for fact in three:
                if not sure(fact):
                    result[fact.id] = ("checked", "Liabilities and equity come to the total assets")

    for same in periods.values():
        for fact in same:
            if any(leaves_out_rows(fact, whole) for whole in same if whole.parts):  # Before the fuller total is called wrong because of it
                result[fact.id] = ("disagrees", "Another total for this period has a row that this one leaves out")
        good = [fact for fact in same if sure(fact)]
        for fact in same:
            if sure(fact) or not good or any(_close(abs(fact_amount(fact)), abs(fact_amount(other))) for other in good):
                continue
            best = max(good, key=lambda other: (other.saved_by == "code", published(other)))
            if published(best) >= published(fact) and not fact.restated:
                result[fact.id] = ("disagrees", f"The company's own accounts show {_words(best)} for this period")
            else:  # A newer report can restate an old figure
                result[fact.id] = ("not_checked", f"An older report shows {_words(best)} for this period")

    # About a thousand times more or less than the same figure at other dates: the scale was read wrong.
    lines: dict[tuple, list[Fact]] = defaultdict(list)
    for fact in group:
        if fact_amount(fact):
            lines[fact.item, code(fact.currency)].append(fact)
    for same in lines.values():
        for fact in same:
            others = [abs(fact_amount(other)) * (Decimal(_months(fact)) / _months(other) if _months(fact) and _months(other) else 1) for other in same if other.period_end != fact.period_end and (sure(other) or len(same) > 2)]
            if sure(fact) or not others:
                continue
            middle = sorted(others)[len(others) // 2]
            times = abs(fact_amount(fact)) / middle
            if _JUMP[0] <= times <= _JUMP[1] or _JUMP[0] <= 1 / times <= _JUMP[1]:
                result[fact.id] = ("disagrees", "It is about 1,000 times more or less than in the other periods, so thousands and millions were probably mixed up")

    # One debt or one line of the accounts under two names.
    for first, second, wrong, why in TWO_NAMES:
        for one in (fact for fact in group if fact.item == first):
            for two in (fact for fact in group if fact.item == second and fact.period_end == one.period_end and code(fact.currency) == code(one.currency)):
                if not wrong(fact_amount(one), fact_amount(two)):
                    continue
                for fact, other in ((one, two), (two, one)):
                    if not sure(fact) and result[fact.id][0] != "disagrees":
                        result[fact.id] = ("disagrees" if sure(other) else "not_checked", f"{other.item.replace('_', ' ')} at the same date is {_words(other)}, and {why}")
    for held in at.values():
        total, parts = held.get("total_debt_reported"), [held.get("short_term_debt") or held.get("short_term_borrowings"), held.get("long_term_debt") or held.get("long_term_borrowings")]
        if total and all(parts) and not sure(total) and fact_amount(total) < sum(fact_amount(part) for part in parts) * (1 - _NEAR):
            result[total.id] = ("disagrees" if all(sure(part) for part in parts) else "not_checked", f"Short-term and long-term debt at the same date are {' + '.join(_words(part) for part in parts)}, which is more")
    return result


def is_forecast(fact_period_end: date | None, as_of: date, quote: str) -> bool:
    """A figure of a period that hasn't ended can't be a result yet."""
    return bool(fact_period_end and fact_period_end > as_of + timedelta(days=3))
