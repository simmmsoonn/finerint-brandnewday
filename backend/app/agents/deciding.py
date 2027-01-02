"""Stages calculating and deciding: code calculates, the agent judges three separate times, and code checks every limit."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from ..data.store import OwnerStore, new_id
from ..rules.engine import Evidence, Results, run_rules
from ..rules.figures import LEFT_OUT, fact_amount, same_company
from ..rules.verdict import RANKED, Allowed, VerdictInputs, apply_judgements, best_verdict, check_decision, label, missing_information, more_cautious, step, strictest
from ..schemas import Decision, Finding
from ..settings import config
from ..tools.records import describe_fact, page_sources
from ..tools.statements import inside_borrowings
from .checking import outdone
from .common import added_since, as_json, case_facts, new_first, prompt, recent
from .explain import in_words, truthful
from .models import ModelFailed, run_agent
from .selecting import changes_of, context_documents, rank_facts

if TYPE_CHECKING:
    from .context import Context


def gather(store: OwnerStore, case_id: str) -> Evidence:
    documents = {document.id: document for document in store.documents(case_id)}
    pages = {page.id: documents[page.document_id] for page in store.pages(case_id) if page.document_id in documents}
    facts = store.facts(case_id)
    totals = {abs(Decimal(fact.value)) for fact in facts if fact.value is not None and fact.item in ("short_term_borrowings", "long_term_borrowings", "short_term_debt", "long_term_debt")}
    own = {document.id for document in documents.values() if document.kind in ("filing", "upload")}
    # Only needed if there is debt that could be counted twice
    extras = any(fact.item.startswith(("convertible_bonds_", "finance_leases_")) for fact in facts)
    inside = inside_borrowings([page.text for page in store.pages(case_id) if page.document_id in own], totals) if extras and totals else set()
    return Evidence(store.get_case(case_id), facts, pages, store.questions(case_id), store.conflicts(case_id), store.claims(case_id), inside)


def run_calculation(ctx: "Context") -> Results:
    ctx.say("calculator", "Calculating ratios, stress cases and the best verdict allowed", "started")
    results = run_rules(gather(ctx.store, ctx.case_id))
    severities = {finding.source_id: finding.severity for finding in results.findings if finding.source_type == "conflict"}
    for conflict in ctx.store.conflicts(ctx.case_id):
        ctx.store.update_conflict(ctx.case_id, conflict.id, severity=severities.get(conflict.id))
    ctx.store.save_results(ctx.case_id, results.ratios, results.findings)
    case = ctx.case
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*(text for text in case.assumptions if not LEFT_OUT.search(text) and not text.startswith("Debt ratios aren't compared")), *results.assumptions])))
    found = sum(1 for ratio in results.ratios if ratio.case_name == "base" and ratio.result == "ok" and ratio.sets_level)
    ctx.say("calculator", f"{found} ratios calculated, {len(results.findings)} findings to judge", "finished")
    return results


def _brief(ctx: "Context", inputs: VerdictInputs, allowed: Allowed, findings: list[Finding]) -> dict[str, Any]:
    ratios, sources = ctx.store.ratios(ctx.case_id), page_sources(ctx)
    facts = ctx.store.facts(ctx.case_id)
    weaker, by_id = outdone(facts, sources), {fact.id: fact for fact in facts}
    documents, usable = context_documents(ctx), new_first(ctx, [fact for fact in recent(facts, ctx.case.as_of_date) if fact.id not in weaker])
    changes = changes_of(facts, documents, ctx.case.company.legal_name, ctx.case.company_type)
    facts = rank_facts(usable, documents, findings, ratios, changes, added_since(ctx, usable)).facts
    shown = [ratio for ratio in ratios if ratio.result != "not_found"]
    return {**case_facts(ctx), "allowed_verdicts_most_positive_first": RANKED[inputs.goal], "best_verdict_allowed": allowed.verdict, "missing_information": allowed.missing_information, "rule_used": allowed.row, "rule_reasons": allowed.reasons, "conditions": allowed.conditions,
            "confidence": f"{inputs.confidence}: {inputs.confidence_reason}", "findings": [finding.model_dump(include={"id", "code", "family", "severity", "confirmed", "can_lower", "summary"}) for finding in findings],
            "ratios": [{name: value for name, value in {"code": ratio.code, "case": ratio.case_name, "variant": ratio.variant, "value": ratio.display, "level": ratio.level, "as_at": ratio.period, "made_from": (in_words(ratio, by_id) or None) if ratio.case_name == "base" and ratio.variant == "main" and ratio.level in ("warning", "high") else None, "sector_level": ratio.sector_level, "estimate": ratio.estimate or None, "notes": ratio.notes or None}.items() if value is not None} for ratio in shown],
            **({"changes_since_the_last_annual_accounts": [change.words for change in changes]} if changes else {}), **({"margins": margins} if (margins := _margins(ctx, [fact for fact in by_id.values() if fact.id not in weaker], sources)) else {}),
            "not_found": sorted({ratio.code for ratio in ratios if ratio.result == "not_found" and ratio.case_name == "base"}),
            "open_conflicts": [conflict.model_dump(include={"id", "question_id", "type", "likely_explanation", "settling_action", "severity"}) for conflict in ctx.store.conflicts(ctx.case_id) if conflict.state == "open"],
            "gaps": [{"question_id": gap.question_id, "item": gap.item, "reason": gap.reason} for gap in ctx.store.gaps(ctx.case_id)][:40],
            "facts": [describe_fact(fact, sources) for fact in facts][:120]}


def _margins(ctx: "Context", facts: list[Any], sources: dict[str, Any]) -> dict[str, str]:
    """Each margin under its own name, for the last full year. Two live runs called an EBITDA margin of 36.8% the operating margin, which was 32.1%."""
    full = {}
    for fact in sorted(facts, key=lambda fact: sources[fact.page_id][0].tier):  # The best source first: a live news figure for revenue gives another margin
        if fact.value is not None and fact.scope == "group" and fact.period_start and fact.period_end and 350 <= (fact.period_end - fact.period_start).days <= 380 and fact.item in ("revenue", "operating_profit", "adjusted_ebitda", "net_profit") and same_company(fact.company, ctx.case.company.legal_name):
            full.setdefault(fact.period_end, {}).setdefault(fact.item, fact)
    for day in sorted(full, reverse=True):
        sales = full[day].get("revenue")
        if sales and fact_amount(sales) > 0 and len(full[day]) > 1:
            names = {"operating_profit": "operating margin", "adjusted_ebitda": "EBITDA margin", "net_profit": "net margin"}
            return {f"{words}, year to {day}": f"{(fact_amount(full[day][item]) / fact_amount(sales) * 100).quantize(Decimal('0.1'))}%" for item, words in names.items() if item in full[day] and full[day][item].currency == sales.currency}
    return {}


def decide_once(ctx: "Context", number: int, inputs: VerdictInputs, findings: list[Finding], brief: str) -> Decision | None:
    """One independent run, with one retry if it breaks a rule. None if no decision came back."""
    known = {fact.id: fact for fact in ctx.store.facts(ctx.case_id)}
    tries = {"left": config()["limits"]["decision_retries"] + 1}

    def check(decision: Decision) -> list[str]:
        tries["left"] -= 1
        return check_decision(decision, findings, inputs, known)[0]

    ctx.inbox = {"decision_check": check, "run_number": number}
    finished = lambda: ctx.inbox.get("decision") is not None and (not ctx.inbox["decision"].problems or tries["left"] <= 0)  # noqa: E731
    try:
        run_agent(ctx, "decision", "decide", prompt("decision"), brief, steps=8, finished=finished, unfinished=lambda: "Call submit_decision with a judgement for every finding.", name=f"decision_run_{number}")
    except ModelFailed as error:
        ctx.say("decision", f"Run {number}: {error}")
    return ctx.inbox.get("decision")


def run_decision(ctx: "Context", inputs: VerdictInputs) -> str:
    """Three separate runs on the same facts. A split, unclear or refused result is settled by code, on the cautious side."""
    findings = [finding.model_copy(update={"severity_after": finding.severity}) for finding in ctx.store.findings(ctx.case_id)]
    allowed = best_verdict(inputs, findings)
    ctx.store.clear_decisions(ctx.case_id)
    ctx.say("decision", f"Judging {len(findings)} findings in {config()['limits']['decision_runs']} separate runs", "started")
    brief, count = as_json(_brief(ctx, inputs, allowed, findings)), config()["limits"]["decision_runs"]
    with ThreadPoolExecutor(count, thread_name_prefix="decision") as pool:
        jobs = [pool.submit(decide_once, ctx.child(), number, inputs, findings, brief) for number in range(1, count + 1)]
        runs = [job.result() for job in jobs]
    for run in runs:
        if run is not None:
            ctx.store.add_decision(ctx.case_id, run.model_copy(update={"best_verdict_allowed": allowed.verdict, "rule_used": allowed.row}))
    settled = why_settled(runs, findings)
    sound = [run for run in runs if run is not None and not run.problems]
    judgements = strictest(sound)
    after = apply_judgements(findings, judgements)
    final_allowed = best_verdict(inputs, after)
    # The most cautious of the usable runs, and never more positive than the rules allow. Without a usable run, the rules decide alone.
    verdict = final_allowed.verdict
    for run in sound:
        verdict = more_cautious(inputs.goal, verdict, run.verdict)
    base = next((run for run in sound if run.verdict == verdict), sound[0] if sound else Decision(id="none", run_number=1, judgements=[], verdict=verdict, reasons_for=[], reasons_against=final_allowed.reasons, would_change_verdict=[]))
    ctx.store.save_results(ctx.case_id, ctx.store.ratios(ctx.case_id), after)
    final = base.model_copy(update={"id": new_id("dec"), "run_number": count + 1, "judgements": judgements, "verdict": verdict, "best_verdict_allowed": final_allowed.verdict, "rule_used": final_allowed.row, "final_draft_verdict": verdict,
                                    "missing_information": missing_information(inputs.goal, verdict, final_allowed), "confidence": inputs.confidence, "confidence_reason": inputs.confidence_reason, "decided_by": "agent" if sound else "rules", "settled_because": settled, "problems": []})
    final = truthful(final, after, ctx.store.ratios(ctx.case_id), ctx.store.facts(ctx.case_id), ctx.case.as_of_date)
    ctx.store.add_decision(ctx.case_id, final)
    if settled:
        ctx.say("decision", settled)
    ctx.say("decision", f"Draft verdict: {label(inputs.goal, verdict)}", "finished")
    return "writing"


def why_settled(runs: list[Decision | None], findings: list[Finding]) -> str | None:
    """Why the runs didn't simply agree, and what code did about it. The run never stops for a person here: the report shows this instead."""
    sound = [run for run in runs if run is not None and not run.problems]
    if not sound:
        return "No decision run gave a usable answer, so the decision table set the verdict alone."
    notes = []
    if verdicts := {run.verdict for run in sound} if len({run.verdict for run in sound}) > 1 else None:
        notes.append(f"The decision runs disagreed ({', '.join(sorted(word.replace('_', ' ') for word in verdicts))}), so the most cautious verdict was used.")
    if len(sound) < len(runs):
        notes.append(f"{len(runs) - len(sound)} of {len(runs)} decision runs couldn't be used, because it gave no answer or broke a rule.")
    serious = {finding.id: finding for finding in findings if finding.severity in ("critical", "high")}
    unclear = {judgement.finding_id for run in sound for judgement in run.judgements if judgement.answer == "unclear" and judgement.finding_id in serious}
    if unclear:
        notes.append(f"The evidence was unclear for: {'; '.join(serious[name].summary.rstrip('.') for name in sorted(unclear))}. It counts in full.")
    return " ".join(notes) or None


def final_decision(store: OwnerStore, case_id: str) -> Decision | None:
    return next((decision for decision in reversed(store.decisions(case_id)) if decision.final_draft_verdict), None)


__all__ = ["final_decision", "gather", "label", "run_calculation", "run_decision", "step"]
