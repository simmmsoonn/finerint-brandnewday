"""Keeps the words about a ratio true to the ratio. Code knows which amounts it was made from, the Decision agent often takes others.

In a live report a quick ratio of June 2026 was explained with the amounts of December 2025, which give another result. And a reason named
"HK$18,956 million of borrowings" without its date.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Mapping

from ..rules.figures import Fig, fact_amount
from ..schemas import Decision, Fact, Finding, Ratio
from ..settings import figure_names
from .chat import _CURRENCIES, _FIGURE, _SCALE_WORDS, _YEAR_AHEAD, Figure, _figures, _names_period, _parts, _rounds_to, day, money

_NAMES = {"short_term": "short-term", "long_term": "long-term", "due_12m": "due within 12 months", "noncurrent": "due later", "ebitda": "EBITDA", "amortisation": "and amortisation", "unrestricted": ""}
_SHOWN = {"owner_loans": "money owed to owners or directors", "cash_unrestricted": "cash", "customer_advances": "customers' advances", "principal_due_12m": "principal due within 12 months", "undrawn_committed_lines": "unused bank lines"}


def _name(item: str) -> str:
    if item in _SHOWN:
        return _SHOWN[item]
    for part, words in _NAMES.items():
        item = item.replace(part, words)
    return " ".join(item.replace("_", " ").split())


def _when(start: date | None, end: date) -> str:
    """"at 30 June 2026", "in 2025" or "from 1 January 2026 to 30 June 2026"."""
    if start is None:
        return f"at {day(end)}"
    return f"in {end.year}" if (start.month, start.day, end.month, end.day) == (1, 1, 12, 31) and start.year == end.year else f"from {day(start)} to {day(end)}"


def _shown(amount: Fig, currency: str | None) -> str:
    return money(amount.value, {"HKD": "HK$", "USD": "US$"}.get(currency or "", currency)).replace("$ ", "$")


@dataclass(frozen=True)
class Made:
    """One amount that a ratio was calculated from."""
    item: str
    amount: Fig
    currency: str | None
    start: date | None
    end: date
    twelve_months: bool = False  # A year, plus the newest part of a year, less the same part before

    @property
    def when(self) -> str:
        return f"in the 12 months to {day(self.end)}" if self.twelve_months else _when(self.start, self.end)


def made_from(ratio: Ratio, facts: Mapping[str, Fact]) -> list[Made]:
    grouped: dict[str, list[Fact]] = {}
    for fact_id in ratio.input_fact_ids:
        fact = facts.get(fact_id)
        if fact is not None and fact.value is not None and fact.unit == "currency" and fact.period_end is not None:
            grouped.setdefault(fact.item, []).append(fact)
    found = []
    for item, held in grouped.items():
        held.sort(key=lambda fact: fact.period_end, reverse=True)
        if len(held) == 3 and all(fact.period_start for fact in held) and len({fact.currency for fact in held}) == 1:
            now, year, before = held
            if (year.period_end - year.period_start).days >= 350 and 350 <= (now.period_end - before.period_end).days <= 380:
                found.append(Made(item, Fig(fact_amount(year) + fact_amount(now) - fact_amount(before)), now.currency, before.period_end + timedelta(days=1), now.period_end, True))
                continue
        found += [Made(item, Fig(fact_amount(fact)), fact.currency, fact.period_start, fact.period_end) for fact in held]
    return found


def in_words(ratio: Ratio, facts: Mapping[str, Fact]) -> str:
    """The amounts behind a ratio, by date. For the Decision agent, and for a reason of which nothing else is left."""
    by_time: dict[str, list[str]] = {}
    for made in made_from(ratio, facts):
        by_time.setdefault(made.when, []).append(f"{_name(made.item)} {_shown(made.amount, made.currency)}")
    return " ".join(f"{when[0].upper()}{when[1:]}: {', '.join(listed)}." for when, listed in by_time.items())


def _amounts(text: str) -> list[Figure]:
    """Amounts of money in a text. Not multiples, percentages, years or counts."""
    return [figure for figure in _figures(text) if figure.unit in _SCALE_WORDS or (figure.currency and figure.value >= 1000)]


def _is(amount: Fig, currency: str | None, figure: Figure) -> bool:
    if figure.currency and currency and _CURRENCIES.get(currency.upper(), currency) != figure.currency:
        return False
    return _rounds_to(amount.value / _SCALE_WORDS[figure.unit] if figure.unit in _SCALE_WORDS else amount.value, figure)


_MONEY = r"(?:HK\$|US\$|\$|RMB|HKD|USD)?\s?[\d.,]*\d(?:\s(?:billion|million|thousand))?"
_CHANGED = re.compile(rf"\bfrom\s*$|\bfrom\s+{_MONEY}[^.;]{{0,30}}?\bto\s*$", re.I)  # Right before an amount: "rose from 9,120 to 11,654" is about two years
_COMPARED = re.compile(r"\ba year (earlier|before|ago)\b|\b(same|prior|previous|last) (period|half(-year)?|quarter|year|six months|three months|nine months)\b", re.I)  # It sets two periods side by side, so one date for the whole sentence would be wrong
_DEBT = (("short_term_debt", "short_term_borrowings"), ("long_term_debt", "long_term_borrowings"))


class Amounts:
    """The amounts that the report's ratios stand on, to bring a text that names older ones up to the same date."""

    def __init__(self, ratios: Iterable[Ratio], facts: Iterable[Fact], as_of: date):
        kinds = figure_names()
        self.facts = [fact for fact in facts if fact.value is not None and fact.unit == "currency" and fact.period_end and fact.period_end <= as_of and fact.item in kinds and fact.item not in _YEAR_AHEAD and fact.scope == "group"]
        by_id = {fact.id: fact for fact in self.facts}
        self.now: dict[str, Made] = {}
        for ratio in ratios:
            if ratio.case_name == "base" and ratio.variant == "main":
                for made in made_from(ratio, by_id):
                    if made.item not in self.now or made.end > self.now[made.item].end:
                        self.now[made.item] = made
        for one, two in _DEBT:  # The same debt under two names
            if held := self.now.get(one) or self.now.get(two):
                self.now.setdefault(one, held)
                self.now.setdefault(two, held)
        short, long = self.now.get(_DEBT[0][0]), self.now.get(_DEBT[1][0])
        if short and long and short.end == long.end and short.currency == long.currency:
            self.now["total_debt_reported"] = Made("total_debt_reported", short.amount + long.amount, short.currency, None, short.end)

    def _newer(self, fact: Fact) -> Made | None:
        """What the ratios use in place of this amount. Only for the one just before it: an amount of an earlier year is about that year."""
        now = self.now.get(fact.item)
        if now is None or fact.period_end >= now.end or _is(now.amount, now.currency, Figure("", abs(fact_amount(fact)), Decimal(1), "", None)):
            return None
        same = [other.period_end for other in self.facts if other.item == fact.item and other.period_end < now.end and bool(other.period_start) == bool(fact.period_start) and (not fact.period_start or (other.period_end - other.period_start).days >= 350)]
        return now if same and fact.period_end == max(same) else None

    def true(self, text: str, only: set[str] | None = None) -> tuple[str, bool]:
        """The text with its amounts at the date of the ratios, or dated where they have to stay. False if an amount isn't one of `only`, the figures of one ratio."""
        made, known = [], True
        for part in _parts(text):
            done, place, used, undated = "", 0, {}, {}
            for match in _FIGURE.finditer(part):
                found = _amounts(match.group(0))
                if not found:
                    continue
                figure = found[0]
                fits = [fact for fact in self.facts if _is(Fig(abs(fact_amount(fact))), fact.currency, figure)]
                fits = [fact for fact in fits if only and fact.item in only] or fits
                sure = bool(only and fits and all(fact.item in only for fact in fits)) or len(str(figure.value).replace(".", "").strip("0")) >= 3  # "240 million" fits many facts, but only one of this ratio
                change = bool(_CHANGED.search(part[:match.start()]))
                current = [held for held in self.now.values() if _is(held.amount, held.currency, figure)]
                named = bool(_COMPARED.search(part)) or any(_names_period(part, fact.period_start, fact.period_end) for fact in fits) or any(_names_period(part, None, held.end) for held in current)
                newer = {} if change or named or current or not sure else {(held.item, held.end): held for fact in fits if (held := self._newer(fact))}
                targets = {held.amount.value for held in newer.values()}
                stop = match.start() + len(match.group(0).rstrip(" ,"))
                if len(targets) == 1:
                    held = next(iter(newer.values()))
                    known = known and (only is None or held.item in only)
                    done, place = f"{done}{part[place:match.start()]}{_like(held.amount, match.group(0).rstrip(' ,'), figure)}", stop
                    used[held.when] = None
                    continue
                if only is not None and not named and not any(held.item in only for held in current) and not (change and any(fact.item in only for fact in fits)):
                    known = False
                periods = {(fact.period_start, fact.period_end) for fact in fits}
                if not named and not current and len(periods) == 1 and sure:
                    undated[_when(*next(iter(periods)))] = None
                elif current and not named:
                    used[current[0].when] = None
            line = done + part[place:]
            notes = [*used, *undated]
            if notes and re.search(r"\d", line):
                words = " and ".join(dict.fromkeys(re.sub(r"^(in|from) ", "for ", note) for note in notes))
                end = re.search(r"[.;]?\s*$", line)
                line = f"{line[:end.start()]} (figures {words}){end.group(0)}"
            made.append(line.strip())
        return " ".join(made), known


def _like(amount: Fig, written: str, figure: Figure) -> str:
    """Another amount in the same form: "HK$11,654 million" becomes "HK$11,464 million", and "18.96 billion" becomes "17.95 billion"."""
    value = (amount.value / _SCALE_WORDS[figure.unit] if figure.unit in _SCALE_WORDS else amount.value).quantize(figure.places, ROUND_HALF_UP)
    return re.sub(r"\d[\d,]*(?:\.\d+)?", f"{value:,f}", written, count=1)


def explained(reason: str, ratio: Ratio, facts: Mapping[str, Fact], amounts: Amounts) -> str:
    """The agent's reason with the amounts that the ratio was made from. A sentence with any other amount is left out."""
    items = {made.item for made in made_from(ratio, facts)}
    items |= {other for pair in _DEBT for other in pair if items & set(pair)} | ({"total_debt_reported"} if items & set(_DEBT[1]) else set()) if items else set()
    if not items:
        return reason
    kept = [line for part in _parts(reason) for line, known in [amounts.true(part.strip(), items)] if known]
    if kept and len(kept) < len(_parts(reason)) and re.match(r"(this|that|these|those|it|they|both|the same)\b", kept[0], re.I):
        kept = kept[1:]  # Its subject was in a sentence that is gone
    lost = len(kept) < len(_parts(reason)) and not any(_amounts(line) for line in kept)
    return " ".join([*kept, *([in_words(ratio, facts)] if lost or not kept else [])]).strip() or reason


def truthful(decision: Decision, findings: list[Finding], ratios: list[Ratio], facts: list[Fact], as_of: date) -> Decision:
    """The decision with every explanation checked against the figures behind it. No answer, level or verdict changes."""
    by_id, by_ratio, by_fact = {finding.id: finding for finding in findings}, {ratio.id: ratio for ratio in ratios}, {fact.id: fact for fact in facts}
    amounts = Amounts(ratios, facts, as_of)
    judgements = []
    for judgement in decision.judgements:
        finding = by_id.get(judgement.finding_id)
        ratio = by_ratio.get(finding.source_id) if finding and finding.source_type == "ratio" else None
        reason = explained(judgement.reason, ratio, by_fact, amounts) if ratio else amounts.true(judgement.reason)[0] if finding and finding.source_type == "trend" else judgement.reason
        judgements.append(judgement.model_copy(update={"reason": reason}))
    true = lambda texts: [true_ratios(amounts.true(text)[0], ratios) for text in texts]  # noqa: E731
    return decision.model_copy(update={"judgements": [judgement.model_copy(update={"reason": true_ratios(judgement.reason, ratios)}) for judgement in judgements], "reasons_for": true(decision.reasons_for), "reasons_against": true(decision.reasons_against)})


def true_ratios(text: str, ratios: list[Ratio]) -> str:
    """A ratio has one value everywhere. A live run called interest cover 13.2x in the reasons and 15.97x in the report.

    Only a multiple that no ratio has is changed, and only right after the name of one ratio. Any other figure is left alone.
    """
    shown = [ratio for ratio in ratios if ratio.value is not None and ratio.display.endswith("x")]
    for ratio in sorted((ratio for ratio in shown if ratio.case_name == "base" and ratio.variant == "main"), key=lambda ratio: -len(ratio.name)):
        # Not inside a longer name: "interest cover" in "EBITDA interest cover"
        longer = [other.name for other in shown if other.name != ratio.name and other.name.casefold().endswith(ratio.name.casefold())]
        before = "".join(f"(?<!{re.escape(name[: -len(ratio.name)])})" for name in longer)
        pattern = re.compile(rf"({before}\b{re.escape(ratio.name)}\b[^.;,\d]{{0,24}}?)(\d+(?:\.\d+)?)(x\b| times\b)", re.I)

        def right(match: re.Match) -> str:
            said, places = Decimal(match[2]), max(0, -Decimal(match[2]).as_tuple().exponent)
            same = any(Decimal(other.value).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP) == said for other in shown if other.code == ratio.code)  # Another ratio's value under this name is wrong too
            change = re.search(r"\bfrom\b", match[1], re.I) or re.match(r"\s*(in|for|at)?\s*(the year to )?[^.;]{0,20}?(20\d\d|a year (earlier|before|ago)|last year|to \d)", text[match.end():], re.I)  # The value of another year stays
            if change and (year := re.match(r"\s*(?:in|for|at)\s[^.;]{0,20}?(20\d\d)", text[match.end():])) and year[1] in ratio.period:
                change = None  # It names the year that the ratio is for
            return match[0] if same or change or re.search(r"\b(above|below|over|under|least|most|limit|minimum|maximum|needs?|than)\b", match[1], re.I) else f"{match[1]}{ratio.display[:-1]}{match[3]}"
        text = pattern.sub(right, text)
    return text
