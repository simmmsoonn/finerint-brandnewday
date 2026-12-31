"""Turns a value into a warning level, using only the limits in settings.yaml (A2.1 #12, A2.2)."""
from __future__ import annotations

import secrets
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from ..schemas import Ratio
from ..settings import config
from .figures import Fig

NOT_FOUND, NOT_MEANINGFUL = "not_found", "not_meaningful"
_FAMILY = {code: name for name, family in config()["families"].items() for code in family["ratios"]}
EXCEPTIONS = {code for code, rule in config()["levels"].items() if rule.get("high_by_exception")}


def family_of(code: str) -> str | None:
    return _FAMILY.get(code)


def grade(code: str, value: Decimal, limits: dict[str, Any] | None = None) -> str | None:
    """healthy, warning or high. A value exactly on a limit takes the better level."""
    rule = {**config()["levels"][code], **(limits or {})}
    healthy, high = rule["healthy"], rule["high"]
    if healthy is None:
        return None
    better = (lambda limit: value >= limit) if rule["better"] == "higher" else (lambda limit: value <= limit)
    if better(healthy):
        return "healthy"
    return "warning" if high is None or better(high) else "high"


def cap(code: str, level: str | None) -> tuple[str | None, bool]:
    """An asterisk level can't be High, apart from the approved exceptions."""
    if level == "high" and not config()["levels"][code]["benchmark"] and code not in EXCEPTIONS:
        return "warning", True
    return level, False


def show(value: Decimal, unit: str) -> str:
    """Rounded for display only (A2.1 #10)."""
    def rounded(number: Decimal, places: str) -> str:
        with localcontext(prec=max(28, number.adjusted() + 10)):  # A misread figure can have more digits than the normal 28. It should look absurd, not end the run
            return f"{number.quantize(Decimal(places), ROUND_HALF_UP):,f}"
    if unit == "percent":
        return f"{rounded(value * 100, '0.1')}%"
    if unit == "points":
        return f"{rounded(value * 100, '0.1')} pts"
    if unit == "months":
        return f"{rounded(value, '0.1')} months"
    if unit == "currency":
        return rounded(value, "0.01")
    return f"{rounded(value, '0.01')}x"


def make_ratio(code: str, value: Fig | None, *, result: str | None = None, level: str | None = "auto", case: str = "base", variant: str = "main", basis: str | None = None,
               sector: str | None = None, sector_decides: bool = False, limits: dict[str, Any] | None = None, level_source: str = "general", sets_level: bool = True, period: str | None = None, notes: tuple[str, ...] = (),
               inputs: tuple[str, ...] = (), name: str | None = None, unit: str | None = None, formula: str | None = None) -> Ratio:
    rule = config()["levels"].get(code, {"name": name or code, "unit": unit or "x", "formula": formula or "", "benchmark": True})
    outcome = result or ("ok" if value is not None else NOT_FOUND)
    raw = level
    if level == "auto":
        raw = grade(code, value.value, limits) if value is not None and outcome == "ok" and code in config()["levels"] else None
    capped_level, capped = cap(code, raw) if code in config()["levels"] else (raw, False)
    sector_level = None
    sector_limits = config()["sector_levels"].get(sector or "", {}).get(code)
    if sector_limits and value is not None and outcome == "ok":
        sector_level = cap(code, grade(code, value.value, sector_limits))[0]
    if sector_level and sector_decides and level == "auto":
        # A document shows that the sector case applies, so its level decides, and the general one is shown beside it (A3.4)
        notes = (*notes, f"The sector level decides, because a document shows that the sector case applies. By the general limits it would be {({'healthy': 'Healthy', 'warning': 'a Warning', 'high': 'High'})[capped_level]}")
        capped_level, raw, capped, level_source = sector_level, sector_level, False, "sector"
    text = {NOT_FOUND: "Not found", NOT_MEANINGFUL: "Not meaningful"}.get(outcome) or (show(value.value, unit or rule["unit"]) if value is not None else "")
    facts = tuple(dict.fromkeys([*(value.facts if value else ()), *inputs]))
    return Ratio(id=f"ratio_{secrets.token_hex(4)}", code=code, name=name or rule["name"], case_name=case, variant=variant,
                 value=format(value.value, "f") if value is not None and outcome == "ok" else None, display=text, result=outcome,
                 formula=formula or rule["formula"], input_fact_ids=list(facts), basis=basis, family=family_of(code), level=capped_level, raw_level=raw, level_source=level_source if raw else None,
                 sector=sector if sector_level else None, sector_level=sector_level, benchmark=rule["benchmark"], warnings_count=rule.get("warnings_count", rule["benchmark"]), capped=capped,
                 estimate=bool(value and value.estimate), sets_level=sets_level, period=period, notes=list(dict.fromkeys([*(value.notes if value else ()), *notes])))
