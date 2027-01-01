""""Still missing" has to be true. After each round and before the report, code closes gaps that a stored fact or file answers, and merges the ones about the same thing."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from ..rules.figures import same_company
from ..schemas import Fact, Gap
from ..settings import config, figure_names
from ..tools.records import page_sources

if TYPE_CHECKING:
    from .context import Context

_COMMON = {"with", "from", "that", "this", "their", "which", "have", "been", "were", "what", "company", "companys", "group", "latest", "newest", "recent", "full", "year", "years", "date", "dates", "figure", "figures", "total", "amount", "exact", "details",
           "information", "data", "source", "sources", "document", "documents", "report", "reports", "evidence", "confirmation", "confirmed", "stored", "found", "missing", "public", "listed", "such", "including", "other", "used", "note", "count", "number"}
_NOT_PUBLISHED = re.compile(r"^\s*(none|nothing|no (request|action|further \w+)|not) (is )?needed\b|\b(does not|doesn't|did not|didn't|do not|don't) (publish|disclose|report|give|state)\b|\bnot disclosed\b|\bno exact figure\b", re.I)
_OWN_REPORT = re.compile(r"\b(company'?s own )?(annual|interim)( and interim| and annual)? report\b(?!.{0,60}\b(page|note|section)\b)", re.I)


def words_of(text: str) -> set[str]:
    """The words that say what it is about. "pledged" and "pledge" are one word."""
    plain = re.findall(r"[a-z]{4,}", re.sub(r"['’]s\b", "", text.casefold().replace("_", " ")))
    return {re.sub(r"(ments?|ings?|ed|es|s|e)$", "", word)[:9] for word in plain if word not in _COMMON}


def _same(one: set[str], two: set[str]) -> bool:
    return bool(one and two) and len(one & two) >= min(2, len(one), len(two)) and len(one & two) / min(len(one), len(two)) >= 0.75


def _figure_named(item: str) -> str | None:
    """The figure that a gap is about, if it is named by its item name or by the words of the figure list."""
    kinds, plain = figure_names(), item.casefold().strip()
    name = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")
    return name if name in kinds else next((key for key, kind in kinds.items() if len(plain) > 12 and kind["text"].casefold().startswith(plain)), None)


def answered_by(gap: Gap, facts: list[Fact], strong: set[str]) -> Fact | None:
    """A stored fact that gives what this gap says is missing. facts: those of the company. strong: the IDs of facts from a source above Tier D."""
    usable = [fact for fact in facts if fact.id in strong]
    figure = _figure_named(gap.item)
    if figure and (found := next((fact for fact in usable if fact.item == figure), None)):
        return found
    wanted = words_of(gap.item)
    if len(wanted) < 2:
        return None
    number = figure or re.search(r"\b(number|count|percentage|share of|amount|how (much|many)|revenue from|size)\b", gap.item, re.I)
    for fact in usable:
        if fact.question_id != gap.question_id or (number and fact.value is None and not re.search(r"\b(no|none|not|nil|zero)\b", fact.text_value or "", re.I)):
            continue
        said = words_of(f"{fact.item} {fact.text_value or ''}")
        if len(wanted & said) / len(wanted) >= 0.75:
            return fact
    return None


def tidy_gaps(ctx: "Context") -> int:
    """Returns how many gaps were closed or merged."""
    from .crucial import needs, tried_before

    case, sources = ctx.case, page_sources(ctx)
    facts = [fact for fact in ctx.store.facts(ctx.case_id) if same_company(fact.company, case.company.legal_name)]
    strong = {fact.id for fact in facts if sources[fact.page_id][0].tier != "D"}
    texts = {question.id: question for question in ctx.store.questions(ctx.case_id)}
    reports = [need.title for need in needs(ctx.store, case, tried_before(ctx.store, case)) if need.key in ("annual_report", "interim_report")]
    own = words_of(case.company.legal_name) | words_of("audited published complete consolidated official")  # Any other word makes it about something in the report, or about a peer's report
    closed: list[str] = []
    kept: list[tuple[Gap, set[str]]] = []
    for gap in ctx.store.gaps(ctx.case_id):
        question = texts.get(gap.question_id)
        whole = question is not None and gap.item == question.text[:200]
        if whole and any(fact.question_id == gap.question_id and fact.id in strong for fact in facts) and question.status in ("verified", "single_source"):
            closed.append(gap.id)  # The whole question was called missing, and was answered later
            continue
        if not whole and _OWN_REPORT.search(gap.item) and not words_of(_OWN_REPORT.sub(" ", gap.item)) - own and gap.item not in reports:
            closed.append(gap.id)  # The report is here, or stands in the list under its own name
            continue
        if not whole and gap.reason != "not_disclosed" and answered_by(gap, facts, strong):
            closed.append(gap.id)
            continue
        about = words_of(gap.item)
        twin = next((other for other, words in kept if other.question_id == gap.question_id and other.item not in reports and gap.item not in reports and (_same(about, words) or (_figure_named(gap.item) is not None and _figure_named(gap.item) == _figure_named(other.item)))), None)
        if twin:
            closed.append(gap.id)
            continue
        kept.append((gap, about))
    ctx.store.remove_gaps(ctx.case_id, closed)
    for gap, _ in kept:
        if gap.reason == "not_found" and _NOT_PUBLISHED.search(gap.request):
            ctx.store.set_gap_reason(ctx.case_id, gap.id, "not_disclosed")
    return len(closed)


def in_order(gaps: list[Gap], critical: set[str], goal: str, company_type: str) -> list[Gap]:
    """What matters to the decision first: crucial reports and key figures, then critical questions. Record numbers and what nobody publishes come last."""
    key = {name for group in config()["key_figures"].get(goal, {}).get(company_type, []) for name in group}

    def rank(gap: Gap) -> int:
        if gap.reason == "not_disclosed" or re.search(r"\bLEI\b|registration number", gap.item, re.I):
            return 4
        if _OWN_REPORT.search(gap.item) or _figure_named(gap.item) in key or re.search(r"share price|\bpeers?\b|comparable", gap.item, re.I):
            return 0
        return 1 if gap.question_id in critical else 2
    return sorted(gaps, key=rank)
