"""Turns ratios, trends, events, conflicts and claims into findings (A2.2, A2.5, TECH_SPEC 7.4)."""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..schemas import Claim, Conflict, Document, Fact, Finding, Ratio
from ..settings import config, event_rules
from .figures import fact_amount, same_company
from .levels import show
from .lender import LEASES_ONLY, ON_DEMAND, OUR_LOAN
from .sources import COMPANY_CLAIM, INTERESTED, NOT_USED, OFFICIAL, RELIABLE, source_class

_SEVERITY = {"high": "high", "warning": "medium"}


def make_finding(source_type: str, source_id: str, code: str, family: str, severity: str, summary: str, **rest) -> Finding:
    return Finding(id=f"find_{secrets.token_hex(4)}", source_type=source_type, source_id=source_id, code=code, family=family, severity=severity, severity_after=severity, summary=summary, **rest)


def fails_core_test(ratio: Ratio, goal: str, legal_cet1: Decimal | None = None) -> bool:
    """A failed core test can never be lowered by the Decision agent (PRD 7.3)."""
    rules = config()["core_tests"]
    if ratio.code not in rules["never_lowered"]:
        return False
    if ratio.value is None:  # Nothing to pay, but the business loses cash: that counts as below 1.00x
        return ratio.code in ("L16", "L17") and goal == "lender" and ratio.level == "high"
    limits = {"lender": {**rules["lender"], **rules["bank_minimums"], **({"K1": legal_cet1} if legal_cet1 else {})}, "startup": {"M4": Decimal(0)}}.get(goal, {})
    return ratio.code in limits and Decimal(ratio.value) < limits[ratio.code]


def from_ratios(ratios: list[Ratio], *, goal: str, l1_exception: str | None, legal_cet1: Decimal | None = None) -> list[Finding]:
    findings = []
    for ratio in ratios:
        if ratio.case_name != "base" or not ratio.sets_level or ratio.level not in _SEVERITY or not ratio.family:
            continue
        severity, notes = _SEVERITY[ratio.level], ""
        low_cover = ratio.code == "L1" and ratio.value is not None and Decimal(ratio.value) < config()["core_tests"]["lender"]["L1"]
        if low_cover and severity == "high" and l1_exception and ratio.level_source != "covenant":
            severity, notes = "medium", f" Counts as a Warning, because the {l1_exception} applies."
        capped = " No professional benchmark, so capped at Warning." if ratio.capped else ""
        findings.append(make_finding("ratio", ratio.id, ratio.code, ratio.family, severity, f"{ratio.code} {ratio.name}: {ratio.display}.{notes}{capped}",
                                     counts=severity == "high" or ratio.warnings_count, can_lower=not fails_core_test(ratio, goal, legal_cet1)))
    return findings


def on_demand_risk(ratios: list[Ratio]) -> list[Finding]:
    """A3.3: the second L17, as if the bank asked for everything. A listed risk that never changes the decision."""
    base = {ratio.variant: ratio for ratio in ratios if ratio.code == "L17" and ratio.case_name == "base"}
    called, normal = base.get(ON_DEMAND), base.get("main")
    if not (called and normal and called.value is not None):
        return []
    text = f"If the bank asks for every loan that it can call back at any time, 12-month cash cover (L17) is {called.display}, not {normal.display}. A listed risk. It doesn't change the decision."
    return [make_finding("ratio", called.id, "L17-on-demand", "short_term_cash", "low", text, counts=False)]


def listed_risks(ratios: list[Ratio]) -> list[Finding]:
    """Risks that the rules only list: our own loan would push a ratio into High, large leases, and a capital requirement that will rise."""
    main, found = {ratio.code: ratio for ratio in ratios if ratio.case_name == "base" and ratio.variant == "main"}, []

    def add(ratio: Ratio, text: str) -> None:
        found.append(make_finding("ratio", ratio.id, f"{ratio.code}-risk", ratio.family or "debt_load", "low", f"{text} A listed risk. It doesn't change the decision.", counts=False))

    for ratio in ratios:
        now = main.get(ratio.code)
        if ratio.variant == OUR_LOAN and now and now.level != "high" and ratio.level == "high":
            add(ratio, f"With our loan added, {ratio.name.lower()} ({ratio.code}) moves from {now.display} to {ratio.display}, which is High.")
        if ratio.variant == "main" and ratio.case_name == "base" and ratio.code == "L4" and LEASES_ONLY in ratio.notes:
            add(ratio, "The company has large leases and no positive EBITDA.")
        if ratio.code == "K1" and ratio.variant.startswith("against ") and now and ("healthy", "warning", "high").index(ratio.level or "healthy") > ("healthy", "warning", "high").index(now.level or "healthy"):
            add(ratio, f"The bank's capital requirement will rise ({ratio.variant}). The CET1 ratio would then be {'High risk' if ratio.level == 'high' else 'a Warning'}.")
    return found


# Ratios with the company's debt in them. A change says nothing if one year's debt leaves out bonds or leases that the other has
DEBT_RATIOS = {"L3", "L4", "L5", "L8"}


def trend_findings(yearly: list[list[Ratio]], shown: list[Ratio] | None = None, same_debt: list[bool] | None = None) -> list[Finding]:
    """A Warning* if a ratio got worse by 25% in one year, or worse in each of the last three years. yearly is newest first.

    shown: the ratios of the report, if they cover the last 12 months and not a full year. The finding then belongs to those.
    same_debt: for each year and the one before it, whether their debt has the same parts."""
    rule, levels = config()["aggregation"]["trend"], config()["levels"]
    series: list[dict[tuple[str, str | None], Ratio]] = [
        {(ratio.code, ratio.basis): ratio for ratio in ratios if ratio.case_name == "base" and ratio.sets_level and ratio.variant == "main" and ratio.value is not None and ratio.code in levels} for ratios in yearly]
    in_report = {(ratio.code, ratio.basis): ratio for ratio in shown or [] if ratio.case_name == "base" and ratio.sets_level and ratio.variant == "main"}
    findings = []
    for key, now in (series[0] if series else {}).items():
        own = in_report.get(key, now)
        if "high" in (now.level, own.level) or now.family is None:
            continue
        values = [Decimal(now.value)]
        for index, year in enumerate(series[1:]):
            if key not in year or (now.code in DEBT_RATIOS and same_debt is not None and not same_debt[index]):
                break
            values.append(Decimal(year[key].value))
        if len(values) < 2 or values[1] <= 0:
            continue
        sign = 1 if levels[now.code]["better"] == "higher" else -1
        changes = [(newer - older) * sign for newer, older in zip(values, values[1:])]
        fall = -changes[0] / values[1]
        years = rule["years_in_a_row"]
        if fall >= rule["worse_in_one_year"]:
            text = f"{now.code} {now.name} got worse by {(fall * 100).quantize(Decimal(1))}% in one year, to {now.display}"
        elif len(changes) >= years and all(change < 0 for change in changes[:years]):
            text = f"{now.code} {now.name} got worse in each of the last {years} years, to {now.display}"
        else:
            continue
        if own is not now and now.period:
            text += f" ({re.sub(r'(20[0-9]{2})-([0-9]{2})-([0-9]{2})', lambda day: f'{date.fromisoformat(day[0]):%d %B %Y}'.lstrip('0'), now.period)})"
        findings.append(make_finding("trend", own.id, f"{now.code}-trend", now.family, "medium", text, counts=False))
    return findings


@dataclass
class EventContext:
    """What the notes of A2.5 need besides the event itself."""
    company: str = ""
    as_of: date | None = None
    l16: Decimal | None = None
    l17: Decimal | None = None
    l17_renewed: Decimal | None = None  # As if a renewed loan is due on its new date
    profit: Decimal | None = None  # Average yearly profit before tax of the last three years
    fines: Decimal | None = None  # Of the last 12 months, and older open ones
    met_after_waiver: bool = False
    official: list[Fact] = field(default_factory=list)  # Facts from Tier A or B


# Words that make a fine serious, whatever the researcher called it: it then never gets the size test.
_SERIOUS = re.compile(r"fraud|false|misstat|brib|corrupt|launder|\baml\b|anti-money|licen[cs]e|revok|suspend|prohibit|\bban(ned)?\b|欺诈|欺詐|洗钱|洗錢|贿赂|賄賂|牌照|吊销|吊銷", re.I)


def fine_is_small(facts: list[Fact], around: EventContext, goal: str) -> bool:
    """The size test of A2.5: all penalties are 5% or less of the average profit before tax, and none is about fraud, bribery, money laundering or a licence. Never for a start-up."""
    if goal == "startup" or around.fines is None or around.profit is None or around.profit <= 0:
        return False
    return not any(_SERIOUS.search(f"{fact.text_value or ''} {fact.quote}") for fact in facts) and around.fines <= around.profit * config()["news"]["fine_share_at_most"]


def waiver_is_settled(around: EventContext, codes: set[str]) -> bool:
    """An ended waiver is Medium only if all four points of A2.5 are true."""
    limits: dict[str, dict[str, Decimal]] = {"waived_limit_before": {}, "waived_limit_latest_figure": {}}
    for fact in around.official:
        if fact.item in limits and fact.value is not None and same_company(fact.company, around.company):
            limits[fact.item].setdefault(" ".join((fact.text_value or "").casefold().split()), fact_amount(fact))
    before, now = limits["waived_limit_before"], limits["waived_limit_latest_figure"]
    inside = bool(before) and all(name in now and (now[name] <= limit if name.startswith("at most") else name.startswith("at least") and now[name] >= limit) for name, limit in before.items())
    pays = all(value is not None and value >= 1 for value in (around.l16, around.l17))
    return around.met_after_waiver and inside and not codes & {"waiver_request", "audit_going_concern"} and pays


def from_events(facts: list[Fact], documents: dict[str, Document], goal: str, *, hidden_debt_high: bool = False, around: EventContext | None = None) -> list[Finding]:
    """A2.5: only an official source confirms an event. One event counts once, however many reports repeat it."""
    around = around or EventContext()
    grouped: dict[str, list[tuple[Fact, str]]] = {}
    rules = event_rules()
    for fact in facts:
        rule = rules.get(fact.event_rule or "")
        document = documents.get(fact.page_id)
        if rule is None or document is None or goal not in rule.get("goals", [goal]):
            continue
        kind = source_class(document.document_type, document.tier)
        if document.document_type == "credit_rating" and rule.get("rating_action"):
            kind = OFFICIAL  # A rating agency confirms its own rating action, and nothing else (A2.5)
        if kind != NOT_USED:
            grouped.setdefault(fact.event_rule, []).append((fact, kind))
    findings, codes = [], set(grouped)
    settled = "waiver_ended" in codes and waiver_is_settled(around, codes)
    for code, reports in grouped.items():
        rule, kinds = rules[code], {kind for _, kind in reports}
        best = next(kind for kind in (OFFICIAL, RELIABLE, COMPANY_CLAIM, INTERESTED) if kind in kinds)
        fact = next(fact for fact, kind in reports if kind == best)
        severity, confirmed = rule["severity"], best == OFFICIAL
        if best == INTERESTED:  # A claim to test, Medium until someone independent confirms the evidence
            severity, confirmed = "medium", False
        extra = ""
        if code == "fine" and severity == "high" and fine_is_small([fact for fact, _ in reports], around, goal):
            severity, extra = "medium", f". All penalties together are {show(around.fines / around.profit, 'percent')} of the average yearly profit before tax, 5% or less"
        if code == "waiver_ended":
            ended = max((fact.period_end for fact, _ in reports if fact.period_end), default=None)
            if ended and around.as_of and (around.as_of - ended).days > config()["news"]["waiver_counts_days"]:
                severity, confirmed, extra = "low", True, ". It ended more than 12 months ago, so it is only listed"
            elif settled:
                severity, extra = "medium", ". The company meets the old limits again, and nothing new was asked for"
        if code == "loan_renewed" and around.l17_renewed is not None and around.l17_renewed >= 1 and "waiver_request" not in codes and ("waiver_ended" not in codes or settled):
            severity, confirmed, extra = "low", True, ". A routine renewal: 12-month cash cover is 1.00x or more, and there was no waiver. It is only listed"
        already_counted = code in ("13.13", "13.16") and hidden_debt_high
        source = {OFFICIAL: "confirmed by an official source", RELIABLE: f"reported by {len({documents[f.page_id].origin for f, k in reports if k == RELIABLE})} news source(s), not confirmed",
                  COMPANY_CLAIM: "stated by the company, not confirmed", INTERESTED: "claimed by an interested party"}[best]
        family = "hidden_debt" if already_counted else rule.get("family", "recent_events")
        findings.append(make_finding("event", fact.id, code, family, severity, f"{rule['text']} ({source}){extra}", confirmed=confirmed, counts=severity not in ("medium", "low")))
    return findings


def from_claims(claims: list[Claim]) -> list[Finding]:
    """A contradicted claim is a finding. A contradicted key claim also fails the start-up core test."""
    return [make_finding("claim", claim.id, "claim", "conflicts", "high" if claim.key else "medium", f"Claim contradicted: {claim.text}", counts=False, can_lower=not claim.key)
            for claim in claims if claim.label == "contradicted"]


def from_conflicts(conflicts: list[Conflict], severities: dict[str, tuple[str, str]]) -> list[Finding]:
    """severities holds (severity, family) for each open conflict, worked out by the engine."""
    return [make_finding("conflict", conflict.id, conflict.type, severities[conflict.id][1], severities[conflict.id][0], f"Open conflict ({conflict.type}): {conflict.likely_explanation}", counts=False)
            for conflict in conflicts if conflict.state == "open" and conflict.id in severities]
