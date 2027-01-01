"""Shared data formats (TECH_SPEC section 2). Numbers are exact decimal text, never floats."""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

Goal = Literal["lender", "equity", "startup"]
BorrowerType = Literal["large", "sme", "startup", "new_business"]  # A3.10. new_business has traded for less than 1 year
CompanyType = Literal["ordinary", "bank", "insurer"]  # Banks use K1 to K9 and insurers N1 to N3, not the L ratios (A4.9)
Tier = Literal["A", "B", "C", "D"]
Scale = Literal["one", "thousand", "million", "billion"]
Severity = Literal["critical", "high", "medium", "low"]
Level = Literal["healthy", "warning", "high"]
Researcher = Literal["financial", "legal", "business", "goal"]
QuestionStatus = Literal["open", "verified", "single_source", "conflicting", "not_found", "no_access"]
Stage = Literal[
    "intake", "awaiting_approval", "researching", "cross_checking", "calculating", "deciding",
    "writing", "verifying", "finished", "out_of_scope", "stopped", "failed",
]
CitationResult = Literal["supported", "partly_supported", "unsupported"]
# In the order of the report. company_snapshot and analysis are only in reports from before 2 January 2027
SectionKey = Literal["decision_summary", "company_snapshot", "analysis", "business", "request", "borrower", "company_offer", "team", "market", "latest_results", "financial_check", "repayment", "numbers", "results_over_time", "worse_cases", "peers", "valuation",
                     "price_events", "security", "round", "conditions", "contradictions", "risks_and_changes", "actions", "coverage", "sources"]

_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def decimal_text(value: Any) -> Any:
    """Accepts Decimal, int or plain decimal text. Refuses floats, NaN, exponents and thousands separators."""
    if value is None or isinstance(value, bool):
        return value if value is None else _refuse(value)
    if isinstance(value, float):
        _refuse(value)
    if isinstance(value, (int, Decimal)):
        value = format(value, "f")
    if not isinstance(value, str) or not _NUMBER.match(value.strip()):
        _refuse(value)
    try:
        Decimal(value)
    except InvalidOperation:
        _refuse(value)
    return value.strip()


def _refuse(value: Any) -> None:
    raise ValueError(f"must be exact decimal text such as '11432.3', not {type(value).__name__} {value!r}")


DecimalText = Annotated[str, BeforeValidator(decimal_text)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


# ------------------------------------------------------------------ case
class Company(Strict):
    legal_name: str = Field(min_length=1, max_length=300)
    stock_code: str | None = None
    registration_number: str | None = None
    lei: str | None = None
    cik: str | None = None
    website: str | None = None
    place_of_registration: str | None = None
    listed_on_hkex: bool | None = None
    hong_kong_incorporated: bool | None = None
    scope_evidence: str | None = None
    confirmed_by_user: bool = False


class TargetPrice(Strict):
    price: DecimalText
    probability: DecimalText


class Targets(Strict):
    bull: TargetPrice
    base: TargetPrice
    bear: TargetPrice

    @model_validator(mode="after")
    def _probabilities_add_up(self) -> "Targets":
        total = sum(Decimal(case.probability) for case in (self.bull, self.base, self.bear))
        if total != 1:
            raise ValueError(f"the three probabilities must add up to 1 (100%), not {total}")
        if any(Decimal(case.probability) < 0 for case in (self.bull, self.base, self.bear)):
            raise ValueError("a probability can't be negative")
        return self


class Intake(Strict):
    """Answers from PRD section 4. Anything unknown stays null and becomes a stated assumption."""
    known_concerns: str | None = None
    sector: str | None = None
    # Lender
    facility_type: Literal["working_capital", "general", "equipment", "property"] | None = None
    amount: DecimalText | None = None
    currency: str | None = None
    tenor_months: int | None = Field(default=None, ge=1, le=600)
    interest_rate: DecimalText | None = None
    purpose: str | None = None
    repayment_source: str | None = None
    final_payment_source: str | None = None
    balloon_share: DecimalText | None = None
    collateral: str | None = None
    asset_life_months: int | None = Field(default=None, ge=1)
    is_car_park: bool | None = None
    guarantor: str | None = None
    owner_guarantee_signed: bool | None = None
    government_guarantee: bool | None = None
    credit_check_consent: bool | None = None
    sole_proprietor: bool | None = None
    negative_pledge: bool | None = None
    negative_pledge_waived: bool | None = None
    signed_contract_months: int | None = None
    staff: int | None = Field(default=None, ge=0)
    is_manufacturer: bool | None = None
    group_sales_hkd: DecimalText | None = None
    years_trading: DecimalText | None = None
    is_new_holding_company: bool | None = None  # Placed above an existing business, whose age then counts (A3.10)
    business_years_trading: DecimalText | None = None
    parent_company: str | None = None  # Of a business under 1 year old: the established group that would guarantee the loan
    parent_guarantee: bool | None = None  # The parent signs a full guarantee, so the parent is tested instead
    relies_on_investors: bool | None = None
    recent_equity_round: bool | None = None
    seasonal_business: bool | None = None
    ratio_limits: dict[str, DecimalText] | None = None
    # Listed equity
    share_price: DecimalText | None = None
    share_price_currency: str | None = None
    share_price_source: str | None = None
    share_price_date: date | None = None
    targets: Targets | None = None
    expected_dividends: DecimalText | None = None
    holding_years: DecimalText | None = None
    cost_of_equity: DecimalText | None = None
    fx_to_reporting_currency: DecimalText | None = None
    style: Literal["growth", "value", "income"] | None = None
    existing_position: str | None = None
    peers: list[str] | None = None
    would_rule_out: str | None = None
    # Start-up
    round_stage: str | None = None
    proposed_amount: DecimalText | None = None
    pre_money_valuation: DecimalText | None = None
    new_option_pool: DecimalText | None = None
    pitch_claims: list[str] | None = None
    must_have_conditions: list[str] | None = None
    public_offer: bool | None = None


class Case(Strict):
    id: str
    created_at: datetime
    goal: Goal
    borrower_type: BorrowerType | None = None
    company_type: CompanyType = "ordinary"
    company: Company
    as_of_date: date
    report_language: Literal["en"] = "en"
    intake: Intake = Field(default_factory=Intake)
    assumptions: list[str] = Field(default_factory=list)
    stage: Stage = "intake"
    stage_reason: str | None = None
    company_matches: list[Company] = Field(default_factory=list)


class Question(Strict):
    id: str = Field(pattern=r"^(COM|LEN|EQ|STA|USER)-\d+$")
    text: str = Field(min_length=3, max_length=600)
    order: int = Field(ge=0)
    researcher: Researcher
    critical: bool = False
    status: QuestionStatus = "open"
    status_reason: str | None = None


# ------------------------------------------------------------------ evidence
class Document(Strict):
    id: str
    title: str
    publisher: str | None = None
    url: str | None = None
    kind: Literal["upload", "filing", "web_extract", "figures"]
    document_type: str
    published_on: date | None = None
    retrieved_at: datetime
    tier: Tier
    fingerprint: str
    readable: bool = True
    problem: str | None = None
    page_count: int = 0
    origin: str | None = None  # Same origin = one source (PRD section 8)


class Page(Strict):
    id: str
    document_id: str
    number: int = Field(ge=1)
    label: str | None = None
    text: str
    scanned: bool = False
    has_image: bool = False


class Part(Strict):
    """One printed amount that is part of a figure, such as one of three rows of depreciation."""
    label: str = Field(min_length=1, max_length=200)
    value: DecimalText
    page_id: str
    quote: str = Field(min_length=4, max_length=3000)


class Fact(Strict):
    id: str
    case_id: str
    question_id: str
    company: str
    scope: Literal["group", "company", "segment"] = "group"
    item: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9_]+$")
    value: DecimalText | None = None
    text_value: str | None = None
    unit: Literal["currency", "ratio", "percent", "shares", "count", "per_share", "months"] | None = None
    currency: str | None = None
    scale: Scale = "one"
    period_start: date | None = None
    period_end: date | None = None
    event_rule: str | None = None
    page_id: str
    quote: str = Field(min_length=4, max_length=3000)
    saved_by: str
    restated: bool = False
    parts: list[Part] = Field(default_factory=list)  # Code added them up. Each has its own page and quote
    status: Literal["checked", "not_checked", "disagrees"] | None = None  # None: a fact in words, or from before there were checks
    check: str | None = Field(default=None, max_length=400)  # What it was compared with, in words
    basis: Literal["actual", "forecast", "pro_forma"] = "actual"

    @model_validator(mode="after")
    def _has_a_value(self) -> "Fact":
        if self.value is None and not self.text_value:
            raise ValueError("a fact needs a value or a text_value. Report a gap if it can't be found")
        if self.unit == "currency" and not self.currency:
            raise ValueError("a currency figure needs its currency")
        if self.period_start and self.period_end and self.period_start > self.period_end:
            raise ValueError("period_start is after period_end")
        return self


class Claim(Strict):
    id: str
    question_id: str
    text: str
    page_id: str
    quote: str = Field(min_length=4, max_length=3000)
    label: Literal["untested", "proven", "unproven", "contradicted"] = "untested"
    key: bool = False
    evidence_fact_ids: list[str] = Field(default_factory=list)
    reason: str | None = None


class HarmlessCheck(Strict):
    cause: Literal["period", "currency", "unit", "scope", "restatement", "translation", "rounding"]
    ruled_out: bool
    result: str


class Conflict(Strict):
    id: str
    question_id: str
    type: Literal["number", "status", "story", "timing", "omission"]
    fact_ids: list[str] = Field(default_factory=list)
    claim_ids: list[str] = Field(default_factory=list)
    harmless_causes_checked: list[HarmlessCheck]
    likely_explanation: str
    settling_action: str
    state: Literal["explained", "open"]
    severity: Severity | None = None

    @model_validator(mode="after")
    def _two_sources(self) -> "Conflict":
        if len(set(self.fact_ids)) + len(set(self.claim_ids)) < 2 or not self.fact_ids:
            raise ValueError("a conflict needs two facts, or one claim and one fact")
        return self


class Gap(Strict):
    id: str
    question_id: str
    item: str
    reason: Literal["not_found", "no_access", "limit_reached", "error", "not_disclosed"]  # not_disclosed: the company doesn't publish it, so nobody has to look for it
    tried: list[str] = Field(default_factory=list)
    request: str


# ------------------------------------------------------------------ results of the rules engine
class Ratio(Strict):
    id: str
    code: str
    name: str
    case_name: Literal["base", "downside", "severe"] = "base"
    variant: str = "main"
    value: DecimalText | None = None
    display: str
    result: Literal["ok", "not_found", "not_meaningful"]
    formula: str
    input_fact_ids: list[str] = Field(default_factory=list)
    basis: Literal["adjusted", "unadjusted", "bank_statements"] | None = None
    family: str | None = None
    level: Level | None = None
    raw_level: Level | None = None  # Before an asterisk cap or an exception
    level_source: str | None = None
    sector: str | None = None
    sector_level: Level | None = None
    benchmark: bool = True
    warnings_count: bool = True
    capped: bool = False
    estimate: bool = False
    sets_level: bool = True  # False for a variant shown only for comparison
    period: str | None = None
    notes: list[str] = Field(default_factory=list)


class Finding(Strict):
    id: str
    source_type: Literal["ratio", "conflict", "event", "claim", "trend"]
    source_id: str
    code: str
    family: str  # A2.2
    severity: Severity
    severity_after: Severity
    confirmed: bool = True
    counts: bool = True  # False: asterisk Warnings and Medium rule findings
    can_lower: bool = True
    summary: str


class Judgement(Strict):
    finding_id: str
    answer: Literal["keep", "lower", "unclear"]
    reason: str = Field(min_length=3)
    source_fact_ids: list[str] = Field(default_factory=list)


class Decision(Strict):
    id: str
    run_number: int = Field(ge=1)
    judgements: list[Judgement]
    verdict: str
    reasons_for: list[str]
    reasons_against: list[str]
    would_change_verdict: list[str]
    missing_information: bool = False  # Set by code. For a share the verdict is then still "hold" (A2.7)
    best_verdict_allowed: str | None = None
    rule_used: str | None = None
    final_draft_verdict: str | None = None
    confidence: Literal["high", "medium", "low"] | None = None
    confidence_reason: str | None = None
    decided_by: Literal["agent", "rules"] | None = None  # rules: no decision run was usable
    settled_because: str | None = None  # Why the three runs didn't simply agree, and what code did
    problems: list[str] = Field(default_factory=list)


# ------------------------------------------------------------------ report
class Sentence(Strict):
    id: str
    text: str = Field(min_length=2)
    kind: Literal["fact", "judgement"]
    fact_ids: list[str] = Field(default_factory=list)
    ratio_ids: list[str] = Field(default_factory=list)
    conflict_ids: list[str] = Field(default_factory=list)
    cells: dict[str, str] = Field(default_factory=dict, description="The other cells of its table row, such as Likelihood. The text itself is one cell too")
    citation_result: CitationResult | None = None
    citation_reason: str | None = None

    @model_validator(mode="after")
    def _facts_are_cited(self) -> "Sentence":
        if self.kind == "fact" and not (self.fact_ids or self.ratio_ids or self.conflict_ids):
            raise ValueError("a factual sentence needs at least one fact, ratio or conflict ID")
        return self


class Action(Strict):
    what: str = Field(min_length=5)
    why: str = Field(min_length=3)
    owner: str = Field(min_length=2)
    when: str = Field(min_length=2)
    finding_id: str = Field(min_length=3)


class Section(Strict):
    key: SectionKey
    sentences: list[Sentence] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)


class Report(Strict):
    id: str
    case_id: str
    version: int = Field(ge=1)
    language: Literal["en"] = "en"
    state: Literal["writing", "finished"] = "writing"
    sections: list[Section] = Field(default_factory=list)
