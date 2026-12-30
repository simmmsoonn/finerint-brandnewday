"""Stages calculating and deciding: code calculates, the agent judges three separate times, and code checks every limit."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any

from ..data.store import OwnerStore, new_id
from ..rules.engine import Evidence, Results, run_rules
from ..rules.verdict import RANKED, Allowed, VerdictInputs, apply_judgements, best_verdict, check_decision, label, missing_information, more_cautious, rank, step, strictest
from ..schemas import Decision, Finding
from ..settings import config
from ..tools.records import describe_fact, page_sources
from .common import as_json, case_facts, prompt
from .models import ModelFailed, run_agent

if TYPE_CHECKING:
    from .context import Context


def gather(store: OwnerStore, case_id: str) -> Evidence:
    documents = {document.id: document for document in store.documents(case_id)}
    pages = {page.id: documents[page.document_id] for page in store.pages(case_id) if page.document_id in documents}
    return Evidence(store.get_case(case_id), store.facts(case_id), pages, store.questions(case_id), store.conflicts(case_id), store.claims(case_id))


def run_calculation(ctx: "Context") -> Results:
    ctx.say("calculator", "Calculating ratios, stress cases and the best verdict allowed")
    results = run_rules(gather(ctx.store, ctx.case_id))
    severities = {finding.source_id: finding.severity for finding in results.findings if finding.source_type == "conflict"}
    for conflict in ctx.store.conflicts(ctx.case_id):
        ctx.store.update_conflict(ctx.case_id, conflict.id, severity=severities.get(conflict.id))
    ctx.store.save_results(ctx.case_id, results.ratios, results.findings)
    case = ctx.case
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*case.assumptions, *results.assumptions])))
    found = sum(1 for ratio in results.ratios if ratio.case_name == "base" and ratio.result == "ok" and ratio.sets_level)
    ctx.say("calculator", f"{found} ratios calculated, {len(results.findings)} findings to judge")
    return results


def _brief(ctx: "Context", inputs: VerdictInputs, allowed: Allowed, findings: list[Finding]) -> dict[str, Any]:
    ratios, sources = ctx.store.ratios(ctx.case_id), page_sources(ctx)
    facts = ctx.store.facts(ctx.case_id)
    shown = [ratio for ratio in ratios if ratio.result != "not_found"]
    return {**case_facts(ctx), "allowed_verdicts_most_positive_first": RANKED[inputs.goal], "best_verdict_allowed": allowed.verdict, "missing_information": allowed.missing_information, "rule_used": allowed.row, "rule_reasons": allowed.reasons, "conditions": allowed.conditions,
            "confidence": f"{inputs.confidence}: {inputs.confidence_reason}", "findings": [finding.model_dump(include={"id", "code", "family", "severity", "confirmed", "can_lower", "summary"}) for finding in findings],
            "ratios": [{name: value for name, value in {"code": ratio.code, "case": ratio.case_name, "variant": ratio.variant, "value": ratio.display, "level": ratio.level, "sector_level": ratio.sector_level, "estimate": ratio.estimate or None, "notes": ratio.notes or None}.items() if value is not None} for ratio in shown],
            "not_found": sorted({ratio.code for ratio in ratios if ratio.result == "not_found" and ratio.case_name == "base"}),
            "open_conflicts": [conflict.model_dump(include={"id", "question_id", "type", "likely_explanation", "settling_action", "severity"}) for conflict in ctx.store.conflicts(ctx.case_id) if conflict.state == "open"],
            "gaps": [{"question_id": gap.question_id, "item": gap.item, "reason": gap.reason} for gap in ctx.store.gaps(ctx.case_id)][:40],
            "facts": [describe_fact(fact, sources) for fact in facts][:120]}


def decide_once(ctx: "Context", number: int, inputs: VerdictInputs, findings: list[Finding], brief: str) -> Decision | None:
    """One independent run, with one retry if it breaks a rule. None if no decision came back."""
    known = {fact.id for fact in ctx.store.facts(ctx.case_id)}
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
    """Three separate runs on the same facts. Returns writing, or needs_person for a split, unclear or refused result."""
    findings = [finding.model_copy(update={"severity_after": finding.severity}) for finding in ctx.store.findings(ctx.case_id)]
    allowed = best_verdict(inputs, findings)
    ctx.store.clear_decisions(ctx.case_id)
    ctx.say("decision", f"Judging {len(findings)} findings in {config()['limits']['decision_runs']} separate runs")
    brief, count = as_json(_brief(ctx, inputs, allowed, findings)), config()["limits"]["decision_runs"]
    with ThreadPoolExecutor(count, thread_name_prefix="decision") as pool:
        jobs = [pool.submit(decide_once, ctx.child(), number, inputs, findings, brief) for number in range(1, count + 1)]
        runs = [job.result() for job in jobs]
    for run in runs:
        if run is not None:
            ctx.store.add_decision(ctx.case_id, run.model_copy(update={"best_verdict_allowed": allowed.verdict, "rule_used": allowed.row}))
    reason = person_needed(runs, findings)
    if reason:
        ctx.say("decision", f"A person needs to decide. {reason}")
        ctx.inbox["needs_person"] = reason
        return "needs_person"

    judgements = strictest(runs)
    after = apply_judgements(findings, judgements)
    final_allowed = best_verdict(inputs, after)
    verdict = more_cautious(inputs.goal, runs[0].verdict, final_allowed.verdict)
    ctx.store.save_results(ctx.case_id, ctx.store.ratios(ctx.case_id), after)
    final = runs[0].model_copy(update={"id": new_id("dec"), "run_number": count + 1, "judgements": judgements, "verdict": verdict, "best_verdict_allowed": final_allowed.verdict, "rule_used": final_allowed.row, "final_draft_verdict": verdict,
                                       "missing_information": missing_information(inputs.goal, verdict, final_allowed),                                       "confidence": inputs.confidence, "confidence_reason": inputs.confidence_reason, "decided_by": "agent", "problems": []})
    ctx.store.add_decision(ctx.case_id, final)
    ctx.say("decision", f"Draft verdict: {label(inputs.goal, verdict)}")
    return "writing"


def person_needed(runs: list[Decision | None], findings: list[Finding]) -> str | None:
    if any(run is None for run in runs):
        return "The Decision agent didn't give a usable answer."
    if broken := [run for run in runs if run.problems]:
        return f"A decision still broke a rule after one retry: {broken[0].problems[0]}."
    verdicts = {run.verdict for run in runs}
    if len(verdicts) > 1:
        return f"The {len(runs)} runs gave different verdicts: {', '.join(sorted(verdicts))}."
    serious = {finding.id: finding for finding in findings if finding.severity in ("critical", "high")}
    for run in runs:
        for judgement in run.judgements:
            if judgement.answer == "unclear" and judgement.finding_id in serious:
                return f"The evidence is unclear for: {serious[judgement.finding_id].summary}"
    return None


def person_decides(store: OwnerStore, case_id: str, inputs: VerdictInputs, verdict: str, reason: str) -> Decision:
    """A person settles a split or unclear result. They can go beyond the coded limit, and the record says so."""
    findings = store.findings(case_id)
    allowed = best_verdict(inputs, findings)
    runs = [run for run in store.decisions(case_id) if run.final_draft_verdict is None]
    beyond = rank(inputs.goal, verdict) < rank(inputs.goal, allowed.verdict)
    base = next((run for run in runs if run.verdict == verdict), runs[0] if runs else None)
    return store.add_decision(case_id, Decision(
        id=new_id("dec"), run_number=len(runs) + 1, judgements=base.judgements if base else [], verdict=verdict, reasons_for=base.reasons_for if base else [], reasons_against=base.reasons_against if base else [],
        would_change_verdict=base.would_change_verdict if base else [], best_verdict_allowed=allowed.verdict, rule_used=allowed.row, final_draft_verdict=verdict, missing_information=missing_information(inputs.goal, verdict, allowed),
        confidence=inputs.confidence, confidence_reason=inputs.confidence_reason, decided_by="person",
        problems=[f"A person chose this. Reason: {reason}", *(["It is more positive than the best verdict allowed by the rules"] if beyond else [])]))


def final_decision(store: OwnerStore, case_id: str) -> Decision | None:
    return next((decision for decision in reversed(store.decisions(case_id)) if decision.final_draft_verdict), None)


__all__ = ["final_decision", "gather", "label", "person_decides", "run_calculation", "run_decision", "step"]
