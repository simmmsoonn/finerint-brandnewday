"""Severity, families, confidence and the best verdict allowed (Finance Reference A2.2 to A2.5, A2.7). No AI."""
from __future__ import annotations

import re
from collections import defaultdict
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..schemas import DecimalText, Decision, Fact, Finding, Judgement, Question
from ..settings import checklist, config

RANKED: dict[str, list[str]] = {
    "lender": ["lend", "lend_with_conditions", "no_lend_for_now", "no_lend"],
    "equity": ["buy", "hold", "sell"],
    "startup": ["invest", "invest_with_conditions", "dont_invest_for_now", "dont_invest"],
}
_GOOD = {goal: words[0] for goal, words in RANKED.items()}
_MIDDLE = {"lender": "lend_with_conditions", "equity": "hold", "startup": "invest_with_conditions"}
# Information is missing. A share has no word of its own for this: it is a Hold with missing_information set (TECH_SPEC 2).
_WAIT = {"lender": "no_lend_for_now", "equity": "hold", "startup": "dont_invest_for_now"}
_BAD = {goal: words[-1] for goal, words in RANKED.items()}
SEVERITIES = ["low", "medium", "high", "critical"]
Core = Literal["pass", "fail", "unknown", "n/a"]


class VerdictInputs(BaseModel):
    """Everything A2.4 needs apart from the findings. Saved with the run, so a person can see why a row was used."""
    model_config = ConfigDict(validate_assignment=True)

    goal: Literal["lender", "equity", "startup"]
    company_type: Literal["ordinary", "bank", "insurer"] = "ordinary"
    interest_cover: Core = "n/a"  # L16 against 1.00x
    cash_cover: Core = "n/a"  # L17 against 1.00x
    cash_cover_without_lines: Core = "n/a"
    debt_service: Core = "n/a"  # L1 against 1.00x
    exception: str | None = None  # Refinancing or strong borrower exception for L1
    downside_failures: list[str] = Field(default_factory=list)
    failed_core: list[str] = Field(default_factory=list)  # Loan schedule, legal minimums, contradicted claims, M4
    loan_conditions: list[str] = Field(default_factory=list)
    too_little: list[str] = Field(default_factory=list)  # Reasons there is too little to decide
    expected_return: DecimalText | None = None
    required_return: DecimalText | None = None
    required_is_estimate: bool = False
    unchecked_rate: str | None = None  # Equity: the cost of equity from web pages that nobody has checked. It is shown, never used
    valuation_methods: int = 0
    methods_agree: bool = False
    regulator_action: bool = False
    public_offer_limit: str | None = None  # Start-up at a public offer (A5.4)
    second_run: str | None = None  # Why a failed core test or T3 is still "with conditions" at best (A3.2, A3.3, A3.10)
    second_look: str | None = None  # Why an expected return below 0% is a Hold at best (A4.7, A4.9)
    one_loss: list[list[str]] = Field(default_factory=list)  # Families that are High because of one and the same loss (A2.2)
    own_checks: dict[str, str] = Field(default_factory=dict)  # Ratio ID or "downside" -> a condition with a figure and a date
    check_by: str | None = None  # The date for a condition of our own
    confidence: Literal["high", "medium", "low"] = "medium"
    confidence_reason: str = ""
    notes: list[str] = Field(default_factory=list)


class Allowed(BaseModel):
    verdict: str
    row: str
    reasons: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    missing_information: bool = False


def missing_information(goal: str, verdict: str, allowed: Allowed) -> bool:
    """True if a decision rests on missing information: "for now", or a Hold that the table gives for that reason."""
    return verdict == _WAIT[goal] and (goal != "equity" or (allowed.verdict == verdict and allowed.missing_information))


def rank(goal: str, verdict: str) -> int:
    """0 is the most positive."""
    return RANKED[goal].index(verdict)


def more_cautious(goal: str, first: str, second: str) -> str:
    return max(first, second, key=lambda verdict: rank(goal, verdict))


# ------------------------------------------------------------------ families (A2.2)
def family_levels(findings: list[Finding], *, after: bool = True) -> dict[str, str]:
    """One result for each family, at its worst confirmed finding. Uncounted Warnings are left out."""
    worst: dict[str, str] = {}
    for finding in findings:
        severity = finding.severity_after if after else finding.severity
        if not finding.confirmed or severity in ("low", "critical") or (severity == "medium" and not finding.counts):
            continue
        if worst.get(finding.family) != "high":
            worst[finding.family] = "high" if severity == "high" else "warning"
    return worst


def _three_warnings(findings: list[Finding]) -> int:
    warnings = [name for name, level in family_levels(findings).items() if level == "warning"]
    return 1 if len(warnings) >= config()["aggregation"]["warning_families_for_one_high"] else 0


def _counted_once(high: list[str], one_loss: list[list[str]]) -> list[list[str]]:
    """Groups of High families that count as one, because one loss caused them all."""
    return [same for group in one_loss if len(same := [name for name in group if name in high]) > 1]


def count_high(findings: list[Finding], one_loss: list[list[str]] | None = None) -> tuple[list[str], int]:
    """Families that are High, plus one High if three or more families have Warnings. One loss counts once (A2.2)."""
    high = sorted(name for name, level in family_levels(findings).items() if level == "high")
    twice = sum(len(same) - 1 for same in _counted_once(high, one_loss or []))
    return high, len([name for name in high if name != "conflicts"]) - twice + _three_warnings(findings)


def _why_high(findings: list[Finding], high: list[str], inputs: VerdictInputs) -> list[str]:
    reasons = [f"High findings in: {_names(high)}"] if high else []
    reasons += [f"{_names(same)} are High because of the same loss, so they count once" for same in _counted_once(high, inputs.one_loss)]
    return reasons + (["Warnings in three or more families count as one High"] if _three_warnings(findings) else [])


def _names(families: list[str]) -> str:
    return ", ".join(config()["families"][name]["name"] for name in families)


# ------------------------------------------------------------------ confidence (A2.3)
def applies(goal: str, question: Question, *, loan_request: bool, secured: bool) -> bool:
    """False for a question about a loan request, or about security, when there is none (A2.3)."""
    rule = next((rule for rule in checklist(goal) if rule["id"] == question.id), {})
    return not (rule.get("needs_loan_request") and not loan_request) and not (rule.get("needs_security") and not secured)


def confidence(goal: str, questions: list[Question], *, loan_request: bool = False, secured: bool = False, caps: list[str] | None = None) -> tuple[str, str]:
    """Counts the open critical questions of A2.3. Questions about a loan request are left out if there is none."""
    rules = {rule["id"]: rule for rule in checklist(goal)}
    open_numbers: dict[int, list[str]] = defaultdict(list)
    single: list[str] = []
    for question in questions:
        rule = rules.get(question.id, {})
        if not question.critical or not applies(goal, question, loan_request=loan_request, secured=secured):
            continue
        if question.status not in ("verified", "single_source"):
            open_numbers[rule.get("critical_number", hash(question.id))].append(question.id)
        elif question.status == "single_source":
            single.append(question.id)
    names = ", ".join(sorted(name for group in open_numbers.values() for name in group))
    if len(open_numbers) >= 2:
        return "low", f"{len(open_numbers)} critical questions are open: {names}"
    if open_numbers:
        return "medium", f"One critical question is open: {names}"
    if single:
        return "medium", f"A key finding rests on a single source: {', '.join(sorted(single))}"
    if caps:
        return "medium", caps[0]
    return "high", "No critical question is open, and every key finding meets the two-source or clean Tier A rule"


# ------------------------------------------------------------------ the decision table (A2.4)
def best_verdict(inputs: VerdictInputs, findings: list[Finding]) -> Allowed:
    """Reads A2.4 from the top and stops at the first row that fits. "With conditions" always names one that can be checked (A2.7)."""
    allowed = _best_verdict(inputs, findings)
    if inputs.goal != "equity" and allowed.verdict == _MIDDLE[inputs.goal] and not allowed.conditions:
        return allowed.model_copy(update={"conditions": _own_conditions(inputs, findings)})
    return allowed


def _own_conditions(inputs: VerdictInputs, findings: list[Finding]) -> list[str]:
    """A condition for each High family that no rule names one for, with a figure and a date. It is our own choice, and says so."""
    made: dict[str, str] = {}
    by = f" by {inputs.check_by}" if inputs.check_by else ""
    for finding in sorted(findings, key=lambda finding: finding.source_id not in inputs.own_checks):
        if finding.confirmed and finding.severity_after == "high" and finding.family not in made:
            made[finding.family] = inputs.own_checks.get(finding.source_id) or f"Show an official document{by} that this is settled: {finding.summary.split(' (')[0].rstrip('.')}"
    texts = [*made.values(), *([inputs.own_checks["downside"]] if inputs.downside_failures and "downside" in inputs.own_checks else [])]
    if not texts:  # Only Warnings, in three or more families
        texts = [inputs.own_checks[finding.source_id] for finding in findings if finding.severity_after == "medium" and finding.counts and finding.source_id in inputs.own_checks][:3]
    return [f"{text} (our own choice)" for text in texts] or [f"Name one figure that must improve{by}, before any money goes out (our own choice)"]


def as_decided(allowed: Allowed, decision: Decision, inputs: VerdictInputs) -> Allowed:
    """What to show as the reason and the conditions. The Decision agent may be more careful than the rules. "With conditions" then still needs one that can be checked (A2.7)."""
    final = decision.final_draft_verdict or decision.verdict
    if inputs.goal == "equity" or final != _MIDDLE[inputs.goal] or allowed.verdict == final:
        return allowed
    by = f" by {inputs.check_by}" if inputs.check_by else ""
    asked = [text.rstrip(".") for text in decision.would_change_verdict[:2]]
    return allowed.model_copy(update={"reasons": [f"The rules alone allow {label(inputs.goal, allowed.verdict)}. The Decision agent was more careful, for the reasons given against"], "conditions": [f"Get this{by}, before any money goes out: {text} (our own choice)" for text in asked] or _own_conditions(inputs, [])})


def _best_verdict(inputs: VerdictInputs, findings: list[Finding]) -> Allowed:
    allowed = _first_row(inputs, findings)
    # Unproven bank lines: the figure with lines picks the row, but a worse row without them limits the step.
    if inputs.goal == "lender" and inputs.cash_cover_without_lines != "n/a":
        without = _first_row(inputs.model_copy(update={"cash_cover": inputs.cash_cover_without_lines}), findings)
        if rank("lender", without.verdict) > rank("lender", allowed.verdict):
            return Allowed(verdict=more_cautious("lender", allowed.verdict, "lend_with_conditions"), row="Unproven bank lines (A2.4)",
                           reasons=[*allowed.reasons, "Without the undrawn bank lines, the result would be worse"],
                           conditions=[*allowed.conditions, "Prove that the undrawn bank lines are committed and don't expire within 12 months"])
    if inputs.goal == "startup" and inputs.public_offer_limit and rank("startup", inputs.public_offer_limit) > rank("startup", allowed.verdict):
        return Allowed(verdict=inputs.public_offer_limit, row="Price check at a public offer (A5.4)", reasons=["The listed equity test gives a more cautious result, or couldn't be run"],
                       conditions=[*allowed.conditions, "Complete the valuation at the offer price"])
    return allowed


def _first_row(inputs: VerdictInputs, findings: list[Finding]) -> Allowed:
    goal = inputs.goal
    good, middle, wait, bad = _GOOD[goal], _MIDDLE[goal], _WAIT[goal], _BAD[goal]
    ordinary_loan = goal == "lender" and inputs.company_type == "ordinary"

    critical = [finding for finding in findings if finding.severity_after == "critical"]
    if confirmed := [finding.summary for finding in critical if finding.confirmed]:
        return Allowed(verdict=bad, row="Critical event confirmed", reasons=confirmed)

    high, count = count_high(findings, inputs.one_loss)
    if not ordinary_loan and count >= config()["aggregation"]["high_families_for_bad_decision"]:
        return Allowed(verdict=bad, row="High findings in two or more families", reasons=_why_high(findings, high, inputs))

    failed = list(inputs.failed_core)
    if ordinary_loan and inputs.interest_cover == "fail" and inputs.cash_cover == "fail" and not inputs.second_run:
        failed.append("L16 and L17 are both below 1.00x in the base case")
    expected = Decimal(inputs.expected_return) if inputs.expected_return is not None else None
    if goal == "equity" and expected is not None and expected < config()["equity"]["sell_below"] and not inputs.second_look:
        failed.append(f"The expected yearly return after trading costs is {(expected * 100).quantize(Decimal('0.1'))}%, below 0%")
    if failed:
        return Allowed(verdict=bad, row="Core test fails", reasons=failed)

    unconfirmed = [finding.summary for finding in findings if not finding.confirmed and finding.severity_after in ("critical", "high")]
    if unconfirmed:
        return Allowed(verdict=wait, missing_information=True, row="Critical or High event possible but not confirmed", reasons=unconfirmed, conditions=["Ask the company about each event, and find an official source"])
    if goal == "startup" and inputs.regulator_action:
        return Allowed(verdict=wait, missing_information=True, row="Regulator action against the main business", reasons=["A regulator has confirmed action against the main business"])
    unknown = list(inputs.too_little)
    if ordinary_loan:
        unknown += [f"{name} can't be calculated" for name, state in (("L16", inputs.interest_cover), ("L17", inputs.cash_cover)) if state == "unknown"]
    if unknown:
        return Allowed(verdict=wait, missing_information=True, row="Too little information for the core test", reasons=unknown)

    if inputs.confidence == "low":
        return Allowed(verdict=wait, missing_information=True, row="Confidence is Low", reasons=[inputs.confidence_reason])

    if ordinary_loan:
        border = [inputs.second_run] if inputs.second_run else []
        if (inputs.interest_cover == "fail") != (inputs.cash_cover == "fail"):
            border.append("Only one of L16 and L17 is below 1.00x: " + ("L16" if inputs.interest_cover == "fail" else "L17"))
        if inputs.debt_service == "fail" and not inputs.exception:
            border.append("L1 is below 1.00x, and neither the refinancing nor the strong borrower exception applies")
        if border:
            return Allowed(verdict=middle, row="Core test is borderline", reasons=border, conditions=["Get a refinancing plan that names each lender, amount and date", *inputs.loan_conditions])
    if goal == "equity":
        if inputs.second_look:
            return Allowed(verdict=middle, row="A second result says Hold (A4.7, A4.9)", reasons=[inputs.second_look])
        few = config()["equity"]["minimum_methods"]
        if expected is None and 0 < inputs.valuation_methods < few:  # Peers alone never fail the core test
            return Allowed(verdict=middle, row="Fewer than two valuation methods, or the methods disagree", reasons=["Fewer than two valuation methods could be used"])
        required = Decimal(inputs.required_return) if inputs.required_return is not None else None
        if expected is not None and required is not None and expected < required:
            return Allowed(verdict=middle, row="Core test is borderline", reasons=[f"The expected yearly return is {(expected * 100).quantize(Decimal('0.1'))}%, below the required {(required * 100).quantize(Decimal('0.1'))}%"])
        if inputs.required_is_estimate:
            return Allowed(verdict=wait, missing_information=True, row="Too little information for the core test", reasons=[inputs.unchecked_rate or "The cost of equity wasn't found, so the return can't be shown to be high enough"])
        if inputs.valuation_methods < few or not inputs.methods_agree:
            why = "Fewer than two valuation methods could be used" if inputs.valuation_methods < few else "The valuation methods don't all give a value more than 5% above the price after trading costs"
            return Allowed(verdict=middle, row="Fewer than two valuation methods, or the methods disagree", reasons=[why])

    reasons = [*_why_high(findings, high, inputs), *inputs.downside_failures]
    conditions = list(inputs.loan_conditions)
    if reasons or conditions:
        if goal != "equity" and reasons:
            conditions += _own_conditions(inputs, findings)
        return Allowed(verdict=middle, row="Any High finding, the downside case fails, or a loan condition is open", reasons=reasons or ["A key claim or the price of the round isn't proven yet" if goal == "startup" else "A loan condition is open"], conditions=conditions)
    return Allowed(verdict=good, row="None of the above", reasons=["No row above applies"])


# ------------------------------------------------------------------ limits on the Decision agent (PRD 7.3)
def lower(severity: str) -> str:
    return SEVERITIES[max(0, SEVERITIES.index(severity) - 1)]


def same_risk(finding: Finding, cited: list[Fact]) -> bool:
    """Whether one of the cited facts is about the risk of this finding. A fact about the dividend never excuses too much debt."""
    words = (config()["families"].get(finding.family) or {}).get("about")
    text = [f"{fact.item.replace('_', ' ')} {fact.text_value or ''} {fact.quote}" for fact in cited]
    if words:
        return any(re.search(words, line, re.I) for line in text)
    told = {word for word in re.findall(r"[a-z]{5,}", finding.summary.lower()) if word not in _COMMON}  # Events: the same words as the event itself
    return not told or finding.source_id in {fact.id for fact in cited} or any(len({word for word in told if word[:5] in line.lower()}) >= min(2, len(told)) for line in text)


_COMMON = {"confirmed", "official", "source", "company", "reported", "sources", "stated", "another", "other", "which", "their", "there", "because", "about", "after", "before"}


def apply_judgements(findings: list[Finding], judgements: list[Judgement]) -> list[Finding]:
    """Lowers a finding by one level where the agent gave a reason and a source. Critical findings never move, and only one High finding can."""
    answers = {judgement.finding_id: judgement for judgement in judgements}
    high = [finding for finding in findings if finding.severity == "high" and finding.can_lower and (found := answers.get(finding.id)) and found.answer == "lower" and found.source_fact_ids]
    if len(high) > 1:
        for finding in high:
            del answers[finding.id]
    changed = []
    for finding in findings:
        judgement = answers.get(finding.id)
        lowered = judgement is not None and judgement.answer == "lower" and finding.can_lower and finding.severity != "critical" and judgement.source_fact_ids
        changed.append(finding.model_copy(update={"severity_after": lower(finding.severity) if lowered else finding.severity}))
    return changed


def check_decision(decision: Decision, findings: list[Finding], inputs: VerdictInputs, known_facts: set[str] | dict[str, Fact]) -> tuple[list[str], Allowed, list[Finding]]:
    """Problems with a proposed decision, and the best verdict allowed once its lowered findings are counted."""
    problems: list[str] = []
    known = {finding.id: finding for finding in findings}
    answered = [judgement.finding_id for judgement in decision.judgements]
    if missing := set(known) - set(answered):
        problems.append(f"No judgement was given for: {', '.join(sorted(missing))}")
    if len(answered) != len(set(answered)):
        problems.append("A finding was judged twice")
    for judgement in decision.judgements:
        finding = known.get(judgement.finding_id)
        if finding is None:
            problems.append(f"Unknown finding {judgement.finding_id}")
            continue
        if unknown := set(judgement.source_fact_ids) - set(known_facts):
            problems.append(f"{finding.id} cites unknown facts: {', '.join(sorted(unknown))}")
        if judgement.answer != "lower":
            continue
        if finding.severity == "critical":
            problems.append(f"{finding.id} is Critical and can never be lowered")
        elif not finding.can_lower:
            problems.append(f"{finding.id} can never be lowered, because it is a failed core test")
        elif not judgement.source_fact_ids:
            problems.append(f"{finding.id} was lowered without a cited source")
        elif isinstance(known_facts, dict) and finding.severity == "high" and not same_risk(finding, [known_facts[name] for name in judgement.source_fact_ids if name in known_facts]):
            problems.append(f"{finding.id} was lowered with a fact about something else. Cite a fact about this same risk, or keep it")
    lowered = [judgement.finding_id for judgement in decision.judgements if judgement.answer == "lower" and judgement.finding_id in known and known[judgement.finding_id].severity == "high"]
    if len(lowered) > 1:
        problems.append(f"Only one High finding can be lowered, and {len(lowered)} were: {', '.join(lowered)}. Lower the one with the strongest fact, and keep the others")
    after = apply_judgements(findings, decision.judgements)
    allowed = best_verdict(inputs, after)
    if decision.verdict not in RANKED[inputs.goal]:
        problems.append(f"The verdict must be one of: {', '.join(RANKED[inputs.goal])}")
        return problems, allowed, after
    if rank(inputs.goal, decision.verdict) < rank(inputs.goal, allowed.verdict):
        problems.append(f"'{decision.verdict}' is more positive than the best verdict allowed, '{allowed.verdict}' ({allowed.row})")
    if decision.verdict == _BAD[inputs.goal] and allowed.verdict != decision.verdict:
        problems.append(f"'{decision.verdict}' needs a rule in the decision table behind it, and none applies")
    return problems, allowed, after


def strictest(runs: list[Decision]) -> list[Judgement]:
    """The strictest judgement for each finding when the runs agree on the verdict (TECH_SPEC 7.6)."""
    order = {"unclear": 0, "keep": 1, "lower": 2}
    chosen: dict[str, Judgement] = {}
    for run in runs:
        for judgement in run.judgements:
            if judgement.finding_id not in chosen or order[judgement.answer] < order[chosen[judgement.finding_id].answer]:
                chosen[judgement.finding_id] = judgement
    return list(chosen.values())


def label(goal: str, verdict: str) -> str:
    return config()["decision_labels"][goal][verdict]


def headline(goal: str, verdict: str, *, loan_request: bool) -> str:
    """The decision as a reader should see it (A2.7): "Model result: Lend (covers the borrower only, …)". Without that, "Lend" alone reads like a loan was approved."""
    words = config()["labels"]
    return f"{words['model_result']}: {label(goal, verdict)}" + ("" if goal != "lender" or loan_request else f" ({words['borrower_only']})")


def without_decision(text: str, goal: str) -> str:
    """A sentence that stands after the decision doesn't say it again. A live report read "Hold. Hold: the proof is too thin"."""
    names = sorted({str(name) for name in config()["decision_labels"][goal].values()}, key=len, reverse=True)
    words = re.sub(rf"^(?:(?:analysis|model) result:\s*)?(?:{'|'.join(map(re.escape, names))})\s*[:.,;–—-]+\s*", "", text.strip(), flags=re.I)
    return words[:1].upper() + words[1:] if words else text


def missing_reason(reasons: list[str]) -> str:
    """What was missing, as the reason in one line. Such as "The cost of equity wasn't found, so the return can't be shown to be high enough"."""
    first = next((reason.strip().rstrip(".") for reason in reasons if reason.strip() and reason != "No row above applies"), "")
    return first if not first or re.search(r"\b(is|are|was|were|wasn['’]t|weren['’]t|isn['’]t|aren['’]t|can['’]t|has|have|open|missing|found)\b", first) else f"{first} wasn't found"


def disclosure(goal: str, company: str, *, target: bool = False) -> str:
    """The note that stands close to the decision in every report (A2.7), or nothing if the settings leave it out. target: whether the report shows a target price."""
    words = config()["labels"]
    if not words["show_disclosure"]:
        return ""
    return " ".join([words["disclosure_start"].format(company=company), words["disclosure_loan"] if goal == "lender" else words["disclosure_security"], *([words["disclosure_target"]] if target and goal != "lender" else [])])


def step(goal: str, verdict: str, missing: bool = False) -> str:
    """The step of A2.4 behind a decision. A Hold for missing information isn't the same step as "Watch"."""
    return config()["step_if_information_is_missing"][goal] if missing else config()["steps"][goal][verdict]
