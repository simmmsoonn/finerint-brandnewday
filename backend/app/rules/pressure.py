"""Risks for a lender that no ratio shows: money paid out to shareholders, a fall in sales that is worse than our own stress test, and reliance on a few suppliers.

Each one is only listed, and never changes the decision (Hans and Dixon to review, 2 January 2027). A live report left all three out, though every figure was stored.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from ..schemas import Document, Fact, Finding
from ..settings import config
from .changes import say, when_words
from .figures import SourceInfo, _is_year, _rank, code, fact_amount, same_company
from .findings import make_finding

LISTED = "A listed risk. It doesn't change the decision"
_SHARE = r"(\d{1,3}(?:\.\d+)?)\s*%"
_FALL = re.compile(rf"\b(?P<what>revenues?|sales|turnover)\b(?P<between>[^.;%\n]{{0,90}}?)\b(?:fell|dropped|declined|decreased|slumped|plunged|tumbled|shrank|down|(?:fall|drop|decline|decrease) of)\b[^.;%\n]{{0,40}}?(?P<low>\d{{1,3}}(?:\.\d+)?)\s*%?(?:\s*(?:to|-|–|—|and)\s*(?P<high>\d{{1,3}}(?:\.\d+)?))?\s*%", re.I)
# The sales of one part of the company say nothing about all of it
_ONE_PART = re.compile(r"\b(overseas|outside|international|domestic|regions?|americas?|us|europe\w*|asia\w*|china|chinese|mainland|hong kong|macau|segments?|division|brands?|lines?|stores?|shops?|online|offline|retail|wholesale|e-commerce|same-store|like-for-like|products?|categor\w+|customers?|units?|export\w*|property|market(?!s? (?:share|value)))\b", re.I)
_FUTURE = re.compile(r"\b(will|would|could|may|might|expect\w*|forecast\w*|project(ed|ion)|if|assum\w+|scenario)\b", re.I)


_SUFFIX = r"(?:international|group|holdings?|company|corporation|limited|ltd|inc|co|plc)"


def _whole_company(text: str, match: re.Match[str], company: str) -> bool:
    """True if the fall is about all sales, and has happened. The name of the company itself says nothing: "China Foods International Group" isn't a region."""
    core = re.sub(rf"(?:[\s,.]+{_SUFFIX})+\.?$", "", company.strip(), flags=re.I)
    before = re.split(r"[.;\n]", re.sub(rf"\b{re.escape(core)}\b(?:[\s,.]+{_SUFFIX}\b)*", " ", text[: match.start()], flags=re.I))[-1]
    after = re.split(r"[,.;\n]|\bwhile\b|\bwith\b|\bas\b", text[match.end():])[0]  # "fell 70% in the Americas, ..."
    return not _ONE_PART.search(f"{before} {match['between']} {after}") and not _FUTURE.search(f"{before} {match['between']}")


def _own(facts: list[Fact], sources: dict[str, SourceInfo], company: str) -> list[Fact]:
    """The company's own figures from its own or official documents, the best first."""
    return sorted((fact for fact in facts if fact.value is not None and fact.period_start and fact.period_end and fact.scope == "group" and fact.basis == "actual" and fact.status != "disagrees" and sources.get(fact.id, SourceInfo("D")).tier in ("A", "B") and same_company(fact.company, company)),
                  key=lambda fact: _rank(fact, sources, frozenset()))


def payouts(own: list[Fact]) -> list[Finding]:
    """Dividends and share buybacks above the cash that the business made in the same months, for the newest period that shows both."""
    spans = sorted({(fact.period_end, fact.period_start) for fact in own if fact.item == "operating_cash_flow"}, key=lambda span: (span[0], span[1]), reverse=True)
    for end, start in spans:
        held = {item: next((fact for fact in own if fact.item == item and (fact.period_start, fact.period_end) == (start, end)), None) for item in ("operating_cash_flow", "dividends_and_distributions", "dividends_paid", "share_buybacks")}
        flow, dividends, bought = held["operating_cash_flow"], held["dividends_and_distributions"] or held["dividends_paid"], held["share_buybacks"]
        parts = [fact for fact in (dividends, bought) if fact and fact_amount(fact) and code(fact.currency) == code(flow.currency)]
        if not parts:
            continue
        paid, made = sum(abs(fact_amount(fact)) for fact in parts), fact_amount(flow)
        if paid <= max(made, Decimal(0)):
            return []
        how = " and ".join(f"{'dividends' if fact is dividends else 'share buybacks'} of {say(abs(fact_amount(fact)), code(fact.currency))}" for fact in parts)
        made_words = f"more than its operating cash flow of {say(made, code(flow.currency))}" if made > 0 else f"while its operations used {say(abs(made), code(flow.currency))} of cash"
        return [make_finding("event", parts[0].id, "payouts-above-cash", "short_term_cash", "low", f"In the {when_words(flow)} the company paid its shareholders {how}, {made_words}. {LISTED}", counts=False)]
    return []


def sales_falls(facts: list[Fact], own: list[Fact], sources: dict[str, SourceInfo], documents: dict[str, Document], company: str) -> list[tuple[Fact, Decimal, str, date]]:
    """Each fall in the whole company's sales since the last full year: (fact, the smallest fall, in words, day)."""
    closed = max((fact.period_end for fact in own if _is_year(fact) and fact.item in ("revenue", "net_profit", "operating_cash_flow")), default=None)
    if closed is None:
        return []
    found = []
    for now in (fact for fact in own if fact.item in ("revenue", "quarter_revenue") and not _is_year(fact) and fact.period_end > closed):
        before = next((fact for fact in own if fact.item == now.item and 350 <= (now.period_end - fact.period_end).days <= 380 and abs((fact.period_end - fact.period_start).days - (now.period_end - now.period_start).days) <= 4 and code(fact.currency) == code(now.currency)), None)
        if before and fact_amount(before) > 0 and (fall := 1 - fact_amount(now) / fact_amount(before)) > 0:
            found.append((now, fall, f"{fall * 100:.0f}%", now.period_end))
    for fact in facts:
        source = sources.get(fact.id, SourceInfo("D"))
        day = fact.period_end if fact.period_end and source.published_on and fact.period_end <= source.published_on else source.published_on or fact.period_end
        if fact.value is not None or source.tier not in ("A", "B", "C") or not same_company(fact.company, company) or day is None or day <= closed or fact.basis != "actual":
            continue
        for match in _FALL.finditer(fact.text_value or ""):
            if match["low"] not in fact.quote or not _whole_company(fact.text_value, match, company):
                continue
            low, high = sorted((Decimal(match["low"]), Decimal(match["high"] or match["low"])))
            if 0 < low <= high <= 100:
                found.append((fact, low / 100, f"{low:f}%" if low == high else f"{low:f}% to {high:f}%", day))
    return found


def worse_than_stress(falls: list[tuple[Fact, Decimal, str, date]]) -> list[Finding]:
    """The stress test takes a fixed share off EBITDA. Profit mostly falls by more than sales, so a fall in sales of that size is already worse than the test."""
    severe = -Decimal(config()["stress"]["severe"]["ebitda_change"])
    bad = [one for one in falls if one[1] >= severe]
    if not bad:
        return []
    fact, _, words, day = max(bad, key=lambda one: (one[3], one[1]))
    return [make_finding("event", fact.id, "sales-fall-above-stress", "recent_events", "low", f"Sales fell {words} from a year earlier in the newest figures we have ({day.day} {day:%B %Y}). Our severe case takes only {severe * 100:.0f}% off EBITDA, so it doesn't show what a fall like this would do to repayment. {LISTED}", counts=False)]


def suppliers(facts: list[Fact], sources: dict[str, SourceInfo], company: str) -> list[Finding]:
    """Purchases from the largest supplier, or the five largest, above the share at which one customer counts as too much (L11)."""
    limit = Decimal(config()["levels"]["L11"]["healthy"]) * 100
    best: tuple[int, Fact, str] | None = None
    for fact in facts:
        if sources.get(fact.id, SourceInfo("D")).tier not in ("A", "B") or not same_company(fact.company, company) or not re.search(r"supplier", f"{fact.text_value} {fact.quote}", re.I):
            continue
        text = " ".join(f"{fact.text_value or ''} . {fact.quote}".split())
        one = re.search(rf"\blargest (?:single )?supplier\b(?!s)[^.%]{{0,80}}?(?:\.\d|[^.%]){{0,20}}?{_SHARE}", text, re.I)
        five = re.search(rf"\b(?:five|top five|5) (?:largest |biggest )?suppliers\b[^.%]{{0,90}}?{_SHARE}", text, re.I)
        if not one or not limit < Decimal(one[1]) <= 100 or re.search(r"less than|below|under|not (?:more|exceed)", one[0], re.I):
            continue
        rest = f", and the five largest for {five[1]}%" if five and Decimal(one[1]) <= Decimal(five[1]) <= 100 and not re.search(r"less than|below|under", five[0], re.I) else ""
        newest = (fact.period_end or date.min).toordinal()
        if best is None or (newest, bool(rest)) > (best[0], "five" in best[2]):
            best = newest, fact, f"The largest supplier accounted for {one[1]}% of purchases{rest}. If it stops delivering, sales can stop too. {LISTED}"
    return [make_finding("event", best[1].id, "supplier-reliance", "customer_reliance", "low", best[2], counts=False)] if best else []


def listed_pressure(facts: list[Fact], sources: dict[str, SourceInfo], documents: dict[str, Document], company: str) -> list[Finding]:
    own = _own(facts, sources, company)
    return [*worse_than_stress(sales_falls(facts, own, sources, documents, company)), *payouts(own), *suppliers(facts, sources, company)]


__all__ = ["listed_pressure", "payouts", "sales_falls", "suppliers", "worse_than_stress"]
