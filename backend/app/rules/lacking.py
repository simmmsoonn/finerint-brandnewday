"""Which exact figure a ratio still needs, and for which date. The second look searches for it by name, and the report says it if it stays missing."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any, Iterable

from ..settings import config, figure_names
from .figures import same_company

_RESULTS = {"revenue", "net_profit", "operating_profit", "operating_cash_flow", "pre_tax_profit", "net_profit_attributable"}


def _say(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def _whole_year(fact: Any) -> bool:
    return bool(fact.period_start and fact.period_end and 350 <= (fact.period_end - fact.period_start).days <= 380)


def _own(facts: Iterable[Any], company: str) -> list[Any]:
    return [fact for fact in facts if fact.value is not None and fact.scope == "group" and same_company(fact.company, company)]


def year_ends(facts: Iterable[Any], company: str) -> list[date]:
    """The last day of each full year with results, the newest first."""
    counted = Counter(fact.period_end for fact in _own(facts, company) if _whole_year(fact) and fact.item in _RESULTS)
    made: list[date] = []
    for end in sorted(counted, reverse=True):
        if all(abs((end - known).days) > 300 for known in made):
            made.append(end)
    return made


def before(end: date, years: int) -> date:
    """The same day some years earlier. The last day of February stays the last day."""
    day = end + timedelta(days=1)
    return day.replace(year=day.year - years) - timedelta(days=1)


def has(facts: list[Any], item: str, end: date) -> bool:
    """Whether a figure is stored for the year, or at the date. A balance a few days off is the same one."""
    flow = figure_names().get(item, {}).get("kind") == "flow"
    return any(fact.item == item and fact.period_end and abs((fact.period_end - end).days) <= 3 and (not flow or fact.period_start is None or _whole_year(fact)) for fact in facts)


def words_for(item: str, end: date | None) -> str:
    """Such as "trade receivables at 31 December 2024"."""
    kind = figure_names().get(item, {})
    name = kind.get("text", item.replace("_", " ")).split(". ")[0].split(", ")[0].removesuffix(" at the period end")
    name = name[:1].lower() + name[1:] if name[1:2].islower() else name
    if end is None:
        return name
    return f"{name} {'for the year to' if kind.get('kind') == 'flow' else 'at'} {_say(end)}"


def lacking(goal: str, company_type: str, company: str, facts: Iterable[Any]) -> dict[str, list[tuple[str, date | None]]]:
    """Ratio code -> the figures that aren't stored, with their dates. Only ratios that settings.yaml lists under ratio_needs."""
    rules = config()["ratio_needs"].get(goal, {}) if company_type == "ordinary" else {}
    mine = _own(facts, company)
    ends = year_ends(mine, company)
    newest = ends[0] if ends else None
    made: dict[str, list[tuple[str, date | None]]] = {}
    for code, needs in rules.items():
        missing: list[tuple[str, date | None]] = []
        for item, years in needs.items():
            if newest is None or figure_names().get(item, {}).get("kind") == "price":
                if not any(fact.item == item for fact in mine):
                    missing.append((item, newest))
                continue
            missing += [(item, end) for end in (before(newest, back) for back in range(years)) if not has(mine, item, end)]
        if missing:
            made[code] = missing
    return made


__all__ = ["before", "has", "lacking", "words_for", "year_ends"]
