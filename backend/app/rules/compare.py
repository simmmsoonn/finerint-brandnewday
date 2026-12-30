"""Compares two figures after ruling out harmless causes: unit, currency, period, scope, restatement and rounding."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..schemas import Fact, HarmlessCheck
from ..settings import config
from .figures import SCALES, D, fact_amount


@dataclass
class Comparison:
    same: bool
    harmless: bool
    cause: str | None
    difference: Decimal | None
    relative: Decimal | None
    checks: list[HarmlessCheck] = field(default_factory=list)
    summary: str = ""


def _last_place(fact: Fact) -> Decimal:
    """The size of one unit in the last printed digit, in whole units."""
    place = Decimal(1).scaleb(D(fact.value).as_tuple().exponent) * SCALES[fact.scale]
    return place / 100 if fact.unit == "percent" else place


def _period(facts: list[Fact]) -> tuple[date | None, date | None]:
    return facts[0].period_start, facts[0].period_end


def compare(first: list[Fact], second: list[Fact], rates: dict[tuple[str, str], Decimal] | None = None) -> Comparison:
    """Each side is one fact, or several facts that are added together."""
    checks: list[HarmlessCheck] = []

    def check(cause: str, ruled_out: bool, result: str) -> bool:
        checks.append(HarmlessCheck(cause=cause, ruled_out=ruled_out, result=result))
        return not ruled_out

    both = [*first, *second]
    if any(fact.value is None for fact in both):
        words = {(fact.text_value or "").strip().casefold() for fact in both}
        check("translation", False, "These are words, not figures. Read both passages, because a translation can differ")
        return Comparison(len(words) == 1, len(words) == 1, None, None, None, checks, "Text facts have to be compared by reading both passages")

    scopes = {fact.scope for fact in both}
    scope = check("scope", len(scopes) == 1, "Same scope" if len(scopes) == 1 else f"Different scopes: {', '.join(sorted(scopes))}")
    (start_a, end_a), (start_b, end_b) = _period(first), _period(second)
    apart = any(a and b and abs((a - b).days) > 3 for a, b in ((start_a, start_b), (end_a, end_b)))
    check("period", not apart, "Same period" if not apart else f"Different periods: {start_a or ''} to {end_a} and {start_b or ''} to {end_b}")
    scales = {(fact.scale, fact.unit) for fact in both}
    check("unit", True, "Same unit" if len(scales) == 1 else "Different units, converted before comparing")

    currencies = {fact.currency for fact in both if fact.currency}
    totals: list[Decimal] = []
    unconverted = False
    target = first[0].currency
    for side in (first, second):
        total = Decimal(0)
        for fact in side:
            value = fact_amount(fact)
            if fact.currency and target and fact.currency != target:
                rate = (rates or {}).get((fact.currency, target))
                unconverted = unconverted or rate is None
                value = value * rate if rate else value
            total += value
        totals.append(total)
    if len(currencies) <= 1:
        check("currency", True, "Same currency")
    else:
        check("currency", not unconverted, "Different currencies, and no exchange rate was found" if unconverted else "Different currencies, converted before comparing")
    restated = any(fact.restated for fact in both) and not all(fact.restated for fact in both)
    check("restatement", not restated, "One figure was restated" if restated else "Neither figure is marked as restated")

    check("translation", True, "Figures aren't changed by translation")
    difference = abs(totals[0] - totals[1])
    larger = max(abs(total) for total in totals)
    relative = difference / larger if larger else Decimal(0)
    rule = config()["compare"]
    tolerance = max(_last_place(fact) for fact in both) * rule["last_place_units"]
    if len(both) > 2:  # Every added figure brings up to half a unit of rounding
        tolerance = max(tolerance, sum((_last_place(fact) for fact in both), Decimal(0)) * Decimal(rule["sum_component_units"]))
    rounding = not unconverted and difference <= tolerance
    check("rounding", not (rounding and difference > 0), "The difference is within rounding" if rounding else "The difference is larger than rounding")

    if scope or apart:
        cause = "scope" if scope else "period"
        return Comparison(False, True, cause, difference, relative, checks, f"Not a conflict: the figures have a different {cause}")
    if unconverted:
        return Comparison(False, False, "currency", None, None, checks, "Can't be compared until an exchange rate is found")
    if difference == 0:
        return Comparison(True, True, None, difference, relative, checks, "The figures are the same")
    if rounding:
        return Comparison(True, True, "rounding", difference, relative, checks, "Harmless: the difference is rounding")
    if restated:
        return Comparison(False, True, "restatement", difference, relative, checks, "Explained by a restatement")
    return Comparison(False, False, None, difference, relative, checks, f"A real difference of {(relative * 100).quantize(Decimal('0.01'))}%")


def compare_words(facts: list[Fact], translated: bool) -> list[HarmlessCheck]:
    """The same seven causes for a conflict in words, as far as code can check them."""
    scopes, periods = {fact.scope for fact in facts}, {fact.period_end for fact in facts if fact.period_end}
    not_a_figure = "Doesn't apply: the conflict isn't between two figures"
    return [
        HarmlessCheck(cause="period", ruled_out=len(periods) <= 1, result="No difference in period was recorded" if len(periods) <= 1 else f"The passages cover different dates: {', '.join(sorted(map(str, periods)))}"),
        HarmlessCheck(cause="scope", ruled_out=len(scopes) <= 1, result="Same scope" if len(scopes) <= 1 else f"Different scopes: {', '.join(sorted(scopes))}"),
        HarmlessCheck(cause="translation", ruled_out=not translated, result="The passages are in different languages, so check the wording" if translated else "Both passages are in the same language"),
        HarmlessCheck(cause="restatement", ruled_out=not any(fact.restated for fact in facts), result="A passage is marked as restated" if any(fact.restated for fact in facts) else "Neither passage is marked as restated"),
        *(HarmlessCheck(cause=cause, ruled_out=True, result=not_a_figure) for cause in ("currency", "unit", "rounding")),
    ]
