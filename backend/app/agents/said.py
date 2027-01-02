"""Checks by code on one report sentence: the period, year, currency, company and name that stand beside a number.

The number itself is checked in writing.py. A live report had the right number with the wrong words: a three-month figure called six months.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from ..rules.figures import SCALES, D, code, fact_amount, same_company
from ..schemas import Fact, Ratio

_AMOUNT = re.compile(r"(?P<before>RMB|CNY|HK\$|US\$|HKD|USD|EUR|GBP|JPY|SGD|TWD|€|£|¥)?\s?(?<![\w.])(?P<number>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>%|billion|million|thousand|bn\b|mn\b|m\b|k\b)?(?:\s?(?P<after>RMB|CNY|HKD|USD|EUR|GBP|JPY|SGD|TWD)\b)?", re.I)
_SIZE = {"billion": "billion", "bn": "billion", "million": "million", "mn": "million", "m": "million", "thousand": "thousand", "k": "thousand"}
_MONEY = {"RMB": "CNY", "HK$": "HKD", "US$": "USD", "€": "EUR", "£": "GBP"}
_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\.?"
# "X million in 2025", "X million for the year to 31 March 2026". Words that only join a number to its own date
_ITS_YEAR = re.compile(rf"\s*(?:\)|,)?\s*(?:in|for|at|as at|on|during|by)\s+(?:the\s+)?(?:(?:full |financial |fiscal )?year\s*|FY\s?|end of\s+)?(?:(?:to|ended|ending)\s+)?(?:\d{{1,2}}\s+)?(?:{_MONTH}\s+)?(?:\d{{1,2}},\s+)?((?:19|20)\d\d)\b(?!\s*/)", re.I)
_LENGTHS = {3: r"(?:three|3)[- ]months?|(?<!a )(?<!one )(?<!per )quarter(?!ly)(?! of (?:the|its|all|sales|revenue|profit|cost|total))|Q[1-4]\b",
            6: r"(?:six|6)[- ]months?|half[- ]year|first half|second half|H[12]\b", 9: r"(?:nine|9)[- ]months?", 12: r"(?:twelve|12)[- ]months?|full[- ]year|year (?:to|ended|ending)|financial year|fiscal year|FY\s?\d"}
_AHEAD = r"(?:within|next|in the coming|over the coming|following|last|past)\s+(?:the\s+)?(?:next\s+)?$"
# Each measure with the words that name it. The longest match in a sentence wins, so "gross profit" isn't "profit"
_MEASURES = {"gross profit": r"gross profit", "operating profit": r"operating (?:profit|income|loss)|profit from operations|EBIT\b", "profit before tax": r"(?:profit|loss|income) before (?:income )?tax|pre-?tax profit", "net profit": r"net (?:profit|income|loss)|profit (?:for the (?:year|period)|attributable)|bottom line",
             "EBITDA": r"EBITDA", "operating cash flow": r"operating cash flow|cash (?:flow |generated |inflow |used )?(?:from|in) operat\w+|net cash (?:from|generated)", "free cash flow": r"free cash flow", "revenue": r"revenues?|turnover|net sales", "total assets": r"total assets", "total liabilities": r"total liabilities",
             "capital spending": r"capital (?:spending|expenditure)|capex"}
_ITEM = {"gross_profit": "gross profit", "operating_profit": "operating profit", "profit_before_tax": "profit before tax", "net_profit": "net profit", "net_profit_attributable": "net profit", "adjusted_ebitda": "EBITDA", "ebitda": "EBITDA", "operating_cash_flow": "operating cash flow", "free_cash_flow": "free cash flow",
         "revenue": "revenue", "total_assets": "total assets", "total_liabilities": "total liabilities", "capital_spending": "capital spending"}


def _rows(text: str, cited: list[Fact]) -> list[tuple[re.Match, list[Fact]]]:
    """Each amount in the sentence with the cited figures that it can be."""
    found = []
    for match in _AMOUNT.finditer(text):
        number, unit = match["number"].replace(",", ""), (match["unit"] or "").lower()
        value = D(number)
        if not unit and not match["before"] and not match["after"] and "." not in number and (value <= 31 or 1990 <= value <= 2100):
            continue
        places = Decimal(1).scaleb(value.as_tuple().exponent)
        factors = [SCALES[_SIZE[unit]]] if unit in _SIZE else [Decimal("0.01")] if unit == "%" else list(SCALES.values())
        same = lambda fact: any(abs(abs(fact_amount(fact)) / factor).quantize(places, ROUND_HALF_UP) == value for factor in factors if abs(fact_amount(fact)) / factor < Decimal(10) ** 18)  # noqa: E731
        if mine := [fact for fact in cited if fact.value is not None and same(fact)]:
            found.append((match, mine))
    return found


def months_of(fact: Fact) -> int | None:
    """The length of a figure's period in months. None for a balance, or if the start isn't known."""
    if not fact.period_start or not fact.period_end:
        return None
    return round(((fact.period_end - fact.period_start).days + 1) / 30.44)


def _named_lengths(text: str) -> set[int]:
    return {months for months, pattern in _LENGTHS.items() for match in re.finditer(pattern, text, re.I) if not re.search(_AHEAD, text[: match.start()], re.I)}


def wrong_period(text: str, cited: list[Fact]) -> str | None:
    """The sentence names one length of period, and the figure covers another one (R6)."""
    named = _named_lengths(text)
    if len(named) != 1:
        return None
    said = named.pop()
    for match, facts in _rows(text, cited):
        lengths = {months_of(fact) for fact in facts}
        if None in lengths or not lengths or any(abs(length - said) <= 1 for length in lengths):
            continue
        return f"{match.group(0).strip()} covers {sorted(lengths)[0]} months, from {facts[0].period_start} to {facts[0].period_end}, not {said} months"
    return None


def _years(fact: Fact) -> set[int]:
    days = [day for day in (fact.period_start, fact.period_end) if isinstance(day, date)]
    return {day.year for day in days}


def wrong_detail(text: str, cited: list[Fact], company: str) -> str | None:
    """The number is right, but the year, currency, company or name beside it belongs to another figure (A10)."""
    for match, facts in _rows(text, cited):
        shown = match.group(0).strip()
        dated = [fact for fact in facts if _years(fact)]
        if dated and len(dated) == len(facts) and (year := _ITS_YEAR.match(text, match.end())) and not any(int(year[1]) in _years(fact) for fact in dated):
            return f"{shown} is the figure for the period to {dated[0].period_end}, not for {year[1]}"
        sign = (match["before"] or match["after"] or "").upper()
        money = code(_MONEY.get(sign, sign if sign.isalpha() else ""))
        known = {code(fact.currency) for fact in facts if fact.currency}
        if money and known and len([fact for fact in facts if fact.currency]) == len(facts) and money not in known:
            return f"{shown} is in {' or '.join(sorted(known))} in its source"
        others = [fact for fact in facts if not same_company(fact.company, company)]
        if len(others) == len(facts) and not any(_names(fact.company, text) for fact in others):
            return f"{shown} is a figure of {others[0].company}. Name that company"
        if problem := _wrong_name(text, shown, facts):
            return problem
    return None


def _names(company: str, text: str) -> bool:
    """True if the text names the company by any word of its name that isn't a legal form."""
    words = [word for word in re.findall(r"[^\W\d_]{2,}", company) if word.casefold() not in {"limited", "ltd", "inc", "group", "holdings", "holding", "company", "co", "corp", "corporation", "plc", "the", "international", "and", "of"}]
    return not words or any(re.search(rf"(?<!\w){re.escape(word)}", text, re.I) for word in words)


def _wrong_name(text: str, shown: str, facts: list[Fact]) -> str | None:
    kinds = {_ITEM.get(fact.item) for fact in facts}
    if None in kinds:
        return None  # A figure without a fixed name, such as a segment's sales
    named = {name for name, pattern in _MEASURES.items() if re.search(rf"\b(?:{pattern})", text, re.I)}
    if not named or named & kinds:
        return None
    return f"{shown} is {' or '.join(sorted(kinds))} in its source, not {' or '.join(sorted(named))}"


_LEVEL = re.compile(r"\b(?:is|are|was|level|rated?|counts as|stays|remains|at)\s+(?:at\s+|a\s+)?(High|Warning|Healthy)\b(?!\s+(?:end|street))")


def wrong_level(text: str, ratios: list[Ratio]) -> str | None:
    """A sentence about one ratio that gives it another level than the rules did."""
    levels = {ratio.level for ratio in ratios if ratio.level}
    named = {match[1].lower() for match in _LEVEL.finditer(text)}
    if len(levels) == 1 and len(named) == 1 and not named & levels:
        return f"The level of this ratio is {levels.pop().capitalize()}, not {named.pop().capitalize()}"
    return None


__all__ = ["months_of", "wrong_detail", "wrong_level", "wrong_period"]
