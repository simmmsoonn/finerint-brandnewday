"""Joins the calculators: facts in; ratios, findings, confidence and the best verdict allowed out. No AI, no database."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable

from pydantic import ValidationError

from ..schemas import Case, Claim, Conflict, Document, Fact, Finding, Question, Ratio
from ..settings import config
from .changes import latest_changes
from .pressure import listed_pressure
from .equity import Valuation, equity_ratios, pre_tax_profit, value_shares
from .figures import D, Fig, History, SourceInfo, build_history, code, fact_amount, into_accounts, is_in_sector, plus, similar_company
from .shares import in_priced_shares
from .financials import ONLY_A_LOSS, bank_ratios, insurer_ratios
from .findings import EventContext, from_claims, from_conflicts, from_events, from_ratios, listed_risks, make_finding, on_demand_risk, trend_findings
from .lender import NO_OWNER_LOAN, Base, breached_covenants, clean_base, covers, lender_ratios, same_debt_parts, shown_again, strain
from .levels import family_of, show
from .loans import NO_SCHEDULE, CoverTest, answered, application_conditions, check_loan, classify, loan_terms, repayment_plans, test_cover, trade_loans
from .startup import startup_ratios
from .verdict import Allowed, VerdictInputs, best_verdict, confidence, count_high

# A missed payment or a broken loan condition: loans that the bank can call back then count in full (A3.3).
BROKEN_LOAN = {"A3.6-1", "A3.6-5", "13.19"}
# An equity run on a normal company also reports these lender families (A2.2).
EQUITY_LENDER_FAMILIES = {"interest_cover", "debt_load", "short_term_cash", "currency", "hidden_debt"}


@dataclass
class Evidence:
    case: Case
    facts: list[Fact] = field(default_factory=list)
    documents: dict[str, Document] = field(default_factory=dict)  # page ID -> its document
    questions: list[Question] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
    inside_borrowings: set[str] = field(default_factory=set)  # Kinds of debt that the borrowings line holds already, such as convertible_bonds


@dataclass
class Results:
    ratios: list[Ratio]
    findings: list[Finding]
    inputs: VerdictInputs
    allowed: Allowed
    assumptions: list[str]
    history: History
    valuation: Valuation | None = None

    def ratio(self, code: str, case: str = "base", variant: str = "main") -> Ratio | None:
        return next((ratio for ratio in self.ratios if (ratio.code, ratio.case_name, ratio.variant) == (code, case, variant)), None)


def sector_key(text: str | None) -> str | None:
    """The sector with limits of its own that the company itself works in, or None. A maker of power tools isn't a utility."""
    return next((name for name in config()["sector_levels"] if is_in_sector(text, name)), None)


def proven_sector(history: History) -> str | None:
    """The sector case that a stored document shows (A3.4). Long-contract infrastructure needs its contracts too. What a user typed isn't proof."""
    words = history.said("sector_evidence")
    found = sector_key(words)
    return None if found == "long_contract_infrastructure" and not re.search(r"contract|concession|year|regulat", words) else found


def legal_cet1(case: Case, history: History) -> Decimal:
    """The legal CET1 minimum without buffers (A4.9): 4.5% in Hong Kong, 5% for a mainland bank, and elsewhere what the bank's own regulator sets."""
    hong_kong, place = config()["core_tests"]["bank_minimums"]["K1"], (case.company.place_of_registration or "").lower()
    if case.company.hong_kong_incorporated or "hong kong" in place:
        return hong_kong
    if re.search(r"china|\bprc\b|mainland|beijing|shanghai|shenzhen", place):
        return config()["bank"]["mainland_cet1_minimum"]
    stated = history.current.get("cet1_minimum")
    return stated.value if stated and Decimal("0.04") <= stated.value < config()["bank"]["lowest_requirement_with_buffers"] else hong_kong


def tested_company(case: Case) -> str:
    """The company whose figures are tested: the parent, if it signs a full guarantee for a business under 1 year old (A3.10)."""
    intake = case.intake
    if case.goal == "lender" and intake.parent_company and intake.parent_guarantee and classify(intake, listed=is_listed(case), stated=case.borrower_type)[0] == "new_business":
        return intake.parent_company
    return case.company.legal_name


def is_listed(case: Case) -> bool:
    return bool(case.company.listed_on_hkex or case.company.stock_code)


def has_loan_request(case: Case) -> bool:
    return case.goal == "lender" and case.intake.amount is not None and bool(case.intake.purpose or case.intake.facility_type)


def about_a_loan(case: Case, documents: Iterable[Document] = ()) -> bool:
    """Whether anyone asked for a loan: a term was given, or loan papers were uploaded. If not, the plan leaves out the questions about one (A2.3)."""
    terms = ("amount", "purpose", "facility_type", "repayment_source", "collateral", "tenor_months")
    papers = {"loan_application", "facility_letter", "loan_agreement"}
    return case.goal == "lender" and (any(getattr(case.intake, name) for name in terms) or any(document.kind == "upload" and document.document_type in papers for document in documents))


def is_secured(case: Case) -> bool:
    """Words such as "None" or "unsecured" aren't security."""
    return bool(answered(case.intake.collateral)) and not _NO_SECURITY.fullmatch((case.intake.collateral or "").strip(" .。"))


_NO_SECURITY = re.compile(r"(no|none|nil|without|non)\b[\s-]*(any\s+)?(security|collateral|guarantee|secured|offered|provided|applicable|at all|unsecured|[,;.]|\s)*|unsecured( loan| facility)?|clean( loan)?|n/?a|not (secured|applicable|offered|provided|available)|無|无|沒有|没有|無抵押|无抵押", re.I)


def _web_page_rates(evidence: Evidence) -> dict[str, Decimal]:
    """The parts of the cost of equity that stand only on web pages that nobody has checked."""
    found: dict[str, Decimal] = {}
    for fact in evidence.facts:
        document = evidence.documents.get(fact.page_id)
        if fact.item in ("beta", "risk_free_rate", "equity_risk_premium") and fact.value is not None and document and document.tier == "D":
            found[fact.item] = fact_amount(fact)
    return found


def _unchecked_cost(evidence: Evidence) -> Decimal | None:
    found = _web_page_rates(evidence)
    return found["risk_free_rate"] + found["beta"] * found["equity_risk_premium"] if len(found) == 3 else None


def _unchecked_rate(evidence: Evidence) -> str | None:
    """What the cost of equity would be with figures that stand only on web pages. They never count in the result, but "wasn't found" would be wrong."""
    found = _web_page_rates(evidence)
    if "beta" not in found:
        return None
    words = f"The beta ({found['beta'].normalize():f}) stands only on a web page that nobody has checked, so the cost of equity isn't used and the return can't be shown to be high enough"
    if rate := _unchecked_cost(evidence):
        words += f". With the unchecked figures it would be about {(rate * 100).quantize(Decimal('0.1'))}% a year"
    return words


def gather_history(evidence: Evidence, prefer: tuple[str, ...] = ()) -> History:
    sources = {fact.id: SourceInfo(document.tier, document.published_on) for fact in evidence.facts if (document := evidence.documents.get(fact.page_id))}
    case = evidence.case
    history = build_history(evidence.facts, sources, tested_company(case), allow_claims=case.goal == "startup", prefer=prefer)
    history.borrowings_hold(evidence.inside_borrowings)
    history.leases_apart()
    _usable_peers_only(history, evidence.facts, evidence.documents, case.as_of_date)
    return in_priced_shares(history, evidence.facts, sources, case.intake, tested_company(case), case.as_of_date)


def _usable_peers_only(history: History, facts: list[Fact], documents: dict[str, Document], as_of: date) -> None:
    """A similar company counts only with a saved reason why it is similar, and with a multiple of the last 13 months (A4.4)."""
    by_id, oldest = {fact.id: fact for fact in facts}, as_of - timedelta(days=config()["equity"]["peer_figures_days"])
    similar = [fact.company for fact in facts if fact.item in ("peer_business", "peer_reason") and len(fact.text_value or "") > 12]
    old, unexplained = [], []
    for peer, values in list(history.peers.items()):
        for item, figure in list(values.items()):
            fact = by_id[figure.facts[0]]
            day = fact.period_end or (documents[fact.page_id].published_on if fact.page_id in documents else None)
            if item in ("peer_pe", "peer_ev_ebitda", "peer_price_to_book") and day and day < oldest:
                del values[item]
                old.append(peer)
        if not {"peer_pe", "peer_ev_ebitda", "peer_price_to_book"} & set(values):
            if set(values) <= {"peer_net_profit_growth"}:
                del history.peers[peer]
        elif not any(similar_company(peer, name) for name in similar):
            for item in ("peer_pe", "peer_ev_ebitda", "peer_price_to_book"):
                values.pop(item, None)
            unexplained.append(peer)
            if not values:
                del history.peers[peer]
    if old:
        history.notes.append(f"Not used, because their multiples are more than 13 months old: {', '.join(dict.fromkeys(old))}")
    if unexplained:
        history.notes.append(f"Not used as similar companies, because no source was saved for what they do: {', '.join(unexplained)}")


def fill_from_papers(case: Case, history: History) -> list[str]:
    """Loan terms and size that the user left blank, taken from the stored loan application or accounts. Returns what was filled in."""
    intake, get, filled = case.intake, history.current.get, []

    def fill(name: str, value: object, words: str) -> None:
        try:
            setattr(intake, name, value)
        except ValidationError:
            return  # Such as "(55)" staff, a misread figure. It stays unknown
        filled.append(f"{words} is taken from the stored documents, because it wasn't given")

    if case.goal != "lender":
        return filled
    if intake.amount is None and (amount := get("new_loan_amount")):
        fill("amount", format(amount.value, "f"), "The loan amount")
    if intake.interest_rate is None and (rate := get("new_loan_rate")):
        fill("interest_rate", format(rate.value, "f"), "The loan's interest rate")
    if intake.tenor_months is None and (years := get("new_loan_years")) and 1 <= years.value * 12 <= 600:
        fill("tenor_months", int(years.value * 12), "The loan period")
    if intake.staff is None and (staff := get("staff_count")):
        fill("staff", int(staff.value), "The number of staff")
    to_hkd = {"HKD": Decimal(1), "USD": Decimal(config()["usd_hkd_peg"])}.get((history.current.currency or "").upper())
    if intake.group_sales_hkd is None and (sales := get("group_yearly_sales")) and to_hkd:
        fill("group_sales_hkd", format(sales.value * to_hkd, "f"), "The group's yearly sales")
    return filled


def loan_amount(case: Case, history: History, assumptions: list[str]) -> Fig | None:
    """The loan requested, in the currency of the accounts. None if there is no amount, or no exchange rate for it."""
    if case.intake.amount is None:
        return None
    amount, theirs, ours = Fig(D(case.intake.amount)), code(case.intake.currency) or "", code(history.current.currency) or ""
    if not theirs and ours:
        assumptions.append(f"The loan's currency wasn't given, so {ours} is assumed, like the accounts")
    if not theirs or not ours or theirs == ours:
        return amount
    peg = Decimal(config()["usd_hkd_peg"])
    if {theirs, ours} == {"HKD", "USD"}:
        assumptions.append(f"The loan is converted from {theirs} to {ours} at {peg.normalize():f}, which assumes that the peg holds")
        return amount / peg if ours == "USD" else amount * peg
    if rate := into_accounts(history, theirs, case.as_of_date):  # The rate closest to today, not the one of the last accounts
        assumptions.append(f"The loan is converted from {theirs} to {ours} at the closing rate of {rate.value.quantize(Decimal('0.0001')).normalize():f}")
        return amount * rate
    assumptions.append(f"The loan is in {theirs} and the accounts are in {ours}. No exchange rate was found, so the loan can't be tested against cash flow (T3)")
    return None


def run_rules(evidence: Evidence) -> Results:
    results = _calculate(evidence)
    severities = _conflict_severities(evidence, results)
    if severities:
        results.findings += from_conflicts(evidence.conflicts, severities)
        results.allowed = best_verdict(results.inputs, results.findings)
    return results


def _conflict_severities(evidence: Evidence, results: Results) -> dict[str, tuple[str, str]]:
    """TECH_SPEC 7.4. High only if using the other source would change the verdict, which is tested by calculating again."""
    facts = {fact.id: fact for fact in evidence.facts}
    critical = {question.id for question in evidence.questions if question.critical}
    used = {fact_id for ratio in results.ratios for fact_id in ratio.input_fact_ids}
    severities: dict[str, tuple[str, str]] = {}
    for conflict in evidence.conflicts:
        if conflict.state != "open":
            continue
        involved = [facts[fact_id] for fact_id in conflict.fact_ids if fact_id in facts]
        in_ratio = [ratio for ratio in results.ratios if ratio.family and ratio.sets_level and set(ratio.input_fact_ids) & set(conflict.fact_ids)]
        severity, area = ("medium", "conflicts") if set(conflict.fact_ids) & used or conflict.question_id in critical else ("low", "conflicts")
        if conflict.type == "number":
            for fact in involved:
                if fact.id in used:
                    continue
                other = _calculate(evidence, prefer=(fact.id,))
                if other.allowed.verdict != results.allowed.verdict:
                    severity, area = "high", in_ratio[0].family if in_ratio else "conflicts"
                    break
        severities[conflict.id] = (severity, area)
    return severities


def _calculate(evidence: Evidence, prefer: tuple[str, ...] = ()) -> Results:
    history = gather_history(evidence, prefer)
    # A copy, so the user's own answers are never overwritten.
    evidence = replace(evidence, case=evidence.case.model_copy(deep=True))
    case, intake = evidence.case, evidence.case.intake
    filled = fill_from_papers(case, history)
    kind = case.company_type
    inputs = VerdictInputs(goal=case.goal, company_type=kind)
    official = [fact for fact in evidence.facts if (document := evidence.documents.get(fact.page_id)) and document.tier in ("A", "B")]
    confirmed_events = {fact.event_rule for fact in official if fact.event_rule}
    stopped, suspended = "business_stopped" in confirmed_events, bool(confirmed_events & {"13.24A", "13.50"})
    broken = history.said_yes("covenant_waiver") or bool(confirmed_events & BROKEN_LOAN)
    inputs.check_by = str(case.as_of_date + timedelta(days=config()["own_condition_days"]))
    ratios: list[Ratio] = []
    yearly: list[list[Ratio]] = []
    same_debt: list[bool] = []
    base: Base | None = None
    assumptions: list[str] = [*history.notes, *filled]
    exception, valuation = None, None
    proven = proven_sector(history)
    sector, legal = proven or sector_key(intake.sector), legal_cet1(case, history) if kind == "bank" else None

    if kind != "ordinary":
        lender = case.goal == "lender"
        hong_kong = bool(case.company.hong_kong_incorporated)
        ratios = bank_ratios(history, intake, lender=lender, hong_kong_bank=hong_kong, as_of=case.as_of_date) if kind == "bank" else insurer_ratios(history, intake, lender=lender, as_of=case.as_of_date)
        _legal_minimums(inputs, ratios, kind, legal)
        if not lender:
            ratios += [ratio for ratio in equity_ratios(history, intake) if ratio.code in ("E4", "E6", "E8", "GROWTH")]
    elif case.goal in ("lender", "equity"):
        requested = loan_amount(case, history, assumptions)

        def work_out(year: History) -> tuple[list[Ratio], Base]:
            loan = requested if intake.amount and is_secured(case) else year.current.get("new_loan_amount")
            found, base = lender_ratios(year, sector=sector, sector_decides=proven is not None, loan=loan, new_loan=requested if has_loan_request(case) else None, seasonal=bool(intake.seasonal_business), stopped=stopped, broken=broken)
            if case.goal == "equity":
                found = [ratio for ratio in found if ratio.family in EQUITY_LENDER_FAMILIES and ratio.case_name == "base"]
                found += equity_ratios(year, intake)
            return found, base
        ratios, base = work_out(history)
        # "In one year" compares two full years, not the last 12 months with a year that ended 18 months before
        last_year = work_out(history.of_year(history.full_year, history.earlier))[0] if history.full_year and history.current.balance_date else ratios
        yearly = [last_year] + [work_out(history.of_year(earlier, history.earlier[index + 1:]))[0] for index, earlier in enumerate(history.earlier)]
        full = history.full_years
        if history.newer:
            ratios += [ratio.model_copy(update={"variant": f"at {history.newer.period_end}", "sets_level": False, "level": None, "notes": [*ratio.notes, "From a newer balance sheet. It is shown beside the main result and isn't included in it"]})
                       for ratio in lender_ratios(History(history.newer, [], history.words), sector=sector, sector_decides=proven is not None)[0] if ratio.code in ("L8", "L9") and ratio.case_name == "base" and ratio.variant == "main" and ratio.value is not None]
        same_debt = [same_debt_parts(newer, older) for newer, older in zip(full, full[1:])]
        if same_debt and not same_debt[0] and len(yearly) > 1:
            shown = [next((ratio.display for ratio in year if ratio.code == "L8" and ratio.variant == "main" and ratio.value is not None), None) for year in yearly[:2]]
            values = f" Net gearing came out at {shown[0]}, and at {shown[1]} the year before." if all(shown) else ""
            assumptions.append(f"Debt ratios aren't compared with the year before, because the debt that was found for one of the two years leaves out bonds or leases that the other has.{values} Find the missing part")
    if case.goal == "startup":
        ratios = startup_ratios(history, intake)
        _startup_tests(evidence, inputs, ratios)
        if intake.public_offer:
            valuation = value_shares(history, intake)
            inputs.public_offer_limit, shown = _offer_limit(valuation, history, intake, stopped=stopped, broken=broken)
            ratios += [*valuation.ratios, *shown]

    if case.goal == "lender" and kind == "ordinary":
        exception = _lender_tests(evidence, inputs, history, ratios, assumptions, base, requested, stopped=stopped)
    if case.goal == "equity":
        valuation = value_shares(history, intake, financial=kind != "ordinary", suspended=suspended, unchecked_rate=_unchecked_cost(evidence))
        ratios += valuation.ratios
        _equity_tests(inputs, valuation)
        inputs.unchecked_rate = _unchecked_rate(evidence) if inputs.required_is_estimate else None

    waiting = config()["awaiting_confirmation"]
    ratios = [ratio.model_copy(update={"notes": [*ratio.notes, waiting[ratio.code]]}) if ratio.code in waiting and ratio.result != "not_found" and waiting[ratio.code] not in ratio.notes else ratio for ratio in ratios]

    around = _event_context(case, history, base, official)
    events = from_events(evidence.facts, evidence.documents, case.goal, hidden_debt_high=any(ratio.code == "L15" and ratio.level == "high" for ratio in ratios), around=around)
    assumptions += [note for note in history.notes if note not in assumptions]
    findings = from_ratios(ratios, goal=case.goal, l1_exception=exception, legal_cet1=legal) + on_demand_risk(ratios) + listed_risks(ratios) + _other_risks(history, base, ratios, kind) + _listed_pressure(evidence, kind) + trend_findings(yearly, ratios, same_debt) + _newest_losses(evidence, ratios, kind) + events + from_claims(evidence.claims)
    for ratio in ratios:
        if ratio.code == "K1" and ratio.value is not None and ratio.variant == "main" and D(ratio.value) < legal:
            findings.append(make_finding("ratio", ratio.id, "K1", "capital", "critical", f"CET1 ratio of {ratio.display} is below the {(legal * 100).normalize():f}% legal minimum", can_lower=False))
        if ratio.code == "N1" and ratio.level == "high":
            findings.append(make_finding("ratio", ratio.id, "N1", "solvency", "critical", f"Solvency of {ratio.display} is below the 100% legal minimum", can_lower=False))
    for ratio in breached_covenants(ratios):
        # If the accounts say every covenant was met, our own calculation is a reason to ask, not a confirmed breach.
        disputed = history.said_yes("covenant_compliance_stated")
        text = f"{ratio.name}: {ratio.display}. The loan's limit is breached and no waiver was found" + (", but the company states that it met its covenants" if disputed else "")
        findings.append(make_finding("ratio", ratio.id, "A3.6-1", "rules_governance", "critical", text, can_lower=False, confirmed=not disputed))

    if kind == "bank" and case.goal == "lender":
        findings = _one_bank_loss(ratios, findings)
    inputs.one_loss = _one_loss(history, base, ratios, findings)
    inputs.own_checks |= _own_checks(ratios, inputs.check_by)
    level, reason = confidence(case.goal, evidence.questions, loan_request=has_loan_request(case), secured=is_secured(case), caps=valuation.caps_confidence if valuation else None)
    inputs.confidence, inputs.confidence_reason = level, reason
    inputs.regulator_action = case.goal == "startup" and any(finding.code == "regulator_action_main_business" and finding.confirmed for finding in events)
    if valuation:
        inputs.notes += valuation.notes
    allowed = best_verdict(inputs, findings)
    if allowed.missing_information and inputs.confidence == "high":
        # "Hold, because information is missing" never stands beside "Confidence: high"
        inputs.confidence, inputs.confidence_reason = "medium", f"The result itself waits for missing information: {allowed.reasons[0][0].lower()}{allowed.reasons[0][1:]}" if allowed.reasons else "The result itself waits for missing information"
    return Results(ratios, findings, inputs, allowed, assumptions, history, valuation)


def _core(number: Decimal | None, limit: Decimal) -> str:
    return "unknown" if number is None else "pass" if number >= limit else "fail"


def _event_context(case: Case, history: History, base: Base | None, official: list[Fact]) -> EventContext:
    get = history.current.get
    numbers = covers(base) if base else {}
    renewed = covers(base, renewed=get("renewed_loan_amount"))["L17"] if base and get("renewed_loan_amount") else numbers.get("L17")
    profits = [pre_tax_profit(year) for year in history.full_years[:3]]
    average = sum((profit.value for profit in profits), Decimal(0)) / 3 if len(profits) == 3 and all(profits) else None
    fines = get("fines_last_12_months_and_open")
    return EventContext(tested_company(case), case.as_of_date, numbers.get("L16"), numbers.get("L17"), renewed, average, fines.value if fines else None, history.said_yes("covenants_met_after_waiver"), official)


def _other_risks(history: History, base: Base | None, ratios: list[Ratio], kind: str) -> list[Finding]:
    """Listed risks that need the figures behind the ratios: money owed to owners, and a fine that a bank hasn't provided for."""
    found, unpaid = [], history.current.get("fines_unpaid")
    money = lambda amount: f"{history.current.currency or ''} {(amount / 10**6).quantize(Decimal('0.1')):,f} million".strip()  # noqa: E731
    main = {ratio.code: ratio for ratio in ratios if ratio.case_name == "base" and ratio.variant == "main"}
    if base and base.owner and "L17" in main:
        found.append(make_finding("ratio", main["L17"].id, "L17-owner", "short_term_cash", "low", f"The company owes {money(base.owner.value)} to owners or directors, with no repayment date. A listed risk", counts=False))
    if kind != "ordinary" and unpaid and unpaid.value > 0:
        first = main["K1" if kind == "bank" else "N1"]
        capital = history.current.get("cet1_capital") or history.current.get("solvency_capital_base")
        size = f", or {show(unpaid.value / capital.value, 'percent')} of its capital" if capital and capital.value > 0 else ""
        found.append(make_finding("ratio", first.id, f"{first.code}-fine", first.family, "low", f"A fine of {money(unpaid.value)} isn't paid or provided for yet{size}. A listed risk", counts=False))
    return found


def _listed_pressure(evidence: Evidence, kind: str) -> list[Finding]:
    """What weighs on a borrower and stands in no ratio. Only for a loan to an ordinary company."""
    if kind != "ordinary" or evidence.case.goal != "lender":
        return []
    sources = {fact.id: SourceInfo(document.tier, document.published_on) for fact in evidence.facts if (document := evidence.documents.get(fact.page_id))}
    return listed_pressure(evidence.facts, sources, evidence.documents, tested_company(evidence.case))


def _newest_losses(evidence: Evidence, ratios: list[Ratio], kind: str) -> list[Finding]:
    """A2.1: a new loss or a negative free cash flow since the last accounts is listed as a risk. It isn't in the ratios, and doesn't change the decision."""
    if kind != "ordinary" or evidence.case.goal not in ("lender", "equity"):
        return []
    sources = {fact.id: SourceInfo(document.tier, document.published_on) for fact in evidence.facts if (document := evidence.documents.get(fact.page_id))}
    families = {"free_cash_flow": "short_term_cash", "profit": "recent_events"}
    return [make_finding("event", change.facts[0], f"newest-{change.key.replace('_', '-')}", families[change.key], "low", f"{change.words} A listed risk. It isn't included in the ratios", counts=False)
            for change in latest_changes(evidence.facts, sources, tested_company(evidence.case)) if change.key in families and change.now < 0]


def _one_bank_loss(ratios: list[Ratio], findings: list[Finding]) -> list[Finding]:
    """A4.9, for loans to banks: if K7 is High only because of a loss, a negative ROE in K6 is the same fact. It is shown, but not counted again."""
    only_loss = any(ratio.code == "K7" and ratio.level == "high" and ONLY_A_LOSS in ratio.notes for ratio in ratios)
    same = lambda finding: only_loss and finding.code == "K6" and finding.source_type == "ratio" and finding.severity == "high"  # noqa: E731
    return [finding.model_copy(update={"severity": "low", "severity_after": "low", "counts": False, "summary": f"{finding.summary} The same loss already counts in Stability (K7), so it isn't counted again."}) if same(finding) else finding for finding in findings]


def _loss_got_smaller(history: History) -> bool:
    """Whether the operating loss, without one-off gains, fell compared with revenue: over the last two full years, and in the newest part-year if one is published."""
    def margin(figures: Figures | None) -> Decimal | None:
        profit, sales = figures.get("operating_profit") if figures else None, figures.get("revenue") if figures else None
        if profit is None or sales is None or sales.value <= 0:
            return None
        gains = figures.get("one_off_gains_in_operating_profit")
        return (profit.value - (gains.value if gains else 0)) / sales.value

    pairs = [(history.full_years[0], history.full_years[1] if len(history.full_years) > 1 else None)] + ([(history.part_now, history.part_before)] if history.part_now else [])
    margins = [(margin(now), margin(before)) for now, before in pairs]
    return all(now is not None and before is not None and before < 0 and now > before for now, before in margins)


def _one_loss(history: History, base: Base | None, ratios: list[Ratio], findings: list[Finding]) -> list[list[str]]:
    """Families that are High because of one and the same loss (A2.2). A family that is High for another reason too still counts by itself."""
    high: dict[str, set[str]] = {}
    for finding in findings:
        if finding.severity == "high" and finding.confirmed:
            high.setdefault(finding.family, set()).add(finding.code)

    def same(causes: dict[str, set[str]]) -> list[str]:
        return [family for family, codes in causes.items() if family in high and high[family] <= codes]

    groups = []
    if base and base.borrowings is not None and base.borrowings.value == 0 and base.clean_ebit and base.clean_ebit.value < 0 and _loss_got_smaller(history):
        groups.append(same({"interest_cover": {"L2", "L13", "L16"}, "use_of_capital": {"E9"}}))
    profits = [year.get("net_profit") for year in history.full_years[:2]]
    if len(profits) == 2 and all(profits) and profits[0].value < 0 < profits[1].value:
        only_loss = any(ratio.code == "K7" and ONLY_A_LOSS in ratio.notes for ratio in ratios)
        groups.append(same({"dividends": {"E4"}, "insurer_profitability": {"N3"}, "bank_profitability": {"K6"}, **({"stability": {"K7"}} if only_loss else {})}))
    return [group for group in groups if len(group) > 1]


def _own_checks(ratios: list[Ratio], by: str | None) -> dict[str, str]:
    """For each High or Warning ratio, a condition with a figure and a date (A2.7). Used only if no rule names a condition."""
    made, levels = {}, config()["levels"]
    for ratio in ratios:
        rule = levels.get(ratio.code)
        if not rule or ratio.level not in ("high", "warning") or not ratio.sets_level or ratio.case_name != "base":
            continue
        limit = rule["high"] if ratio.level == "high" and rule["high"] is not None else rule["healthy"]
        if limit is None:
            continue
        words = "above the bank's own requirement" if ratio.code == "K1" else "or more" if rule["better"] == "higher" else "or less"
        target = f"{show(Decimal(limit), 'points' if ratio.code == 'K1' else rule['unit'])} {words}"
        if ratio.value is not None and limit and abs(Decimal(ratio.value) - Decimal(limit)) > abs(Decimal(limit)) * config()["own_condition_far"]:
            # Nobody can move 90% of debt to 70% in three months. A condition that can't be met isn't one (approved on 2 January 2027)
            made[ratio.id] = f"Get a signed plan by {by} that says, with dates and amounts, how {ratio.name.lower()} moves from {ratio.display.lower()} towards {target}"
            continue
        made[ratio.id] = f"Show {ratio.name.lower()} of {target} in the company's own figures by {by}. It is {ratio.display.lower()} now"
    return made


@dataclass
class _Run:
    """The core test and T3 on one set of base figures. A second run uses its own L16, L17 and stress test (A3.2, A3.3)."""
    base: Base
    numbers: dict[str, Decimal | None]
    worse: dict[str, Decimal | None]  # The Downside case
    exception: str | None
    strong: bool
    plan: bool  # A strong borrower with a low L17 may refinance, with a plan as the condition (A3.10)
    cover: CoverTest | None = None

    @property
    def core_fails(self) -> bool:
        limits = config()["core_tests"]["lender"]
        return all(_core(self.numbers[code], limits[code]) == "fail" for code in ("L16", "L17"))

    @property
    def passes(self) -> bool:
        limits = config()["core_tests"]["lender"]
        known = all(self.numbers[code] is not None for code in ("L16", "L17"))
        return known and any(self.numbers[code] >= limits[code] for code in ("L16", "L17")) and (self.cover is None or self.cover.state == "pass")

    @property
    def excused(self) -> bool:
        return self.exception is not None or self.plan


def _run_on(base: Base, gearing_is_healthy: bool) -> _Run:
    rules = config()["aggregation"]
    refinance, strong = rules["refinancing_exception"], rules["strong_borrower"]
    numbers, worse = covers(base), covers(base, "downside")
    at_least = lambda number, limit: number is not None and number >= limit  # noqa: E731
    sturdy = at_least(worse["L16"], strong["L16_downside_at_least"]) and gearing_is_healthy
    is_strong = sturdy and at_least(numbers["L17"], strong["L17_base_at_least"])
    exception = "refinancing exception" if at_least(numbers["L16"], refinance["L16_at_least"]) and at_least(numbers["L17"], refinance["L17_at_least"]) else "strong borrower exception" if is_strong else None
    return _Run(base, numbers, worse, exception, is_strong, plan=exception is None and sturdy and numbers["L17"] is not None)


def _lender_tests(evidence: Evidence, inputs: VerdictInputs, history: History, ratios: list[Ratio], assumptions: list[str], base: Base, requested: Fig | None, *, stopped: bool) -> str | None:
    """Fills the lender rows of A2.4, and returns the L1 exception that applies, if any."""
    case, intake, get, limits = evidence.case, evidence.case.intake, history.current.get, config()["core_tests"]["lender"]
    gearing = next((ratio for ratio in ratios if (ratio.code, ratio.case_name, ratio.variant) == ("L8", "base", "main")), None)
    healthy = gearing is not None and gearing.level == "healthy"
    main = _run_on(base, healthy)
    inputs.interest_cover, inputs.cash_cover, inputs.debt_service = (_core(main.numbers[code], limits[code]) for code in ("L16", "L17", "L1"))
    if base.unproven_lines:
        inputs.cash_cover_without_lines = _core(covers(base, unproven=False)["L17"], limits["L17"])
        inputs.notes.append("The report doesn't say whether the undrawn bank lines are committed, so results are shown with and without them")
    inputs.exception = main.exception
    for code in ("L16", "L17"):
        number = main.worse[code]
        if number is not None and number < limits[code] and not (code == "L17" and main.strong):
            inputs.downside_failures.append(f"{code} falls to {show(number, 'x')} in the Downside case" if number.is_finite() else f"{code} counts as below 1.00x in the Downside case, because the business loses cash")
    if inputs.downside_failures and (interest := strain(base, "downside").interest):
        inputs.own_checks["downside"] = f"Hold at least {history.current.currency or ''} {(interest.value / 10**6).quantize(Decimal('0.1')):,f} million in cash until the loan is repaid, which is one year of interest in the Downside case"

    # Borrower type, papers and the four loan checks (A3.10, A3.11).
    listed = is_listed(case)
    borrower, assumed = classify(intake, listed=listed, stated=case.borrower_type)
    assumptions += assumed
    guaranteed_by = tested_company(case) if tested_company(case) != case.company.legal_name else None
    if guaranteed_by:
        borrower = "large"
        inputs.notes.append(f"The business is under 1 year old, so its parent {guaranteed_by} is tested with every lender check, because it signs a full guarantee (A3.10)")
    types, owner_run = {document.document_type for document in evidence.documents.values()}, history.said("owner_run")
    has_accounts = bool(types & {"audited_accounts", "annual_report", "prospectus"})
    has_statements = "bank_statements" in types
    sales = get("revenue")
    turnover = sales.value if sales and (history.current.currency or "").upper() == "HKD" else (D(intake.group_sales_hkd) if intake.group_sales_hkd else None)
    conditions, nothing = application_conditions(intake, borrower, listed=listed or bool(guaranteed_by), secured=is_secured(case), has_accounts=has_accounts, has_statements=has_statements, turnover_hkd=turnover, owner_run=owner_run)
    if guaranteed_by:
        conditions.insert(0, f"Get the full guarantee of {guaranteed_by} signed before any money goes out")
    if nothing:
        inputs.too_little.append("There are no audited accounts and no bank statements")
    if borrower == "new_business":
        inputs.failed_core.append("The business has traded for less than 1 year, and no loan is offered without the signed full guarantee of an established parent (A3.10)")
    elif not listed and borrower == "large" and not guaranteed_by and not owner_run:
        assumptions.append("It isn't known if one person or family owns more than half of this unlisted company and runs it. If so, their personal guarantee is needed too")

    asked, terms, trade = has_loan_request(case) and borrower != "new_business", None, None
    developer = proven_sector(history) == "property_developer" or sector_key(intake.sector) == "property_developer"
    if asked:
        terms = loan_terms(intake, borrower, base, requested)
        good_interest_cover = main.numbers["L16"] is not None and main.numbers["L16"] >= limits["L16"]
        trade = trade_loans(base, get, developer=developer) if good_interest_cover and not main.excused else None
        checked = check_loan(intake, borrower, base, strain(base, "base"), amount=requested, excuse_repayments=main.excused, schedule=history.schedule, trade=trade)
        ratios += checked.ratios
        inputs.failed_core += checked.refused
        assumptions += checked.assumptions
        conditions = [*checked.conditions, *conditions]
        if terms:
            now = strain(base, "base")
            costs = plus(now.interest, base.new_interest, base.leases_due)
            current = history.current
            conditions += repayment_plans(base, now.before_debt, costs.value if costs else Decimal(0), history.schedule, current.balance_date or current.period_end, -(-terms.asked // 12), current.currency)
        main.cover = checked.cover
    elif not has_loan_request(case):
        inputs.notes.append("No loan amount or purpose was given, so T1 to T4 are skipped. The decision covers the borrower, not a particular loan")

    def again(other: Base, words: str, **choices: Any) -> _Run:
        """A second run on other base figures. It is shown beside the first."""
        run = _run_on(other, healthy)
        if terms and main.cover:
            if "trade" not in choices and run.numbers["L16"] is not None and run.numbers["L16"] >= limits["L16"] and not run.excused:
                choices["trade"] = trade_loans(other, get, developer=developer)
            run.cover = test_cover(terms, other, strain(other, "base"), excuse_repayments=run.excused, schedule=history.schedule, variant=words, **choices)
            ratios.append(run.cover.ratio)
        if other is not base:
            ratios.extend(ratio for ratio in shown_again(other, words, history.current.label) if (ratio.code, ratio.case_name, ratio.variant) not in {(old.code, old.case_name, old.variant) for old in ratios})
        return run

    remade = lambda **choices: clean_base(history.current, history, seasonal=bool(intake.seasonal_business), stopped=stopped, broken=base.broken, **choices)  # noqa: E731
    t3_fails = main.cover is not None and main.cover.state == "fail"
    if (main.core_fails or t3_fails) and not inputs.failed_core:
        rescue = _second_run(main, again, remade, history, trade_try=trade_loans(base, get, developer=developer, presumed=True) if t3_fails and not main.core_fails and not trade and not main.excused and inputs.interest_cover == "pass" else None, inputs=inputs)
        if rescue:
            inputs.second_run, added = rescue
            conditions = [*added, *conditions]
        elif t3_fails:
            inputs.failed_core.append(NO_SCHEDULE)
    elif not (main.core_fails or t3_fails):
        conditions += _cautious_runs(main, base, again, remade, history, ratios, inputs)
    inputs.loan_conditions = list(dict.fromkeys(conditions))
    return main.exception


def _second_run(main: _Run, again: Any, remade: Any, history: History, *, trade_try: Fig | None, inputs: VerdictInputs) -> tuple[str, list[str]] | None:
    """What a failed core test or T3 can still rest on, at best "Lend with conditions". Returns the reason and its conditions."""
    if main.base.owner:  # Money owed to owners (A3.3)
        run = again(remade(owner=False), NO_OWNER_LOAN)
        if run.passes:
            return "The core test or T3 passes only without the money owed to owners or directors", [
                "Get a signed agreement, before any money goes out, that ranks the owner's loan behind ours and says that none of it is repaid until our loan is repaid in full. If the owner won't sign, the loan counts in full and the answer is No lend", *(run.cover.conditions if run.cover else [])]
    if trade_try:  # The papers don't say what kind of loan it is (A3.10)
        cover = again(main.base, "if the short-term loans are trade loans", trade=trade_try).cover
        if cover and cover.state == "pass":
            return "T3 passes only if the short-term borrowings are trade loans, and the papers don't say so", ["Get a loan list, before any money goes out, that links each short-term loan to stock, customer invoices, imports or gold", *cover.conditions]
    if (dividends := lasting_dividends(history, inputs.notes)) is not None:  # Groups that earn through associates and joint ventures (A3.2)
        run = again(remade(dividends=dividends), "with cash dividends from associates and joint ventures")
        if run.passes:
            return "The core test or T3 passes only with the cash dividends from associates and joint ventures", ["Get a list of the dividends from each associate and joint venture for the last three years", "Get proof that no loan of those companies blocks their dividends", *(run.cover.conditions if run.cover else [])]
    return None


def lasting_dividends(history: History, notes: list[str]) -> Fig | None:
    """Dividends received in cash in each of the last three years: the lower of the latest year and the average. None if a limit of A3.2 isn't met."""
    years = history.full_years[:3]
    received = [year.get("associate_dividends_received") for year in years]
    if not received or received[0] is None:
        return None
    if len(received) < 3 or any(amount is None or amount.value <= 0 for amount in received):
        notes.append("Dividends from associates and joint ventures can't rescue the core test: they weren't found for each of the last three years")
        return None
    if history.said_yes("associate_dividends_at_risk"):
        notes.append("Dividends from associates and joint ventures can't rescue the core test: at least one of those companies stops or cuts them, or is in trouble")
        return None
    paid = [year.get("paid_into_associates") for year in years]
    if any(amount is None for amount in paid):
        notes.append("Dividends from associates and joint ventures can't rescue the core test: the money paid into those companies wasn't found for each of the last three years")
        return None
    if sum(amount.value for amount in paid) > sum(amount.value for amount in received):
        notes.append("Dividends from associates and joint ventures can't rescue the core test: over three years the group paid more into those companies than it received")
        return None
    average = (received[0] + received[1] + received[2]) / 3
    return received[0] if received[0].value <= average.value else average.noted("The average of three years' dividends from associates and joint ventures is used, because it is lower than the latest year")


def _cautious_runs(main: _Run, base: Base, again: Any, remade: Any, history: History, ratios: list[Ratio], inputs: VerdictInputs) -> list[str]:
    """Runs that can only add a condition: with the full tax charge, and without income that may not last."""
    get, conditions = history.current.get, []
    fails = lambda run: run.core_fails or (run.cover is not None and run.cover.state == "fail")  # noqa: E731
    paid, charge = get("cash_tax"), get("current_tax_charge")
    if paid and charge and charge.value > paid.value:
        shown = len(ratios)
        run = again(remade(tax=charge.noted("The full tax charge of the year is used, because it is higher than the tax paid")), "with the full tax charge")
        owed = f"{history.current.currency or ''} {((charge.value - paid.value) / 10**6).quantize(Decimal('0.1')):,f} million".strip()
        inputs.notes.append(f"The tax charge is {owed} higher than the tax paid, so some tax may still be owed")
        if fails(run):
            conditions.append(f"Get proof that the tax still owed, up to {owed}, is paid or has a payment plan. With the full tax charge the core test or T3 fails (A3.2)")
        else:
            del ratios[shown:]  # It changes nothing, so the table stays short
    if main.cover and (lost := _income_that_may_not_last(history, base)):
        run = again(base, "without income that may not last", lost_income=lost)
        if run.cover.state == "fail":
            conditions.append("Name the signed contract or the cash that replaces the income that may not last. Without that income, T3 fails on every schedule we allow (A3.10)")
    return conditions


def _income_that_may_not_last(history: History, base: Base) -> Decimal | None:
    """The yearly profit on it, with the profit on sales to related companies (L19). Only if a document shows that some income won't last."""
    get = history.current.get
    income, related, revenue, cost = get("income_that_may_not_last"), get("related_party_sales"), get("revenue"), get("cost_of_sales")
    if income is None or income.value <= 0:
        return None
    margin = (revenue.value - cost.value) / revenue.value if revenue and cost and revenue.value > 0 else Decimal(1)  # Without the cost, all of it is taken off
    return income.value + (related.value * max(Decimal(0), margin) if related else Decimal(0))


def _legal_minimums(inputs: VerdictInputs, ratios: list[Ratio], kind: str, legal: Decimal | None) -> None:
    minimums = {**config()["core_tests"]["bank_minimums"], **({"K1": legal} if legal else {})}
    found = {ratio.code: ratio for ratio in ratios if ratio.variant == "main"}
    if inputs.goal != "lender":
        return
    for code in ("K1", "K2", "K3", "LMR", "CFR") if kind == "bank" else ("N1",):
        ratio = found.get(code)  # A smaller bank reports LMR and CFR in place of K2 and K3
        if ratio is not None and ratio.value is not None and D(ratio.value) < minimums[code]:
            inputs.failed_core.append(f"{code} of {ratio.display} is below its legal minimum")
    first = "K1" if kind == "bank" else "N1"
    if found[first].value is None:
        inputs.too_little.append(f"{first} can't be calculated")


def _equity_tests(inputs: VerdictInputs, valuation: Valuation) -> None:
    inputs.too_little += valuation.missing
    inputs.expected_return = valuation.expected_return
    inputs.required_return = valuation.required_return
    inputs.required_is_estimate = valuation.required_is_estimate
    inputs.valuation_methods = len(valuation.methods)
    inputs.methods_agree = valuation.agree
    inputs.second_look = valuation.second_look or valuation.hold_because
    if valuation.bear_failed:
        inputs.downside_failures.append(valuation.bear_failed)
    if valuation.bear_return is not None and valuation.bear_return < 0:
        inputs.downside_failures.append(f"The bear case gives a yearly return of {(valuation.bear_return * 100).quantize(Decimal('0.1'))}%, below 0%")


def _startup_tests(evidence: Evidence, inputs: VerdictInputs, ratios: list[Ratio]) -> None:
    inputs.failed_core += [f"A key claim is contradicted: {claim.text}" for claim in evidence.claims if claim.key and claim.label == "contradicted"]
    # A key claim that nobody could prove gives "with conditions" at best (approved on 2 January 2027)
    inputs.loan_conditions += [f"Prove this key claim with a signed document or an independent source, before any money goes out: {claim.text.rstrip('.')}" for claim in evidence.claims if claim.key and claim.label in ("unproven", "untested")]
    high_price = next((ratio for ratio in ratios if ratio.code == "VALUE_TO_SALES" and ratio.value is not None), None)
    if high_price and D(high_price.value) > config()["ask_why_above_sales_multiple"]:
        inputs.loan_conditions.append(f"Get a written reason for the price of the round, with the sales it assumes: the valuation is {high_price.display} the yearly sales")
    margin = next((ratio for ratio in ratios if ratio.code == "M4"), None)
    if margin and margin.value is not None and D(margin.value) < 0:
        inputs.failed_core.append("Margin per transaction (M4) is below zero, so each sale loses money")


def _offer_limit(valuation: Valuation, history: History, intake: Any, *, stopped: bool, broken: bool) -> tuple[str, list[Ratio]]:
    """A5.4: the full listed equity test limits the start-up result at a public offer. High findings alone can already give Sell."""
    found, base = lender_ratios(history, stopped=stopped, broken=broken)
    found = [ratio for ratio in found if ratio.family in EQUITY_LENDER_FAMILIES and ratio.case_name == "base"] + equity_ratios(history, intake)
    findings = from_ratios(found, goal="equity", l1_exception=None)
    _, count = count_high(findings, _one_loss(history, base, found, findings))
    limit = _price_limit(valuation)
    if count >= config()["aggregation"]["high_families_for_bad_decision"]:
        limit = "dont_invest"
    elif count and limit == "invest":
        limit = "invest_with_conditions"
    # Shown beside the start-up's own ratios. They count only here, never as findings of the start-up test
    return limit, [ratio.model_copy(update={"sets_level": False, "variant": f"listed share test{'' if ratio.variant == 'main' else f', {ratio.variant}'}"}) for ratio in found if ratio.result != "not_found"]


def _price_limit(valuation: Valuation) -> str:
    if valuation.expected_return is None or valuation.required_return is None or valuation.required_is_estimate or len(valuation.methods) < 2:
        return "invest_with_conditions"
    if valuation.second_look or valuation.hold_because:
        return "invest_with_conditions"
    if valuation.expected_return < 0:
        return "dont_invest"
    passes = valuation.expected_return >= valuation.required_return and valuation.agree and not valuation.bear_failed and (valuation.bear_return is None or valuation.bear_return >= 0)
    return "invest" if passes else "invest_with_conditions"


def late_results(period_end: date, announced: date | None, *, interim: bool) -> bool | None:
    """Rule 13.49: 3 months for annual results, 2 for interim results. None if the date isn't known."""
    if announced is None:
        return None
    months = config()["listing_rules"]["interim_results_months" if interim else "annual_results_months"]
    year, month = divmod(period_end.month - 1 + months, 12)
    first_of_next = date(period_end.year + year + (month == 11), (month + 1) % 12 + 1, 1)
    return announced >= first_of_next


__all__ = ["Evidence", "Results", "family_of", "late_results", "lasting_dividends", "run_rules"]
