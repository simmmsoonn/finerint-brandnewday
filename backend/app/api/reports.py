from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Callable, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field

from ..agents.crucial import WITHOUT, priced_shares
from ..agents.deciding import final_decision
from ..agents.gaps import in_order, partly_open
from ..agents.selecting import changes_of, price_lines
from ..data.sessions import Owner
from ..export.citations import Citation, Citer
from ..export.designs import DesignName
from ..export.document import draw_sheets, rule_names
from ..export.record import Content, content_of, money
from ..export.sheets_docx import make_sheets_docx
from ..export.sheets_pdf import make_sheets_pdf
from ..rules.changes import say
from ..rules.engine import has_loan_request
from ..rules.figures import LEFT_OUT
from ..rules.levels import EXCEPTIONS
from ..rules.verdict import as_decided, best_verdict, disclosure, headline, label, step
from ..schemas import Case, Claim, Conflict, Decision, Document, Fact, Finding, Gap, Question, Ratio, Report
from ..settings import config
from .cases import CaseView, view
from .deps import CurrentOwner
from .errors import ApiError
from .runs import saved_inputs

router = APIRouter(prefix="/api/cases/{case_id}", tags=["reports"])


class FactView(Fact):
    document_id: str
    document_title: str
    page_number: int
    tier: str
    published_on: str | None
    citation: Citation  # Short and linked. Show this, not the document's full title


class Verdict(BaseModel):
    verdict: str
    label: str
    headline: str  # "Analysis result: " and the label, with "(covers the borrower only, …)" if no loan was requested
    disclosure: str  # The note close to the decision (A2.7). Empty if the settings leave it out
    step: str
    missing_information: bool
    best_verdict_allowed: str
    best_verdict_label: str
    rule_used: str
    rule_reasons: list[str]
    conditions: list[str]
    confidence: str
    confidence_reason: str
    decided_by: str
    settled_because: str | None  # Show it beside the verdict if there is one
    notice: str
    review_status: str


class LevelRule(BaseModel):
    """The limits behind a ratio's level, for the scales on the report and the source screen. Limits are decimals as text: 0.60 for a unit of percent or points is 60%.

    A row with level_source "covenant" was tested against its own loan's limit instead. That limit is in the row's notes.
    """
    name: str
    better: Literal["higher", "lower"]
    healthy: str | None  # On this limit or better: Healthy. Null: the ratio has no levels
    high: str | None  # Worse than this: High. In between: Warning. Null: no High column. For K1 both are points above the bank's own requirement
    unit: str  # x, percent, points, months or currency
    formula: str
    requirement: str | None = Field(default=None, description="K1 only: the bank's own CET1 requirement, if it was found")
    capped: bool = Field(default=False, description="An asterisk ratio: past the High limit it is still shown as a Warning")
    note: str | None = Field(default=None, description="What else sets this level, if these limits don't decide it alone")
    sector_name: str | None = Field(default=None, description="The sector whose own limits are shown beside the general ones")
    sector_healthy: str | None = None
    sector_high: str | None = None


class ValuationMethod(BaseModel):
    name: str  # Discounted cash flow, User target prices, Peer multiples, Fair price-to-book or Peer price-to-book
    value: str  # Per share. For a method with cases it is their weighted value
    bear: str | None = None
    base: str | None = None
    bull: str | None = None
    fact_ids: list[str]
    notes: list[str]


class YearlyRow(BaseModel):
    """One case: what a share is worth today, and what one bought at today's price could be worth after 1, 2 and 3 years."""
    case: Literal["bear", "base", "bull"]
    value: str
    worth_more: str  # Yes, Too close to call or No
    yearly_return: str
    years: list[str]


class YearlyTable(BaseModel):
    """A4.7. Display only: label it "An illustration based on our assumptions, not a forecast." """
    method: str
    rows: list[YearlyRow]


class DcfDetails(BaseModel):
    discount_rate: str
    last_growth: str  # Last year's actual sales growth
    growth_the_price_needs: str | None = None  # First-year growth at which the DCF gives today's price. Null: outside -50% to 150%
    higher_rate: str
    value_at_higher_rate: str
    lower_rate: str | None = None
    value_at_lower_rate: str | None = None
    value_without_growth: str
    value_with_other_stakes: str | None = None  # Including stakes in other companies
    value_after_share_pay: str | None = None  # With pay in shares taken off the cash flow
    second_look_value: str | None = None  # For a company that is still building: spending on growth replaced by depreciation
    second_look_return: str | None = None


class UncheckedRate(BaseModel):
    """What one share would be worth at the cost of equity from web pages that nobody has checked. Shown beside the 8% floor, and never counted."""
    method: str
    cost_of_equity: str
    value: str
    yearly_return: str


class TwelveMonthTarget(BaseModel):
    """The 12-month target price, or why there is none. It never changes the decision. Prices are per share in `currency`, and differences are fractions."""
    kind: Literal["single", "range", "none"]
    reason: str | None = None  # Why there is a range, or no target
    price: str | None = None  # Of a single target
    low: str | None = None  # Of a range
    high: str | None = None
    method: str | None = None
    cases: dict[str, str] = Field(default_factory=dict)  # bear, base and bull
    currency: str | None = None
    price_date: str | None = None
    difference: list[str] = Field(default_factory=list)  # Against today's price: one for a single target, two for a range
    dividends: str | None = None  # Expected in the next 12 months, already taken off
    note: str | None = None


class ValuationView(BaseModel):
    """How the shares were valued. Values are per share in `currency`. Rates and returns are fractions: 0.144 is 14.4%."""
    currency: str | None
    price: str | None
    price_date: str | None
    price_fact_ids: list[str]
    price_given_by_user: bool
    leading_method: str | None  # The method that sets the expected return
    value: str | None  # The leading method's value
    above_price: str | None  # value / price - 1
    expected_return: str | None  # A year, after trading costs
    required_return: str | None
    required_is_estimate: bool
    meets_required: bool | None
    bear_return: str | None
    methods: list[ValuationMethod]
    methods_needed: int
    methods_agree: bool
    dcf: DcfDetails | None
    unchecked: UncheckedRate | None = None  # Only if the cost of equity wasn't found in a checked source, and web pages give one
    target: TwelveMonthTarget | None = None  # Null for older runs
    yearly: list[YearlyTable] = Field(default_factory=list)  # Empty for older runs, and without a usable price or value
    explained: list[str] = Field(default_factory=list)  # Why two figures that look alike differ. Empty for older runs
    second_look: str | None = None  # Why a second result makes this a Hold at best
    missing: list[str]
    limits_confidence: list[str]
    notes: list[str]


class ChangeView(BaseModel):
    """One line of "What changed since the last annual accounts"."""
    name: str
    period: str
    now: str
    before: str | None
    worse: bool | None  # Null: neither good nor bad, or there is nothing to compare it with
    turned_negative: bool
    fact_ids: list[str]


class ReportVersion(BaseModel):
    version: int
    created_at: datetime
    available: bool  # False: it is from before older versions were kept


class ReportView(BaseModel):
    case: CaseView
    report: Report | None
    verdict: Verdict | None
    decisions: list[Decision]
    ratios: list[Ratio]
    findings: list[Finding]
    conflicts: list[Conflict]
    claims: list[Claim]
    gaps: list[Gap]
    coverage: list[Question]
    partly_open: list[str] = []  # Verified questions of which an important part is still missing. Show them as partly confirmed
    facts: list[FactView]
    sources: list[Document]
    source_labels: dict[str, str]  # Document ID -> its short name
    citations: dict[str, list[Citation]]  # Sentence ID -> its sources, one for each document
    models: dict[str, Any]
    levels: dict[str, LevelRule]  # Ratio code -> its draft limits
    market_value: str | None = None  # Price x shares in the company's newest report
    edited: bool = False  # True: a person has saved their own copy
    changes: list[ChangeView] = Field(default_factory=list)  # What changed since the last annual accounts, worked out by code
    started_without: list[str] = Field(default_factory=list)  # Crucial things that the person went on without. Show them at the top
    left_out: list[str] = Field(default_factory=list)  # Newer figures that the ratios don't include, and why. Show them beside the ratios (A2.1)
    price_note: list[str] = Field(default_factory=list)  # Where the share price comes from, and if it is old. Show it under the valuation
    valuation: ValuationView | None = None  # For shares, and for a start-up at a public offer. Null for older runs
    versions: list[ReportVersion] = Field(default_factory=list)  # The finished ones and the newest, the oldest first


# What else sets a level, beside its limits. The rules are in app/rules.
_ALSO = {
    "E1": "High only if it is below the healthy limit in each of the last 3 years.",
    "L16": "With no interest to pay, only the sign counts: a business that loses cash is High.",
    "L19": "High above 50%, although there is no professional benchmark. There is no Warning level.",
    "L18": "High only if it is below zero in each of the last 2 years.",
    "K1": "The limits are points above the bank's own requirement.",
    "K7": "Profit for the year, the latest quarter and the dividend count too. The worst of them sets the level.",
    "S8": "Read together with gross margin. High only if the margin fell too.",
    "N2": "High only if it is above the healthy limit in each of the last 3 years and not improving.",
}
_LENDER_ALSO = "For a lender, High only if return on equity is negative."


def level_rules(ratios: list[Ratio], goal: str = "lender") -> dict[str, LevelRule]:
    known, sectors, rules = config()["levels"], config()["sector_levels"], {}
    for ratio in ratios:
        if ratio.code in rules or ratio.code not in known:
            continue
        rule, own_sector = known[ratio.code], next((other.sector for other in ratios if other.code == ratio.code and other.sector), None)
        special = goal == "lender" and ratio.code in ("K6", "N3")
        sector = sectors.get(own_sector or "", {})
        limits = sector.get(ratio.code, {})
        rules[ratio.code] = LevelRule(name=rule["name"], better=rule["better"], healthy=_text(rule["healthy"]), high=None if special else _text(rule["high"]), unit=rule["unit"], formula=rule["formula"], requirement=_requirement(ratios) if ratio.code == "K1" else None,
                                      capped=not rule["benchmark"] and ratio.code not in EXCEPTIONS and rule["high"] is not None, note=_LENDER_ALSO if special else _ALSO.get(ratio.code), sector_name=sector.get("applies_to") if limits else None,
                                      sector_healthy=_text(limits.get("healthy")), sector_high=_text(limits.get("high")))
    return rules


def _requirement(ratios: list[Ratio]) -> str | None:
    """The requirement that K1 was read against, from the note that the calculator wrote beside it."""
    notes = [note for ratio in ratios if ratio.code == "K1" and ratio.variant == "main" for note in ratio.notes]
    found = next((match for note in notes if (match := re.match(r"The bank's requirement is (\d+(?:\.\d+)?)%", note))), None)
    return format(Decimal(found.group(1)) / 100, "f") if found else None


def valuation_view(saved: dict[str, Any] | None) -> ValuationView | None:
    """From what the calculation saved with the run."""
    if not saved:
        return None
    methods = [ValuationMethod(**{name: method[name] for name in ("name", "value", "fact_ids", "notes")}, **method["cases"]) for method in saved["methods"]]
    leading = next((method for method in methods if method.name == saved["leading_method"]), None)
    price, expected, required = saved["price"], saved["expected_return"], saved["required_return"]
    return ValuationView(**{name: value for name, value in saved.items() if name not in ("methods", "dcf")}, methods=methods, dcf=DcfDetails(**saved["dcf"]) if saved["dcf"] else None, methods_needed=config()["equity"]["minimum_methods"], value=leading.value if leading else None,
                         above_price=format((Decimal(leading.value) / Decimal(price) - 1).quantize(Decimal("0.0001")), "f") if leading and price else None, meets_required=Decimal(expected) >= Decimal(required) if expected and required else None)


def _changes(facts: list[Fact], documents: dict[str, Document], case: Case) -> list[ChangeView]:
    return [ChangeView(name=change.name, period=change.period, now=say(change.now, change.currency), before=None if change.before is None else say(change.before, change.currency), worse=change.worse, turned_negative=change.turned, fact_ids=change.facts) for change in changes_of(facts, documents, case.company.legal_name, case.company_type)]


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def _saved_valuation(store: Any, case_id: str) -> dict[str, Any] | None:
    """Of the run that these ratios belong to. A new run clears the ratios first, so an older run's valuation isn't shown with it."""
    if not store.ratios(case_id):
        return None
    return next((run["state"].get("valuation") for run in reversed(store.runs(case_id)) if "verdict_inputs" in run["state"]), None)


def collect(owner: Owner, case_id: str) -> ReportView:
    """Everything the report screen and the exports show, in one place."""
    store, labels = owner.store, config()["labels"]
    case = store.get_case(case_id)
    documents = {document.id: document for document in store.documents(case_id)}
    pages = {page.id: page for page in store.pages(case_id)}
    stored = store.facts(case_id)
    pages_of = {page.id: documents[page.document_id] for page in pages.values()}
    citer = Citer(case_id, case.company.legal_name, documents.values(), {page.id: (page.document_id, page.number) for page in pages.values()}, stored)
    report, by_id = store.report(case_id), {fact.id: fact for fact in stored}
    citations = {sentence.id: found for section in (report.sections if report else []) if section.key not in ("coverage", "sources") for sentence in section.sentences if (found := citer.cite(by_id[name] for name in sentence.fact_ids if name in by_id))}
    facts = [FactView(**fact.model_dump(), citation=citer.cite([fact])[0], document_id=pages[fact.page_id].document_id, document_title=documents[pages[fact.page_id].document_id].title, page_number=pages[fact.page_id].number, tier=documents[pages[fact.page_id].document_id].tier,
                      published_on=str(documents[pages[fact.page_id].document_id].published_on or "") or None) for fact in stored]
    decision, verdict = final_decision(store, case_id), None
    if decision:
        inputs = saved_inputs(owner, case_id)
        allowed = as_decided(best_verdict(inputs, store.findings(case_id)), decision, inputs)
        verdict = Verdict(verdict=decision.final_draft_verdict, label=label(case.goal, decision.final_draft_verdict), headline=headline(case.goal, decision.final_draft_verdict, loan_request=has_loan_request(case)), disclosure=disclosure(case.goal, case.company.legal_name, target=((_saved_valuation(store, case_id) or {}).get("target") or {}).get("kind") in ("single", "range")),
                          step=step(case.goal, decision.final_draft_verdict, decision.missing_information), missing_information=decision.missing_information, best_verdict_allowed=decision.best_verdict_allowed, best_verdict_label=label(case.goal, decision.best_verdict_allowed),
                          rule_used=decision.rule_used, rule_reasons=allowed.reasons, conditions=allowed.conditions, confidence=decision.confidence, confidence_reason=decision.confidence_reason, decided_by=decision.decided_by, settled_because=decision.settled_because, notice=labels["verdict"], review_status=labels["review_status"])
    run, shares = store.latest_run(case_id), priced_shares(store, case)
    worth = money(Decimal(case.intake.share_price) * shares, case.intake.share_price_currency) if shares and case.intake.share_price else None
    return ReportView(case=view(owner, case), report=report, verdict=verdict, decisions=store.decisions(case_id), ratios=store.ratios(case_id), findings=store.findings(case_id), conflicts=store.conflicts(case_id), claims=store.claims(case_id),
                      gaps=in_order(store.gaps(case_id), {question.id for question in store.questions(case_id) if question.critical}, case.goal, case.company_type), coverage=store.questions(case_id), partly_open=sorted(partly_open(store.questions(case_id), store.gaps(case_id))), facts=facts, sources=list(documents.values()), source_labels=citer.labels, citations=citations, models=run["models"] if run else {},
                      levels=level_rules(store.ratios(case_id), case.goal), valuation=valuation_view(_saved_valuation(store, case_id)), edited=bool(report and store.report_edit(case_id, report.id)),
                      changes=_changes(stored, pages_of, case), started_without=[text.removeprefix(WITHOUT) for text in case.assumptions if text.startswith(WITHOUT)], left_out=[text for text in case.assumptions if LEFT_OUT.search(text)], price_note=price_lines(case, stored, pages_of, str(shares) if shares else None), market_value=worth)


def keep_version(owner: Owner, case_id: str) -> Callable[[], None]:
    """Reads a finished report as it is now. Call the result to save it, just before a new run works everything out again."""
    data = collect(owner, case_id)
    if data.case.stage != "finished" or data.report is None:
        return lambda: None  # An update that stopped or failed. The version before it is saved already
    body = data.model_dump(mode="json", exclude={"versions", "edited"})
    return lambda: owner.store.save_report_view(case_id, data.report.id, body)


def read_version(owner: Owner, case_id: str, version: int | None) -> ReportView:
    """The newest report, or an older version as its screen was."""
    store = owner.store
    store.get_case(case_id)
    every = store.report_versions(case_id)
    wanted = next((one for one in every if one["version"] == version), None)
    if version is None or (wanted and wanted is every[-1]):
        data = collect(owner, case_id)
    elif wanted is None:
        raise ApiError(404, "This report has no such version", "no_such_version")
    elif (body := store.report_view(case_id, wanted["id"])) is None:
        raise ApiError(404, "This version was replaced before older versions were kept, so it can't be opened", "version_not_kept")
    else:
        data = ReportView(**body, edited=bool(store.report_edit(case_id, wanted["id"])))
        if data.verdict and not config()["labels"]["show_disclosure"]:
            data.verdict.disclosure = ""
    data.versions = [ReportVersion(version=one["version"], created_at=one["created_at"], available=one["kept"] or one is every[-1]) for one in every if one["state"] == "finished" or one is every[-1]]
    return data


@router.get("/report")
def get_report(case_id: str, owner: CurrentOwner, version: int | None = None) -> ReportView:
    """The report with its ratios, conflicts, gaps, coverage and sources. Partial results are shown before it is finished. version: an older one, as it was."""
    return read_version(owner, case_id, version)


@router.get("/export", response_class=Response, responses={200: {"content": {"application/pdf": {}, "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {}}, "description": "The report as a file"}})
def export(case_id: str, owner: CurrentOwner, format: Annotated[Literal["pdf", "docx"], Query()] = "pdf") -> Response:
    data = collect(owner, case_id)
    if data.report is None or data.verdict is None or data.case.stage != "finished":
        raise ApiError(409, "The report isn't finished yet", "report_not_ready")
    content = content_of(owner.store, data)
    return as_file(format, data, content, draw_sheets(content, rule_names(data.ratios)), content.status)


def as_file(format: str, data: ReportView, content: Content, sheets: list[Any], footnote: str, design: DesignName = "house") -> Response:
    """The same sheets as a PDF or a Word file, in the chosen design."""
    given = {"company": content.title, "kind": content.type, "verdict": data.verdict.headline, "day": content.date, "footnote": footnote, "charts": content.charts, "design": design}
    body = make_sheets_pdf(sheets, **given, review_status=content.levels_note) if format == "pdf" else make_sheets_docx(sheets, **given)
    name = re.sub(r"[^A-Za-z0-9]+", "-", content.title).strip("-")[:60] or "report"
    kind = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(body, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}-{data.case.goal}.{format}"', "Cache-Control": "no-store"})
