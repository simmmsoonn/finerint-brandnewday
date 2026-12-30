from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from ..agents.deciding import final_decision
from ..data.sessions import Owner
from ..export.citations import Citation, Citer
from ..export.content import build
from ..export.docx import make_docx
from ..export.pdf import make_pdf
from ..rules.engine import has_loan_request
from ..rules.verdict import best_verdict, headline, label, step
from ..schemas import Claim, Conflict, Decision, Document, Fact, Finding, Gap, Question, Ratio, Report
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
    headline: str  # The label, with "covers the borrower only" if no loan was requested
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
    facts: list[FactView]
    sources: list[Document]
    source_labels: dict[str, str]  # Document ID -> its short name
    citations: dict[str, list[Citation]]  # Sentence ID -> its sources, one for each document
    models: dict[str, Any]


def collect(owner: Owner, case_id: str) -> ReportView:
    """Everything the report screen and the exports show, in one place."""
    store, labels = owner.store, config()["labels"]
    case = store.get_case(case_id)
    documents = {document.id: document for document in store.documents(case_id)}
    pages = {page.id: page for page in store.pages(case_id)}
    stored = store.facts(case_id)
    citer = Citer(case_id, case.company.legal_name, documents.values(), {page.id: (page.document_id, page.number) for page in pages.values()}, stored)
    report, by_id = store.report(case_id), {fact.id: fact for fact in stored}
    citations = {sentence.id: found for section in (report.sections if report else []) if section.key not in ("coverage", "sources") for sentence in section.sentences if (found := citer.cite(by_id[name] for name in sentence.fact_ids if name in by_id))}
    facts = [FactView(**fact.model_dump(), citation=citer.cite([fact])[0], document_id=pages[fact.page_id].document_id, document_title=documents[pages[fact.page_id].document_id].title, page_number=pages[fact.page_id].number, tier=documents[pages[fact.page_id].document_id].tier,
                      published_on=str(documents[pages[fact.page_id].document_id].published_on or "") or None) for fact in stored]
    decision, verdict = final_decision(store, case_id), None
    if decision:
        allowed = best_verdict(saved_inputs(owner, case_id), store.findings(case_id))
        verdict = Verdict(verdict=decision.final_draft_verdict, label=label(case.goal, decision.final_draft_verdict), headline=headline(case.goal, decision.final_draft_verdict, loan_request=has_loan_request(case)), step=step(case.goal, decision.final_draft_verdict, decision.missing_information), missing_information=decision.missing_information, best_verdict_allowed=decision.best_verdict_allowed, best_verdict_label=label(case.goal, decision.best_verdict_allowed),
                          rule_used=decision.rule_used, rule_reasons=allowed.reasons, conditions=allowed.conditions, confidence=decision.confidence, confidence_reason=decision.confidence_reason, decided_by=decision.decided_by, settled_because=decision.settled_because, notice=labels["verdict"], review_status=labels["review_status"])
    run = store.latest_run(case_id)
    return ReportView(case=view(owner, case), report=report, verdict=verdict, decisions=store.decisions(case_id), ratios=store.ratios(case_id), findings=store.findings(case_id), conflicts=store.conflicts(case_id), claims=store.claims(case_id),
                      gaps=store.gaps(case_id), coverage=store.questions(case_id), facts=facts, sources=list(documents.values()), source_labels=citer.labels, citations=citations, models=run["models"] if run else {})


@router.get("/report")
def get_report(case_id: str, owner: CurrentOwner) -> ReportView:
    """The report with its ratios, conflicts, gaps, coverage and sources. Partial results are shown before it is finished."""
    return collect(owner, case_id)


@router.get("/export", response_class=Response, responses={200: {"content": {"application/pdf": {}, "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {}}, "description": "The report as a file"}})
def export(case_id: str, owner: CurrentOwner, format: Annotated[Literal["pdf", "docx"], Query()] = "pdf") -> Response:
    data = collect(owner, case_id)
    if data.report is None or data.verdict is None or data.case.stage != "finished":
        raise ApiError(409, "The report isn't finished yet", "report_not_ready")
    content = build(data)
    body = make_pdf(content) if format == "pdf" else make_docx(content)
    name = re.sub(r"[^A-Za-z0-9]+", "-", data.case.company.legal_name).strip("-")[:60] or "report"
    kind = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(body, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}-{data.case.goal}.{format}"', "Cache-Control": "no-store"})
