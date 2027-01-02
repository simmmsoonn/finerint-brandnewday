"""A quick update: the person fills in what was missing, and the report is worked out again from the facts that are already stored.

Nothing is searched on the web again. Only files that were added since the last run are read. What a person types is kept as a page of its own,
so it has a source like everything else, and it is Tier D: something to show, never proof.
"""
from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..data.store import DuplicateDocument, OwnerStore
from ..schemas import Case, DecimalText, Gap, Question
from ..settings import checklist, config
from ..tools.records import page_sources, plan_rules
from .checking import confirm_events, confirm_passages, possible_differences, settle
from .common import as_json, case_facts, claims_to_test, prompt, warning_codes
from .crucial import refresh_without
from .intake import ASSUMPTIONS, NO_LOAN, stated_assumptions
from .models import ModelFailed, run_agent

if TYPE_CHECKING:
    from .context import Context


class Details(BaseModel):
    """Answers with a field of their own. What is left out stays as it was."""
    model_config = ConfigDict(extra="forbid")
    amount: DecimalText | None = None
    currency: str | None = Field(default=None, max_length=10)
    tenor_months: int | None = Field(default=None, ge=1, le=600)
    interest_rate: DecimalText | None = Field(default=None, description="A fraction: 0.06 is 6% a year")
    purpose: str | None = Field(default=None, max_length=500)
    facility_type: Literal["working_capital", "general", "equipment", "property"] | None = None
    repayment_source: str | None = Field(default=None, max_length=500)
    collateral: str | None = Field(default=None, max_length=500)
    guarantor: str | None = Field(default=None, max_length=500)
    share_price: DecimalText | None = None
    share_price_currency: str | None = Field(default=None, max_length=10)
    share_price_date: date | None = None
    share_price_source: str | None = Field(default=None, max_length=200)
    no_security: bool = Field(default=False, description="True if the borrower offers no security and no guarantee")


# How each answer is written on the page of answers, the question it belongs to, and the words of an assumption that it replaces.
_LINES: dict[str, tuple[str, str, str]] = {
    "amount": ("Loan amount", "LEN-1", r"loan amount|amount isn't known"), "tenor_months": ("Loan period in months", "LEN-1", r"loan period|tenor"), "interest_rate": ("Yearly interest rate of the loan", "LEN-1", r"interest rate"),
    "purpose": ("Purpose of the loan", "LEN-1", r"\bpurpose\b"), "facility_type": ("Type of loan", "LEN-1", r"(facility|loan) type|type of (loan|facility)|general (term )?loan is assumed"), "repayment_source": ("Source of repayment", "LEN-1", r"repayment source|source of repayment"),
    "collateral": ("Security offered", "LEN-6", r"\bsecurity\b|unsecured|collateral"), "guarantor": ("Guarantor", "LEN-6", r"guarantor|guarantee"), "share_price": ("Share price", "EQ-3", r"share price"),
}
_ASKS = {  # The words of a gap that a field answers. One gap can ask for several
    "amount": r"new_loan_amount|loan figures|loan terms|term sheet|\bamount\b", "tenor_months": r"new_loan_(years|tenor)|loan figures|loan terms|term sheet|\btenor\b|loan period", "interest_rate": r"new_loan_rate|loan figures|loan terms|term sheet|interest rate",
    "purpose": r"\bpurpose\b|use of (the )?(proceeds|funds|loan)", "repayment_source": r"repayment (source|plan)|source of repayment",
    "security": r"securit(y|ies)\b.*\b(offered|requested|proposed|for the (new )?(loan|facility))|guarant\w+ .*\boffered|guarantor|\bcollateral",
}


def fields_for(case: Case, gap: Gap) -> tuple[str, ...]:
    """The fields that fill a gap about the loan itself, or a share price. Empty for anything that needs words or a document."""
    if case.goal == "equity":
        return ("share_price",) if re.search(r"share price", gap.item, re.I) else ()
    about_the_loan = {rule["id"] for rule in checklist(case.goal) if rule.get("needs_loan_request")} if case.goal == "lender" else set()
    return tuple(field for field, words in _ASKS.items() if re.search(words, gap.item, re.I)) if gap.question_id in about_the_loan else ()


def _known(case: Case, field: str, no_security: bool) -> bool:
    return bool(case.intake.collateral or case.intake.guarantor or no_security) if field == "security" else getattr(case.intake, field) is not None


def can_update(store: OwnerStore, case: Case) -> bool:
    """Only a case that already has a decision. A run that stopped earlier has to research first."""
    decided = any(decision.final_draft_verdict for decision in store.decisions(case.id)) or unfinished_update(store, case.id) is not None  # A stop while the update decides has already cleared the old decision
    return case.stage in ("finished", "stopped", "failed") and decided and bool(store.questions(case.id))


def new_files(store: OwnerStore, case_id: str) -> list[str]:
    """Files that the person added after the last run ended, and that no update has read yet. Earlier ones were there for the research."""
    runs = store.runs(case_id)
    ended = (runs[-1]["ended_at"] or runs[-1]["started_at"]) if runs else ""
    read = {document_id for run in runs for document_id in (run["state"].get("update") or {}).get("files", [])}
    return [document.id for document in store.documents(case_id) if document.kind == "upload" and document.origin != ANSWERS and document.id not in read and document.retrieved_at.isoformat() >= ended]


ANSWERS = "user_answers"


def unfinished_update(store: OwnerStore, case_id: str) -> dict[str, Any] | None:
    """What an update that was stopped or failed had been told. The next one takes it over, so nothing has to be typed or uploaded twice."""
    run = store.latest_run(case_id)
    return run["state"]["update"] if run and "update" in run["state"] and store.get_case(case_id).stage != "finished" else None


def prepare(store: OwnerStore, case: Case, details: Details, answers: list[dict[str, str]]) -> dict[str, Any] | None:
    """Saves the details and collects what the run needs to know. None if there is nothing new."""
    gaps, before = {gap.id for gap in store.gaps(case.id)}, unfinished_update(store, case.id) or {}
    answers = [answer for answer in answers if answer["gap_id"] in gaps and answer["text"].strip()]
    files, changed = new_files(store, case.id), list(save_details(store, case, details))
    no_security = details.no_security and not (details.collateral or details.guarantor)
    if not (answers or files or changed or no_security or before):
        return None
    again = {answer["gap_id"] for answer in answers}
    return {"changed": list(dict.fromkeys([*before.get("changed", []), *changed])), "no_security": no_security or bool(before.get("no_security") and not (details.collateral or details.guarantor)), "answers": [*(old for old in before.get("answers", []) if old["gap_id"] not in again), *answers],
            "files": list(dict.fromkeys([*before.get("files", []), *files])), "known": before.get("known") or [fact.id for fact in store.facts(case.id)]}


def save_details(store: OwnerStore, case: Case, details: Details) -> dict[str, Any]:
    """Saves the answers that have a field. Returns what was new."""
    given = {name: value for name, value in details.model_dump(exclude={"no_security"}).items() if value is not None and (not isinstance(value, str) or value.strip())}
    changed = {name: value for name, value in given.items() if getattr(case.intake, name) != value}
    gone = {"collateral": None, "guarantor": None} if details.no_security and not (details.collateral or details.guarantor) else {}
    if "currency" in changed and case.intake.amount is not None:
        changed.setdefault("amount", given.get("amount", case.intake.amount))  # The same number in another currency is another amount
    if changed or gone:
        store.update_case(case.id, intake=case.intake.model_validate({**case.intake.model_dump(), **changed, **gone}))
    return changed


# ------------------------------------------------------------------ inside the run
def run_update(ctx: "Context", told: dict[str, Any]) -> None:
    """In place of the research: the answers become a page and facts, their gaps close, and only new files are read."""
    ctx.say("supervisor", "Updating the report with what you added. The facts from before are kept", "started")
    case, today = ctx.case, min(date.today(), ctx.case.as_of_date)
    have = {question.id for question in ctx.store.questions(ctx.case_id)}
    questions = ctx.store.questions(ctx.case_id)
    extra = [rule for rule in plan_rules(ctx) if rule["id"] not in have]  # Such as the questions about a loan that was added now
    if extra:
        ctx.store.set_questions(ctx.case_id, [*questions, *(Question(id=rule["id"], text=rule["text"], order=len(questions) + index, researcher=rule["researcher"], critical=rule["critical"]) for index, rule in enumerate(extra))])
        have |= {rule["id"] for rule in extra}
    gaps = {gap.id: gap for gap in ctx.store.gaps(ctx.case_id)}
    lines = _lines(case, told, gaps, have)
    if lines:
        _save_answers(ctx, lines, today)
    answered = {line["gap"] for line in lines if line["gap"]} | {gap.id for gap in gaps.values() if (fields := fields_for(case, gap)) and all(_known(case, field, bool(told.get("no_security"))) for field in fields)}
    ctx.store.remove_gaps(ctx.case_id, sorted(answered))
    _set_statuses(ctx, {gaps[gap_id].question_id for gap_id in answered if gap_id in gaps} | {line["question"] for line in lines}, {line["question"] for line in lines if line["about_the_deal"]}, today)
    _set_assumptions(ctx, told)
    refresh_without(ctx.store, ctx.case_id)
    files = [document_id for document_id in told.get("files") or [] if any(document.id == document_id for document in ctx.store.documents(ctx.case_id))]
    if files:
        _read_files(ctx, files)
    if {"share_price", "share_price_currency", "share_price_date", "amount", "currency"} & set(told.get("changed") or []):
        from .research import fill_all, fill_exchange_rate

        fill_all(ctx, fill_exchange_rate)  # A price in another currency, or of another season, needs its own official rate
    ctx.say("supervisor", f"{len(answered)} missing point{'' if len(answered) == 1 else 's'} filled in" if answered else "What you added is saved", "finished")


def _lines(case: Case, told: dict[str, Any], gaps: dict[str, Gap], questions: set[str]) -> list[dict[str, Any]]:
    """One line of the page for each answer: its words, its question, and the gap it fills."""
    made = []
    for field in told.get("changed") or []:
        if field in _LINES and getattr(case.intake, field) is not None:  # Taken back since, such as a security after "no security"
            words, question, _ = _LINES[field]
            value = getattr(case.intake, field)
            shown = f"{case.intake.currency or ''} {int(value):,}".strip() if field == "amount" and str(value).isdigit() else f"{float(value) * 100:g}%" if field == "interest_rate" else f"{case.intake.share_price_currency or ''} {value}".strip() if field == "share_price" else str(value).replace("_", " ") if field == "facility_type" else str(value)
            made.append({"text": f"{words}: {shown}", "item": f"given_{field}", "question": question, "gap": None, "about_the_deal": True})
    if told.get("no_security"):
        made.append({"text": "Security offered: none. The borrower offers no security and no guarantee", "item": "given_security", "question": "LEN-6", "gap": None, "about_the_deal": True})
    for answer in told.get("answers") or []:
        if gap := gaps.get(answer["gap_id"]):
            name = re.sub(r"[^a-z0-9]+", "_", gap.item.casefold()).strip("_")[:60] or "answer"
            made.append({"text": f"{_plain(gap.item)}: {' '.join(answer['text'].split())}", "item": f"given_{name}", "question": gap.question_id, "gap": gap.id, "about_the_deal": False})
    fallback = next(iter(sorted(questions)), None)
    return [{**line, "question": line["question"] if line["question"] in questions else fallback} for line in made]


def _plain(item: str) -> str:
    """"largest_customer_revenue" is "Largest customer revenue"."""
    words = item.replace("_", " ") if re.fullmatch(r"[a-z0-9_]+", item) else item
    return f"{words[:1].upper()}{words[1:]}"[:200]


def _save_answers(ctx: "Context", lines: list[dict[str, Any]], today: date) -> None:
    loan = any(line["about_the_deal"] for line in lines) and ctx.case.goal == "lender"
    text = "\n".join(["Answers typed into the app by the person who asked for this report. Nobody has checked them.", *(line["text"] for line in lines)])
    try:
        document = ctx.store.add_document(ctx.case_id, title=f"Your answers, {today.day} {today:%B %Y}", kind="upload", document_type="loan_application" if loan else "other", tier="D", content=text.encode(), pages=[{"text": text, "label": "Your answers"}], published_on=today, publisher="You", origin=ANSWERS)
        document_id = document.id
    except DuplicateDocument as known:  # The server was restarted in the middle of this step
        document_id = known.document_id
    page = ctx.store.pages(ctx.case_id, document_id)[0]
    saved = {(fact.page_id, fact.item) for fact in ctx.store.facts(ctx.case_id)}
    for line in lines:
        if (page.id, line["item"]) not in saved:
            fact = ctx.store.add_fact(ctx.case_id, question_id=line["question"], company=ctx.case.company.legal_name, scope="group", item=line["item"], text_value=f"{line['text']} (given by the user, not checked)"[:700], page_id=page.id, quote=line["text"], saved_by="user")
            ctx.checked_facts.add(fact.id)  # Its own words are its page


def _set_statuses(ctx: "Context", touched: set[str], stated: set[str], today: date) -> None:
    """stated: questions about the loan or the price, where the person's own word is the answer. Anything else still needs a document, so the user's word alone leaves it open."""
    sources, gaps = page_sources(ctx), {gap.question_id for gap in ctx.store.gaps(ctx.case_id)}
    facts = {fact.question_id for fact in ctx.store.facts(ctx.case_id) if sources[fact.page_id][0].tier != "D"} | stated
    for question in ctx.store.questions(ctx.case_id):
        if question.id not in touched and question.status != "open":
            continue
        if question.id in facts:
            status = question.status if question.status in ("verified", "single_source", "conflicting") else "single_source"
            reason = question.status_reason if question.status == "verified" else f"You filled in what was missing on {today.day} {today:%B %Y}. Nobody has checked it"
        else:
            status, reason = "not_found", "Only your own answer is stored, and no document shows it" if question.id in touched else "Nothing about this is stored, and a quick update doesn't search for it"
            if question.id not in gaps:
                ctx.store.add_gap(ctx.case_id, question_id=question.id, item=question.text[:200], reason="not_found", tried=["All stored documents"], request="Provide a document that answers this question")
        ctx.store.set_question_status(ctx.case_id, question.id, status, reason)


def _set_assumptions(ctx: "Context", told: dict[str, Any]) -> None:
    """Leaves out what was assumed only because an answer was missing."""
    case = ctx.case
    fields = [*(told.get("changed") or []), *(["collateral", "guarantor"] if told.get("no_security") else [])]
    old = [re.compile(_LINES[field][2], re.I) for field in fields if field in _LINES]
    standard = {NO_LOAN, *ASSUMPTIONS[case.goal].values()}
    kept = [text for text in case.assumptions if text not in standard and not any(words.search(text) for words in old)]
    now = [text for text in stated_assumptions(case, ctx.store.documents(ctx.case_id)) if not (told.get("no_security") and re.search(_LINES["guarantor"][2], text, re.I))]
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*now, *kept])))


def _read_files(ctx: "Context", files: list[str]) -> None:
    """Code reads the statements, then one agent looks for what is still missing. It has no web tools."""
    from .research import fill_adjusted_ebitda, fill_all, fill_bank_notes, fill_bank_ratios, fill_deposits, fill_statements

    documents = [document for document in ctx.store.documents(ctx.case_id) if document.id in files]
    before = {fact.id for fact in ctx.store.facts(ctx.case_id)}
    ctx.say("financial", f"Reading {' and '.join(document.title for document in documents)}", "started")
    fill_all(ctx, fill_statements, fill_adjusted_ebitda, fill_deposits, fill_bank_notes, fill_bank_ratios)
    questions, gaps = ctx.store.questions(ctx.case_id), ctx.store.gaps(ctx.case_id)
    ctx.working_on = [question.id for question in questions]
    user = as_json({**case_facts(ctx), "new_documents": [{"document_id": document.id, "title": document.title, "type": document.document_type, "tier": document.tier, "pages": document.page_count} for document in documents],
                    "still_missing": [{"question_id": gap.question_id, "what": gap.item, "request": gap.request} for gap in gaps], "questions": [{"id": question.id, "text": question.text} for question in questions],
                    "warning_event_codes": warning_codes(ctx), **({"claims_to_test": claims} if (claims := claims_to_test(ctx)) else {})})
    try:
        run_agent(ctx, "updater", "research", prompt("updater"), user, steps=config()["limits"]["update_steps"], finished=lambda: False, unfinished=lambda: None, minutes=config()["limits"]["update_minutes"])
    except ModelFailed as error:
        ctx.say("financial", f"{error}. Only the figures that code could read were added")
    # A gap is closed only by a new fact for its question that names the same thing
    sources = page_sources(ctx)
    added = [fact for fact in ctx.store.facts(ctx.case_id) if fact.id not in before]
    fresh = [fact for fact in added if sources[fact.page_id][0].id in files]
    words = lambda text: {word for word in re.findall(r"[a-z]{4,}", text.casefold().replace("_", " "))}  # noqa: E731
    closed = [gap.id for gap in gaps if any(fact.question_id == gap.question_id and len(words(gap.item) & words(f"{fact.item} {fact.text_value or ''}")) >= min(2, len(words(gap.item))) for fact in fresh)]
    ctx.store.remove_gaps(ctx.case_id, closed)
    for question in questions:
        if question.status in ("not_found", "no_access") and any(fact.question_id == question.id for fact in fresh):
            ctx.store.set_question_status(ctx.case_id, question.id, "open", None)  # Code gives it a new status after the check
    ctx.say("financial", f"{len(added)} fact{'' if len(added) == 1 else 's'} added from your files", "finished")


def check_update(ctx: "Context", told: dict[str, Any]) -> None:
    """In place of the whole cross-check: only facts from new files are checked. The others were checked in the run before."""
    known = set(told.get("known") or [])
    ctx.checked_facts |= known | {fact.id for fact in ctx.store.facts(ctx.case_id) if fact.saved_by == "user"}
    ctx.checked_events |= known
    if not told.get("files"):
        ctx.say("cross_checker", "No new files, so the sources were already compared", "finished")
        return
    ctx.say("cross_checker", "Comparing the new files with what was known", "started")
    confirm_events(ctx)
    confirm_passages(ctx)
    settle(ctx, possible_differences(ctx))
    ctx.say("cross_checker", "The new facts are checked", "finished")
