"""Stages writing and verifying: the report from stored facts, then a check of every factual sentence."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from itertools import combinations
from typing import TYPE_CHECKING, Any

from ..data.quotes import find_quote
from ..data.store import new_id
from ..rules.engine import about_a_loan, has_loan_request
from ..rules.figures import SCALES, D, fact_amount
from ..rules.verdict import VerdictInputs, as_decided, best_verdict, headline, label, step
from ..schemas import Conflict, Fact, Ratio, Section, Sentence
from ..settings import config
from ..tools.records import describe_fact, page_sources, wrong_act
from .checking import outdone
from .common import as_json, case_facts, prompt, recent
from .deciding import final_decision
from .models import ModelFailed, run_agent

if TYPE_CHECKING:
    from .context import Context

WRITTEN = {
    "decision_summary": "One page, 12 sentences at most: the three strongest reasons for the verdict, the three largest risks, what is missing, and what would change the verdict. Code adds the verdict and the confidence, so don't state or explain either.",
    "company_snapshot": "Who the company is, what it does, who owns it, and the assumptions from the intake.",
    "analysis": "The analysis for this goal, question by question. Give the main ratios with their level and what they mean, and the Downside case. Show estimates as estimates.",
    "contradictions": "Each conflict, most serious first: what both passages say, the likely explanation and the action that would settle it. If there are none, say that no contradiction was found in the stored sources.",
    "risks_and_changes": "The risks that matter for this goal, with likelihood, impact and date. Then the events after the last accounts, listed separately.",
    "actions": "Three to eight follow-up actions, each tied to a finding ID or a question ID. Include every condition you are given. Send only the actions, and no sentences: the figures are in the other sections. Never ask for something that is already in the facts.",
}
NO_LOAN = "Nobody asked for a loan. Write about the borrower only. Never mention a loan's amount, purpose, period, repayment source, security, guarantor, approval or payout, and never list them as missing or as an action."


class WritingFailed(Exception):
    pass


def _material(ctx: "Context", inputs: VerdictInputs) -> dict[str, Any]:
    decision, sources = final_decision(ctx.store, ctx.case_id), page_sources(ctx)
    findings = ctx.store.findings(ctx.case_id)
    allowed = as_decided(best_verdict(inputs, findings), decision, inputs)
    ratios = [ratio for ratio in ctx.store.ratios(ctx.case_id) if ratio.result != "not_found"]
    everything = ctx.store.facts(ctx.case_id)
    weaker = outdone(everything, sources)
    facts = [{name: value for name, value in describe_fact(fact, sources).items() if name not in ("page_id", "origin", "question_id")} for fact in recent(everything, ctx.case.as_of_date) if fact.id not in weaker]
    scope = {} if inputs.goal != "lender" or about_a_loan(ctx.case, ctx.store.documents(ctx.case_id)) else {"scope": NO_LOAN}
    return {**case_facts(ctx), **scope, "verdict": label(inputs.goal, decision.final_draft_verdict), "step": step(inputs.goal, decision.final_draft_verdict, decision.missing_information), "missing_information": decision.missing_information, "rule_used": decision.rule_used, "rule_reasons": allowed.reasons, "conditions": allowed.conditions,
            "decided_by": decision.decided_by, "confidence": f"{decision.confidence}: {decision.confidence_reason}", "reasons_for": decision.reasons_for, "reasons_against": decision.reasons_against, "would_change_verdict": decision.would_change_verdict,
            "findings": [{"finding_id": finding.id, "code": finding.code, "severity": finding.severity_after, "summary": finding.summary} for finding in findings],
            "ratios": [{name: value for name, value in {"ratio_id": ratio.id, "code": ratio.code, "name": ratio.name, "case": ratio.case_name, "variant": ratio.variant if ratio.variant != "main" else None, "value": ratio.display, "level": ratio.level, "as_at": ratio.period, "sector_level": ratio.sector_level,
                                                        "estimate": ratio.estimate or None, "notes": ratio.notes or None}.items() if value is not None} for ratio in ratios],
            "facts": facts[:130], "conflicts": [conflict.model_dump(exclude={"harmless_causes_checked"}) for conflict in ctx.store.conflicts(ctx.case_id)],
            "gaps": [{"question_id": gap.question_id, "item": gap.item, "reason": gap.reason, "request": gap.request} for gap in ctx.store.gaps(ctx.case_id)][:40],
            "questions": [{"id": question.id, "text": question.text, "status": question.status} for question in ctx.store.questions(ctx.case_id)]}


def run_writing(ctx: "Context", inputs: VerdictInputs, rewrite: bool = False) -> None:
    material = _material(ctx, inputs)
    if rewrite:
        _rewrite(ctx, material)
        return
    report = ctx.store.start_report(ctx.case_id)
    ctx.say("writer", "Writing the report from stored facts", "started")
    with ThreadPoolExecutor(config()["limits"]["sections_at_once"], thread_name_prefix="writer") as pool:
        jobs = {key: pool.submit(_write_section, ctx.child(), key, material) for key in WRITTEN}
        for job in jobs.values():
            job.result()
    if missing := [key for key in WRITTEN if key not in {section.key for section in ctx.store.report(ctx.case_id).sections}]:
        raise WritingFailed(f"The report writer couldn't finish: {', '.join(missing)}")
    for section in ctx.store.report(ctx.case_id).sections:  # Each thing is said once in a section
        told: list[Sentence] = []
        for sentence in section.sentences:
            if not _repeats(sentence, told):
                told.append(sentence)
        if len(told) < len(section.sentences):
            ctx.store.save_section(ctx.case_id, report.id, Section(key=section.key, sentences=told, actions=section.actions))
    _add_verdict(ctx, inputs, report.id)
    for section in (_coverage(ctx), _sources(ctx)):
        ctx.store.save_section(ctx.case_id, report.id, section)
    ctx.say("writer", "All eight sections are written", "finished")


def _written(ctx: "Context", key: str) -> bool:
    report = ctx.store.report(ctx.case_id)
    return report is not None and any(section.key == key and (section.sentences or section.actions) for section in report.sections)


def _write_section(ctx: "Context", key: str, material: dict[str, Any]) -> None:
    user = as_json({"section": key, "what_it_needs": WRITTEN[key], **material})
    for attempt in range(2):
        try:
            run_agent(ctx, "writer", "write", prompt("report_writer"), user, steps=5, finished=lambda: _written(ctx, key), unfinished=lambda: f"Call submit_section with key {key}.", name=f"writer_{key}")
        except ModelFailed as error:
            if attempt:
                raise WritingFailed(str(error)) from error
        if _written(ctx, key):
            return


def _add_verdict(ctx: "Context", inputs: VerdictInputs, report_id: str) -> None:
    """The verdict line is written by code, so the writer can't change it."""
    decision, ratios = final_decision(ctx.store, ctx.case_id), ctx.store.ratios(ctx.case_id)
    allowed = as_decided(best_verdict(inputs, ctx.store.findings(ctx.case_id)), decision, inputs)
    section = next(section for section in ctx.store.report(ctx.case_id).sections if section.key == "decision_summary")
    who = "the decision table alone" if decision.decided_by == "rules" else "the Decision agent, inside the coded limits"
    waiting = " Information is missing, so this can change once it arrives." if decision.missing_information else ""
    must = [text.rstrip(".") for text in allowed.conditions] if decision.final_draft_verdict.endswith("with_conditions") else []
    target = _target_line(ctx) if inputs.goal == "equity" else None
    lines = [f"{headline(inputs.goal, decision.final_draft_verdict, loan_request=has_loan_request(ctx.case))}.{waiting} {config()['labels']['verdict']}", *([f"Conditions: {'. '.join(must)}."] if must else []), *([target] if target else []),
             f"Rule used: {decision.rule_used}. {'. '.join(allowed.reasons)}." if allowed.reasons else f"Rule used: {decision.rule_used}.",
             f"Confidence: {decision.confidence}. {decision.confidence_reason}. Decided by {who}.", *([decision.settled_because] if decision.settled_because else []), f"{config()['labels']['review_status']}."]
    basis = {"lender": {"bank": ("K1", "K6", "K7"), "insurer": ("N1", "N2", "N3")}.get(inputs.company_type, ("L1", "L16", "L17")), "equity": ("RETURN", "REQUIRED_RETURN", "E1"), "startup": ("S1", "S2", "S7")}[inputs.goal]
    shown = [ratio for ratio in ratios if ratio.code in basis and ratio.case_name == "base" and ratio.variant == "main" and ratio.result == "ok"]
    # Three numbers at least (A2.7): then the ratios that are High, one for each family, because they caused the result.
    named, known = {ratio.family for ratio in shown}, {ratio.id: ratio for ratio in ratios}
    for finding in ctx.store.findings(ctx.case_id):
        cause = known.get(finding.source_id)
        if len(shown) < 3 and cause and finding.severity_after in ("critical", "high") and cause.result == "ok" and cause.family not in named:
            shown.append(cause)
            named.add(cause.family)
    sentences = [Sentence(id=new_id("sent"), text=text, kind="judgement", ratio_ids=[ratio.id for ratio in shown]) for text in lines]
    if shown:
        sentences.insert(1, Sentence(id=new_id("sent"), text="The numbers behind it: " + "; ".join(f"{ratio.name} ({ratio.code}) {ratio.display}{', an estimate' if ratio.estimate else ''}" for ratio in shown) + ".", kind="fact", ratio_ids=[ratio.id for ratio in shown], citation_result="supported", citation_reason="Copied by code from the ratio table"))
    ctx.store.save_section(ctx.case_id, report_id, Section(key="decision_summary", sentences=[*sentences, *section.sentences], actions=section.actions))


def _target_line(ctx: "Context") -> str | None:
    """The 12-month target price, or why there is none (A4.7). It never changes the decision."""
    saved = next((run["state"]["valuation"] for run in reversed(ctx.store.runs(ctx.case_id)) if run["state"].get("valuation")), None)
    found = (saved or {}).get("target")
    if not found:
        return "12-month target price: none. The shares couldn't be valued."
    if found["kind"] == "none":
        return f"12-month target price: none. {found['reason']}."
    money, change = found["currency"] or "", [f"{(D(value) * 100).quantize(D('0.1')):+f}%" for value in found["difference"]]
    if found["kind"] == "range":
        return f"12-month target range: {money} {found['low']} to {found['high']} ({change[0]} to {change[-1]} against today's price). {found['reason']}. {found['note']}."
    cases = ", ".join(f"{word} {money} {found['cases'][name]}" for name, word in (("bear", "bear"), ("base", "middle"), ("bull", "bull")) if name in found.get("cases", {}))
    return f"12-month target price: {money} {found['price']} ({change[0]} against today's price), from {found['method'].lower()}{f'. Cases: {cases}' if cases else ''}. {found['note']}."


_STATUS = {"verified": "Verified", "single_source": "Single source", "conflicting": "Conflicting", "not_found": "Not found", "no_access": "No access", "open": "Open"}


def _coverage(ctx: "Context") -> Section:
    """Every checklist question and its status, copied by code so nothing is left out."""
    facts, gaps, sentences = ctx.store.facts(ctx.case_id), ctx.store.gaps(ctx.case_id), []
    for question in ctx.store.questions(ctx.case_id):
        used = [fact.id for fact in facts if fact.question_id == question.id][:6]
        asked = [f"Missing: {gap.item}. Ask for: {gap.request}" for gap in gaps if gap.question_id == question.id][:3]
        sentences.append(Sentence(id=new_id("sent"), text=f"{question.id}{' (critical)' if question.critical else ''}: {question.text} {_STATUS[question.status]}. {' '.join(asked)}".strip(), kind="fact" if used else "judgement", fact_ids=used,
                                  citation_result="supported" if used else None, citation_reason="Copied by code from the coverage table" if used else None))
    if ctx.case.goal == "lender" and not about_a_loan(ctx.case, ctx.store.documents(ctx.case_id)):
        sentences.append(Sentence(id=new_id("sent"), text="Left out: the questions about a loan's purpose, its security and its approval, because no loan was requested.", kind="judgement"))
    return Section(key="coverage", sentences=sentences)


def _sources(ctx: "Context") -> Section:
    sources, facts, sentences = page_sources(ctx), ctx.store.facts(ctx.case_id), []
    for document in ctx.store.documents(ctx.case_id):
        used = [fact for fact in facts if sources[fact.page_id][0].id == document.id]
        if not used:
            continue
        numbers = ", ".join(str(number) for number in sorted({sources[fact.page_id][1] for fact in used}))
        sentences.append(Sentence(id=new_id("sent"), text=f"{document.title}. Publisher: {document.publisher or 'not stated'}. Published {document.published_on or 'on an unknown date'}. Tier {document.tier}. Pages used: {numbers}. "
                                                          f"{'Link: ' + document.url if document.url else 'Uploaded file'}. Retrieved {document.retrieved_at:%Y-%m-%d %H:%M} UTC.", kind="fact", fact_ids=[fact.id for fact in used][:12], citation_result="supported", citation_reason="Copied by code from the source list"))
    return Section(key="sources", sentences=sentences or [Sentence(id=new_id("sent"), text="No source supported a stored fact.", kind="judgement")])


# ------------------------------------------------------------------ citation checks
_NUMBER = re.compile(r"(?<![\w.])\(?-?(?:RMB|HK\$|US\$|HKD|USD|\$)?\s?(\d[\d,]*(?:\.\d+)?)\)?\s*(%|x\b|billion|million|thousand|bn\b|mn\b|m\b|k\b)?", re.I)
# Names that hold digits but aren't figures: forms, standards, ratio IDs, quarters, rule numbers, question IDs and dates.
_NAMES = re.compile(r"\b(?:20-F|40-F|10-K|10-Q|6-K|8-K|F-\d|S-\d|(?:HK)?[IF]?FRS \d+|HKAS \d+|[LTESMKN]\d{1,2}|[QH][1-4]|[1-4][QH]\d{2,4}|FY\d{2,4}|(?:COM|LEN|EQ|STA|USER)-\d+|Rules? \d+[\d.]*[A-Z]?|Series [A-Z]\d?|Form \S+|[Pp]ages? \d+(?:(?:-| to | and )\d+)?|\d{4}-\d{2}-\d{2}|\d{4,5}\.HK)(?![\w,.]*\d)")
_WORDS = {"billion": "billion", "bn": "billion", "million": "million", "mn": "million", "m": "million", "thousand": "thousand", "k": "thousand"}


_TOGETHER = re.compile(r"\b(together|combined|in total|total(s|ling|led)?|altogether|jointly|in all|sum)\b", re.I)
_CHANGED = re.compile(r"\b(up|down|rose|risen|fell|fallen|grew|grown|increase[ds]?|decrease[ds]?|higher|lower|more|less|above|below|difference|gap|change[ds]?|points)\b", re.I)


def worked_out(text: str, cited: list[Fact]) -> tuple[list[Decimal], list[Decimal]]:
    """Simple sums on the cited figures: (totals and differences, changes as a share). Only where the sentence says that it adds or compares.

    A live run refused "34.79% and 31.14%, about 65.9% together", although both parts were cited.
    """
    amounts = list(dict.fromkeys(fact_amount(fact) for fact in cited if fact.value is not None))[:6]
    totals, shares = [], []
    if _TOGETHER.search(text):
        totals += [sum(group) for size in (2, 3, 4) for group in combinations(amounts, size)]
    if _CHANGED.search(text):
        totals += [abs(one - two) for one, two in combinations(amounts, 2)]
        shares += [abs(one - two) / abs(base) for one, two in combinations(amounts, 2) for base in (one, two) if base]
    return totals, shares


def mixed_profit(text: str, cited: list[Fact]) -> str | None:
    """The shareholders' part of the profit is smaller than net profit. A report that calls both "net profit" compares two different figures."""
    part = [fact for fact in cited if "attributable" in fact.item and fact.value is not None]
    if part and re.search(r"\b(profit|loss|earnings)\b", text, re.I) and not re.search(r"attributable|shareholders|equity holders|owners", text, re.I):
        return "This is only the shareholders' part of the net profit. Say so, or use the total net profit"
    return None


def unproven_numbers(text: str, facts: list[Fact], ratios: list[Ratio], extra: str, cited: list[Fact] | None = None) -> list[str]:
    """Figures in a sentence that aren't in its cited evidence, allowing for rounding, a change of unit and a simple sum. Done by code, not by a model."""
    totals, shares = worked_out(text, facts if cited is None else cited)
    known = [abs(fact_amount(fact)) for fact in facts if fact.value is not None] + [abs(D(fact.value)) for fact in facts if fact.value is not None] + [abs(D(ratio.value)) for ratio in ratios if ratio.value is not None]
    printed = " ".join([*(fact.quote for fact in facts), *(fact.text_value or "" for fact in facts), *(f"{ratio.display} {' '.join(ratio.notes)} {ratio.name} {ratio.formula} {ratio.period}" for ratio in ratios), extra])
    plain = {number.replace(",", "").rstrip("0").rstrip(".") if "." in number else number.replace(",", "") for number in re.findall(r"\d[\d,]*(?:\.\d+)?", printed)}
    printed_values = [D(number) for number in plain if number]
    missing = []
    for match in _NUMBER.finditer(_NAMES.sub(" ", text)):
        number, unit = match.group(1).replace(",", ""), (match.group(2) or "").lower()
        value = D(number)
        if not unit and "." not in number and (value <= 31 or 1990 <= value <= 2100):
            continue  # Dates, years and small counts
        places = Decimal(1).scaleb(value.as_tuple().exponent)
        factor = SCALES[_WORDS[unit]] if unit in _WORDS else Decimal("0.01") if unit == "%" else None
        candidates = [amount / factor for amount in known] if factor else [amount / scale for amount in known for scale in SCALES.values()]
        candidates += printed_values
        candidates += [amount / factor for amount in totals] if factor else [amount / scale for amount in totals for scale in SCALES.values()]
        candidates += [share * 100 for share in shares] if unit == "%" else []
        if factor and unit in _WORDS:  # A page that counts in thousands, written in millions or billions
            candidates += [amount / Decimal(1000) ** power for amount in printed_values for power in (1, 2, 3)]
        if not any(abs(candidate).quantize(places, ROUND_HALF_UP) == value for candidate in candidates if abs(candidate) < Decimal(10) ** 20):
            missing.append(match.group(0).strip())
    return missing


def _passages(ctx: "Context", sentence: Sentence, facts: dict[str, Fact], ratios: dict[str, Ratio], conflicts: dict[str, Conflict], sources: dict[str, Any]) -> tuple[dict[str, Any], list[Fact], list[Ratio], str]:
    used = [facts[fact_id] for fact_id in sentence.fact_ids if fact_id in facts]
    counted = [ratios[ratio_id] for ratio_id in sentence.ratio_ids if ratio_id in ratios]
    fights = [conflicts[conflict_id] for conflict_id in sentence.conflict_ids if conflict_id in conflicts]
    used += [facts[fact_id] for conflict in fights for fact_id in conflict.fact_ids if fact_id in facts and facts[fact_id] not in used]
    inputs = [facts[fact_id] for ratio in counted for fact_id in ratio.input_fact_ids if fact_id in facts and facts[fact_id] not in used]
    shown, around = [], []
    for fact in used:
        text = ctx.store.page(ctx.case_id, fact.page_id).text
        place = find_quote(text, fact.quote) or (0, 0)
        nearby = text[max(0, place[0] - 500): place[1] + 300]
        around.append(nearby)
        shown.append({**describe_fact(fact, sources), "text_around_the_quote": nearby})
    evidence = {"facts": shown, "ratios": [ratio.model_dump(include={"code", "name", "display", "formula", "level", "sector_level", "case_name", "variant", "estimate", "notes", "period"}) for ratio in counted],
                "inputs_of_these_ratios": [describe_fact(fact, sources) for fact in inputs], "conflicts": [conflict.model_dump(include={"type", "likely_explanation", "settling_action", "state", "severity"}) for conflict in fights]}
    return evidence, [*used, *inputs], counted, " ".join([*around, *(f"{conflict.likely_explanation} {conflict.settling_action}" for conflict in fights)])


def _check_sentence(ctx: "Context", sentence: Sentence, facts: dict, ratios: dict, conflicts: dict, sources: dict) -> None:
    evidence, used, counted, extra = _passages(ctx, sentence, facts, ratios, conflicts, sources)
    ctx.inbox["sentence_id"] = sentence.id  # Each check has a context of its own
    cited = [facts[fact_id] for fact_id in sentence.fact_ids if fact_id in facts]
    wrong = unproven_numbers(sentence.text, used, counted, extra, cited)
    problem = f"These figures aren't in the cited evidence: {', '.join(wrong)}" if wrong else mixed_profit(sentence.text, cited) or wrong_act(sentence.text, [fact.quote for fact in used])
    if problem:
        ctx.store.update_sentence(ctx.case_id, sentence.id, citation_result="unsupported", citation_reason=problem)
        return
    marked = lambda: next((item.citation_result for section in ctx.store.report(ctx.case_id).sections for item in section.sentences if item.id == sentence.id), None) is not None  # noqa: E731
    user = as_json({"sentence_id": sentence.id, "sentence": sentence.text, "as_of_date": str(ctx.case.as_of_date), "cited_evidence": evidence})
    for attempt in range(2):
        try:
            run_agent(ctx, "citation_checker", "check", prompt("citation_checker"), user, steps=4, finished=marked, unfinished=lambda: f"Call mark_citation for {sentence.id}.")
        except ModelFailed as error:
            if attempt:
                raise WritingFailed(f"The citation checker failed twice: {error}") from error
        if marked():
            return
    ctx.store.update_sentence(ctx.case_id, sentence.id, citation_result="unsupported", citation_reason="The citation checker gave no answer")


def run_verification(ctx: "Context") -> list[Sentence]:
    """Checks each factual sentence against its passages, one at a time. Returns the ones that aren't fully supported."""
    facts, ratios = {fact.id: fact for fact in ctx.store.facts(ctx.case_id)}, {ratio.id: ratio for ratio in ctx.store.ratios(ctx.case_id)}
    conflicts, sources = {conflict.id: conflict for conflict in ctx.store.conflicts(ctx.case_id)}, page_sources(ctx)
    waiting = [sentence for section in ctx.store.report(ctx.case_id).sections for sentence in section.sentences if sentence.kind == "fact" and sentence.citation_result is None]
    ctx.say("citation_checker", f"Checking {len(waiting)} factual sentences against their sources", "started")
    if waiting:
        with ThreadPoolExecutor(config()["limits"]["citation_checks_at_once"], thread_name_prefix="citations") as pool:
            for job in [pool.submit(_check_sentence, ctx.child(), sentence, facts, ratios, conflicts, sources) for sentence in waiting]:
                job.result()
    weak = [sentence for section in ctx.store.report(ctx.case_id).sections for sentence in section.sentences if sentence.kind == "fact" and sentence.citation_result != "supported"]
    ctx.say("citation_checker", f"{len(weak)} sentences aren't fully supported" if weak else "Every factual sentence is supported", "finished")
    return weak


def leave_out_unsupported(ctx: "Context") -> int:
    """PRD 7.2, step 8: a sentence that its source still doesn't fully support after one rewrite is removed. The report says how many were."""
    report, removed = ctx.store.report(ctx.case_id), 0
    for section in report.sections:
        weak = [sentence for sentence in section.sentences if sentence.kind == "fact" and sentence.citation_result != "supported"]
        if not weak:
            continue
        kept = [sentence for sentence in section.sentences if sentence not in weak]
        removed += len(weak)
        if not kept and not section.actions:
            kept = [Sentence(id=new_id("sent"), text="No statement in this section was fully supported by its source, so none is shown.", kind="judgement")]
        ctx.store.save_section(ctx.case_id, report.id, Section(key=section.key, sentences=kept, actions=section.actions))
    if removed:
        words = f"Left out: {removed} statement{'s' if removed > 1 else ''}, because the cited source didn't fully support {'them' if removed > 1 else 'it'}."
        coverage = next((section for section in ctx.store.report(ctx.case_id).sections if section.key == "coverage"), None)
        if coverage:
            ctx.store.save_section(ctx.case_id, report.id, Section(key="coverage", sentences=[*coverage.sentences, Sentence(id=new_id("sent"), text=words, kind="judgement")], actions=coverage.actions))
        ctx.say("citation_checker", words)
    return removed


def _repeats(new: Sentence, others: list[Sentence]) -> bool:
    """True if a sentence says what another one already says. After a rewrite, a live report had its contradictions twice."""
    figures = lambda sentence: set(re.findall(r"\d[\d,.]*\d|\d", sentence.text))  # noqa: E731
    return any(SequenceMatcher(None, new.text.casefold(), other.text.casefold()).ratio() > 0.8 or (len(figures(new)) >= 2 and figures(new) == figures(other) and set(new.fact_ids) == set(other.fact_ids)) for other in others)


def _rewrite(ctx: "Context", material: dict[str, Any]) -> None:
    """One rewrite of the weak sentences only. The supported ones stay as they are."""
    report = ctx.store.report(ctx.case_id)
    sections = [section for section in report.sections if any(sentence.kind == "fact" and sentence.citation_result != "supported" for sentence in section.sentences)]
    ctx.say("writer", f"Rewriting unsupported sentences in {len(sections)} sections", "started")
    with ThreadPoolExecutor(config()["limits"]["sections_at_once"], thread_name_prefix="writer") as pool:
        for job in [pool.submit(_rewrite_section, ctx.child(), report.id, section, material) for section in sections]:
            job.result()
    ctx.say("writer", "The rewritten sentences are ready", "finished")


def _rewrite_section(ctx: "Context", report_id: str, section: Section, material: dict[str, Any]) -> None:
    weak = [sentence for sentence in section.sentences if sentence.kind == "fact" and sentence.citation_result != "supported"]
    user = as_json({"section": section.key, "task": "Rewrite only these sentences so their cited evidence fully supports them. Leave out what can't be supported, without saying that you left it out. Submit only the corrected sentences.",
                    "sentences_to_fix": [{"text": sentence.text, "fact_ids": sentence.fact_ids, "ratio_ids": sentence.ratio_ids, "conflict_ids": sentence.conflict_ids, "problem": sentence.citation_reason} for sentence in weak], **material})
    kept = {sentence.id for sentence in section.sentences}
    changed = lambda: not kept & {sentence.id for item in ctx.store.report(ctx.case_id).sections if item.key == section.key for sentence in item.sentences}  # noqa: E731
    try:
        run_agent(ctx, "writer", "write", prompt("report_writer"), user, steps=4, finished=changed, unfinished=lambda: f"Call submit_section with key {section.key}.", name=f"writer_{section.key}")
    except ModelFailed as error:
        ctx.say("writer", f"{error}. The unsupported sentences stay marked")
    if not changed():
        return
    new = next(item for item in ctx.store.report(ctx.case_id).sections if item.key == section.key).sentences
    # The corrected sentences take the place of the first weak one, and the rest of the section returns unchanged.
    position = section.sentences.index(weak[0])
    rest = [sentence for sentence in section.sentences if sentence not in weak]
    fresh: list[Sentence] = []
    for sentence in new:
        if not _repeats(sentence, [*rest, *fresh]):
            fresh.append(sentence)
    before = sum(1 for sentence in section.sentences[:position] if sentence not in weak)
    ctx.store.save_section(ctx.case_id, report_id, Section(key=section.key, sentences=[*rest[:before], *fresh, *rest[before:]], actions=section.actions))
