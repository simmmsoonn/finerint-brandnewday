"""Which facts each section of the report gets, in order of importance, and the key facts that no report may leave out. All of it is code.

A live run had 158 facts, and the writer saw the first 130 in the order they were saved. The dividend, the earnings per share and a negative
free cash flow never reached the text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from ..rules.changes import Change, latest_changes, say
from ..rules.figures import SourceInfo, _is_year, code, fact_amount, same_company
from ..rules.prices import AUTOMATIC, price_origin, price_problem
from ..rules.prices import say as day_words
from ..rules.shares import priced_count
from ..schemas import Case, Conflict, Document, Fact, Finding, Ratio, Report, Sentence
from ..settings import config, figure_names
from .formats import takes_ratio

if TYPE_CHECKING:
    from .context import Context

_TIERS = {"A": 0, "B": 1, "C": 2, "D": 3}


def changes_of(facts: list[Fact], documents: dict[str, Document], company: str, company_type: str = "ordinary") -> list[Change]:
    """What changed since the last annual accounts. documents: page ID -> its document."""
    return latest_changes(facts, {fact.id: SourceInfo(documents[fact.page_id].tier, documents[fact.page_id].published_on) for fact in facts if fact.page_id in documents}, company, company_type)


@dataclass
class Choice:
    """The facts in order of importance, and for each one the same figure in other sources."""
    facts: list[Fact]
    twins: dict[str, list[str]]


def rank_facts(facts: list[Fact], documents: dict[str, Document], findings: list[Finding], ratios: list[Ratio], changes: list[Change], first: set[str] | None = None) -> Choice:
    """First what the decision rests on, then High and Warning results, then what changed since the accounts, then the newest. No fact is lost: one that says the same as another is kept as its twin."""
    made = {ratio.id: ratio for ratio in ratios}
    decides, warns = set(), set()
    for finding in findings:
        behind = {finding.source_id, *(made[finding.source_id].input_fact_ids if finding.source_id in made else ())}
        (decides if finding.severity_after in ("critical", "high") else warns).update(behind)
    used = {fact_id for ratio in ratios if ratio.case_name == "base" and ratio.variant == "main" for fact_id in ratio.input_fact_ids}
    moved = {fact_id for change in changes for fact_id in change.facts}

    def place(fact: Fact) -> tuple:
        document = documents.get(fact.page_id)
        newest = fact.period_end or (document.published_on if document else None)
        step = 0 if fact.id in (first or ()) else 1 if fact.id in decides else 2 if fact.id in warns or fact.event_rule else 3 if fact.id in moved else 4 if fact.id in used else 5
        return step, -(newest.toordinal() if newest else 0), _TIERS[document.tier] if document else 3

    ordered, twins = sorted(facts, key=place), {}
    kept: list[Fact] = []
    seen: dict[tuple, Fact] = {}
    for fact in ordered:
        key = (fact.company.casefold(), fact.item, fact.period_start, fact.period_end, fact_amount(fact), code(fact.currency)) if fact.value is not None else None
        if key and key in seen:
            best = seen[key]
            if documents.get(fact.page_id) and _TIERS[documents[fact.page_id].tier] < _TIERS[documents[best.page_id].tier] and fact.id not in decides | warns | moved | used | (first or set()) and best.id not in decides | warns | moved | used:
                kept[kept.index(best)], seen[key] = fact, fact  # The better source stands for both
                best, fact = fact, best
                twins[best.id] = twins.pop(fact.id, [])
            twins.setdefault(best.id, []).append(fact.id)
            continue
        if key:
            seen[key] = fact
        kept.append(fact)
    return Choice(kept, twins)


def must_appear(findings: list[Finding], ratios: list[Ratio], changes: list[Change]) -> set[str]:
    """The facts behind every Critical and High finding, and the newer figures that are worse. They stand in the report even if a section is full."""
    made, needed = {ratio.id: ratio for ratio in ratios}, set()
    for finding in findings:
        if finding.severity_after in ("critical", "high"):
            needed.update([finding.source_id, *(made[finding.source_id].input_fact_ids if finding.source_id in made else ())])
    return needed | {fact_id for change in changes if change.worse for fact_id in change.facts}


def for_section(section: dict[str, Any], choice: Choice, conflicts: list[Conflict], changes: list[Change], findings: list[Finding], ratios: list[Ratio]) -> list[Fact]:
    """The facts that one section may use, best first (config/report_formats.yaml). Every other fact is in the appendix."""
    fought = {fact_id for conflict in conflicts for fact_id in conflict.fact_ids}
    if section["key"] == "contradictions":
        return [fact for fact in choice.facts if fact.id in fought]
    if section["key"] == "decision_summary":
        return choice.facts[:60]
    needed = must_appear(findings, ratios, changes) if section.get("must") or section.get("main") else set()
    if section.get("ratios"):  # A ratio can only be explained with the amounts it was made from
        needed = needed | {fact_id for ratio in ratios if ratio.case_name == "base" and ratio.variant == "main" and takes_ratio(section, ratio) for fact_id in ratio.input_fact_ids}
    questions, items = set(section.get("questions", [])), section.get("items")

    def fits(fact: Fact) -> bool:
        if fact.id in needed:
            return True
        if fact.value is not None and items and re.fullmatch(items, fact.item):
            return True
        # A figure with a name of its own that no list knows, such as a market share, goes with the words of its question
        loose = fact.value is None or fact.item not in figure_names()
        return loose and (fact.question_id in questions or (section.get("main", False) and fact.question_id.startswith("USER")))
    return [fact for fact in choice.facts if fits(fact)][:80]


# ------------------------------------------------------------------ key facts
def _name(item: str) -> str:
    words = {"earnings_per_share": "Diluted earnings per share", "cet1_ratio": "CET1 ratio", "dividend_per_share": "Dividend per share", "total_debt_reported": "Total debt", "cash_unrestricted": "Cash", "monthly_net_burn": "Net cash burned per month"}
    return words.get(item) or f"{item[:1].upper()}{item[1:].replace('_', ' ')}"


def _amount(fact: Fact) -> str:
    value = fact_amount(fact)
    if fact.unit == "percent":
        return f"{(value * 100).normalize():f}%"
    kind = figure_names().get(fact.item, {}).get("kind")
    return f"{fact.currency or ''} {fact.value}".strip() if kind == "price" else f"{(value * 100).normalize():f}%" if kind == "rate" else say(value, code(fact.currency))


def _period(fact: Fact) -> str:
    if fact.period_end is None:
        return ""
    if fact.period_start is None:
        return f" at {day_words(fact.period_end)}"
    return f" in the year to {day_words(fact.period_end)}" if _is_year(fact) else f" from {day_words(fact.period_start)} to {day_words(fact.period_end)}"


def whole(text: str) -> str:
    return f"{text.strip().rstrip('. ')}."


def in_words(fact: Fact) -> str:
    """A stored fact as one sentence: its own checked words, or its name, amount and period."""
    if fact.value is None:
        return whole(fact.text_value or fact.quote[:300])
    if fact.item == "debt_due_by_year" and fact.period_end:  # "Debt due by year was 351 million at 30 September 2027" told nobody when it is due
        return f"{_amount(fact)} of debt falls due in the 12 months to {fact.period_end.day} {fact.period_end:%B %Y}."
    return f"{_name(fact.item)} was {_amount(fact)}{_period(fact)}."


def key_lines(case: Case, facts: list[Fact], documents: dict[str, Document], ratios: list[Ratio], report: Report) -> list[dict[str, Any]]:
    """A sentence for each key fact that the written sections don't mention, and for each one that wasn't found."""
    cited = {fact_id for section in report.sections for sentence in section.sentences for fact_id in sentence.fact_ids}
    text = " ".join(sentence.text for section in report.sections if section.key not in ("coverage", "sources") for sentence in section.sentences)
    used = {fact_id for ratio in ratios if ratio.case_name == "base" for fact_id in ratio.input_fact_ids}
    mine = [fact for fact in facts if fact.value is not None and fact.scope == "group" and fact.page_id in documents and documents[fact.page_id].tier != "D" and same_company(fact.company, case.company.legal_name)]
    lines = []
    for group in config()["report_facts"].get(case.goal, {}).get(case.company_type, []):
        found = [fact for fact in mine if fact.item in group]
        if not found:
            lines.append({"text": f"Not found: {_name(group[0])[:1].lower() + _name(group[0])[1:] if group[0] != 'cet1_ratio' else 'CET1 ratio'}.", "facts": []})
            continue
        best = min(found, key=lambda fact: (group.index(fact.item), fact.id not in used, fact.period_start is not None and not _is_year(fact), -(fact.period_end.toordinal() if fact.period_end else 0), _TIERS[documents[fact.page_id].tier]))
        if {fact.id for fact in found} & cited or re.sub(r"[()]", "", best.value).lstrip("-") in text:
            continue
        lines.append({"text": f"{_name(best.item)} was {_amount(best)}{_period(best)}.", "facts": [best.id]})
    return lines


def price_lines(case: Case, facts: list[Fact], documents: dict[str, Document], shares: str | None = None) -> list[str]:
    """The share price with its currency, date and source, and how current it is. shares: the number in the newest report, as the plan page shows it."""
    intake = case.intake
    if case.goal != "equity":
        return []
    if intake.share_price:
        when = f" at {day_words(intake.share_price_date)}" if intake.share_price_date else ""
        late = price_problem(intake.share_price_date, case.as_of_date) if intake.share_price_date else "Its date wasn't given"
        count = next((fact for fact in sorted(facts, key=lambda fact: -(fact.period_end.toordinal() if fact.period_end else 0)) if fact.item in ("shares_outstanding", "shares_diluted") and fact.value and fact.page_id in documents and documents[fact.page_id].tier != "D" and same_company(fact.company, case.company.legal_name)), None)
        sources = {fact.id: SourceInfo(documents[fact.page_id].tier, documents[fact.page_id].published_on) for fact in facts if fact.page_id in documents}
        number = Decimal(shares) if shares else priced_count(fact_amount(count), documents[count.page_id].published_on, facts, sources, intake, case.company.legal_name, case.as_of_date) if count else None
        whole = [f"At this price the whole company is worth about {say(Decimal(intake.share_price) * number, intake.share_price_currency)}. If that looks wrong, check the price for a typing mistake."] if number else []
        return [f"The share price used is {intake.share_price_currency or ''} {intake.share_price}{when}, {price_origin(intake.share_price_source)}.".replace("  ", " "), *whole, *([f"{late}."] if late else []), "The return changes if the price changes." if intake.share_price_source in AUTOMATIC else "The share price was entered by the user and wasn't checked by our AI agent. The return changes if the price changes."]
    found = next((fact for fact in sorted(facts, key=lambda fact: -(fact.period_end.toordinal() if fact.period_end else 0)) if fact.item == "share_price" and fact.value and fact.page_id in documents and documents[fact.page_id].tier != "D"), None)
    if found is None:
        return ["No share price was given, so we can't work out a return or target price."]
    late = price_problem(found.period_end, case.as_of_date)
    return [f"{late}."] if late else []


# ------------------------------------------------------------------ checks across the report
_UP, _DOWN = re.compile(r"\b(rose|risen|grew|grown|increased|climbed|up from|higher than|improved)\b", re.I), re.compile(r"\b(fell|fallen|dropped|declined|decreased|shrank|down from|lower than)\b", re.I)


def wrong_direction(text: str, cited: list[Fact]) -> str | None:
    """"Revenue rose" over two cited figures that fell. Only for a sentence about one figure at two dates, so it is never a guess."""
    dated = [fact for fact in cited if fact.value is not None and fact.period_end]
    up, down = bool(_UP.search(text)), bool(_DOWN.search(text))
    if len(dated) != 2 or len({(fact.item, fact.company, code(fact.currency)) for fact in dated}) != 1 or up == down:
        return None
    old, new = sorted(dated, key=lambda fact: fact.period_end)
    if old.period_end == new.period_end or fact_amount(old) == fact_amount(new) or (old.period_start is None) != (new.period_start is None):
        return None
    if old.period_start and abs((old.period_end - old.period_start).days - (new.period_end - new.period_start).days) > 8:
        return None  # A year and a half-year
    # A loss that gets smaller can be called either
    if fact_amount(old) < 0 or fact_amount(new) < 0 or re.search(r"\b(loss|deficit|outflow)\b", text, re.I):
        return None
    rose = fact_amount(new) > fact_amount(old)
    return None if rose == up else f"The cited figures {'rose' if rose else 'fell'}, from {_amount(old)} to {_amount(new)}"


def explained_twice(report: Report) -> dict[str, list[Sentence]]:
    """Sentences that explain the same figures as a sentence of an earlier section. The summary may repeat the main reasons."""
    seen: list[tuple[set[str], frozenset[str]]] = []
    again: dict[str, list[Sentence]] = {}
    for section in report.sections:
        if section.key in ("decision_summary", "coverage", "sources", "actions"):
            continue
        for place, sentence in enumerate(section.sentences):
            figures, cites = set(re.findall(r"\d[\d,]*\.\d+|\d{1,3}(?:,\d{3})+", sentence.text)), frozenset([*sentence.fact_ids, *sentence.ratio_ids])
            if sentence.kind != "fact" or not figures or not cites or sentence.cells:  # A row of a table stands for itself
                continue
            following = section.sentences[place + 1] if place + 1 < len(section.sentences) else None
            leads = following is not None and following.kind == "judgement"  # The next sentence says what this one means, and would hang in the air without it
            if any(figures <= before and cites <= known for before, known in seen) and not leads:
                again.setdefault(section.key, []).append(sentence)
            else:
                seen.append((figures, cites))
    return again


def fallback(section_key: str, facts: list[Fact], documents: dict[str, Document], report: Report) -> list[Fact]:
    """Facts in words that no section mentions yet, best first: they can stand in a section that lost its sentences. Their words were checked against their page."""
    cited = {fact_id for section in report.sections if section.key not in ("coverage", "sources") for sentence in section.sentences for fact_id in sentence.fact_ids}
    return [fact for fact in facts if fact.id not in cited and fact.text_value and fact.value is None and 30 <= len(fact.text_value) <= 400 and not re.match(r"(yes|no)\b", fact.text_value, re.I) and fact.page_id in documents and documents[fact.page_id].tier in ("A", "B") and fact.saved_by != "user"]


__all__ = ["Choice", "changes_of", "explained_twice", "fallback", "for_section", "in_words", "key_lines", "must_appear", "price_lines", "rank_facts", "whole", "wrong_direction"]


def context_documents(ctx: "Context") -> dict[str, Document]:
    from ..tools.records import page_sources

    return {page_id: source[0] for page_id, source in page_sources(ctx).items()}
