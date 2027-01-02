from __future__ import annotations

import re
import time
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from ..agents.crucial import NOTHING, Need, ShareCount, drop_early, needs, share_count, started_without, tried_before
from ..agents.intake import ASSUMPTIONS
from ..agents.scope import hkex_code, in_scope
from ..data.store import new_id, now
from ..observe.jsonl import forget_case
from ..observe.settings import observe_settings
from ..rules.prices import AUTOMATIC, price_problem
from ..rules.verdict import label
from ..schemas import BorrowerType, Case, Company, CompanyType, DecimalText, Goal, Intake, Question
from ..settings import checklist, config
from .deps import CurrentOwner
from .errors import ApiError

router = APIRouter(prefix="/api/cases", tags=["cases"])


class NewCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: Goal
    company_name: str = Field(min_length=1, max_length=300)
    stock_code: str | None = Field(default=None, max_length=20)
    borrower_type: BorrowerType | None = None
    company_type: CompanyType = "ordinary"
    as_of_date: date | None = None
    intake: Intake = Field(default_factory=Intake)
    company: Company | None = Field(default=None, description="The match the user confirmed from GET /companies/lookup")


class CaseView(Case):
    """A case as the web app sees it, with the labels every output must carry."""
    review_status: str
    verdict_notice: str
    counts: dict[str, int]
    draft_verdict: str | None = None
    draft_verdict_label: str | None = None
    started: bool = Field(default=True, description="False for a new case whose plan was never asked for")


def view(owner: Any, case: Case) -> CaseView:
    labels = config()["labels"]
    final = next((decision for decision in reversed(owner.store.decisions(case.id)) if decision.final_draft_verdict), None)
    verdict = final.final_draft_verdict if final else None
    return CaseView(**case.model_dump(), review_status=labels["review_status"], verdict_notice=labels["verdict"], counts=owner.store.counts(case.id),
                    draft_verdict=verdict, draft_verdict_label=label(case.goal, verdict) if verdict else None,
                    started=case.stage != "intake" or owner.store.latest_run(case.id) is not None)


@router.get("")
def list_cases(owner: CurrentOwner) -> list[CaseView]:
    return [view(owner, case) for case in owner.store.list_cases()]


def check_price(price: str | None, day: date | None, as_of: date) -> None:
    """A price needs a date, and a case with a past date never uses a later price."""
    if price is None:
        return
    if Decimal(price) <= 0:
        raise ApiError(422, "The share price must be above zero")
    if day is None:
        raise ApiError(422, "Add the date of the share price")
    if day > as_of:
        raise ApiError(422, "The price is from after the date that this case uses information up to. Enter the closing price on or before that date")


def check_loan(amount: str | None, rate: str | None = None) -> None:
    """A loan of nothing, or a rate of 600%, is a typing mistake. The tests of the loan would silently use it."""
    if amount is not None and Decimal(amount) <= 0:
        raise ApiError(422, "The loan amount must be above zero")
    if rate is not None and not 0 <= Decimal(rate) <= 1:
        raise ApiError(422, "The interest rate must be between 0% and 100% a year")


@router.post("", status_code=201)
def create_case(body: NewCase, owner: CurrentOwner) -> CaseView:
    if body.goal != "lender" and body.borrower_type:
        raise ApiError(422, "Borrower type is only used for the lender goal")
    as_of = body.as_of_date or date.today()
    if as_of > date.today():
        raise ApiError(422, "The cut-off date can't be in the future")
    if as_of.year < 2000:  # A typed "21" becomes the year 21
        raise ApiError(422, "Check the year of the cut-off date. It can't be before 2000")
    for money in (body.intake.currency, body.intake.share_price_currency):
        if money is not None and not re.fullmatch(r"[A-Za-z]{3}", money):
            raise ApiError(422, "Give a currency as its three letters, such as HKD")
    check_price(body.intake.share_price, body.intake.share_price_date, as_of)
    check_loan(body.intake.amount, body.intake.interest_rate)
    if body.company:  # A stock code that the records don't show is kept, because the user confirmed it with the company
        company = body.company.model_copy(update={"confirmed_by_user": True, "stock_code": body.company.stock_code or hkex_code(body.stock_code)})
    else:
        company = Company(legal_name=body.company_name.strip(), stock_code=body.stock_code)
    listed = bool(company.stock_code)
    case = Case(id=new_id("case"), created_at=now(), goal=body.goal, borrower_type="large" if listed and body.goal == "lender" else body.borrower_type,
                company_type=body.company_type, company=company, as_of_date=as_of, intake=body.intake)
    return view(owner, owner.store.add_case(case))


@router.get("/{case_id}")
def get_case(case_id: str, owner: CurrentOwner) -> CaseView:
    return view(owner, owner.store.get_case(case_id))


@router.delete("/{case_id}", status_code=204)
def delete_case(case_id: str, owner: CurrentOwner, request: Request) -> None:
    owner.store.get_case(case_id)
    jobs = request.app.state.jobs
    if jobs.stop(owner, case_id):
        end = time.monotonic() + 3  # A run that waits for a model can take minutes to end. Without its case it can't save anything, so it ends by itself
        while jobs.is_running(owner, case_id) and time.monotonic() < end:
            time.sleep(0.05)
    owner.store.delete_case(case_id)
    request.app.state.jobs.progress.forget((owner.user_id, case_id))
    forget_case(observe_settings().log_dir, case_id)  # The internal logs of a deleted case go too


# ------------------------------------------------------------------ the research plan
class Plan(BaseModel):
    company: Company
    company_matches: list[Company]
    borrower_type: BorrowerType | None
    company_type: CompanyType
    assumptions: list[str]
    questions: list[Question]
    share_count: ShareCount | None = None  # For listed shares, from the company's own newest report. Show price x shares beside the price
    price_warning: str | None = None  # Why the price isn't current


class PlanEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company: Company | None = None
    questions: list[Question] | None = Field(default=None, max_length=30)  # Each one costs research, and a plan has about 12
    borrower_type: BorrowerType | None = None
    company_type: CompanyType | None = None
    price: "SharePrice | None" = Field(default=None, description="The share price that the person looked up")
    loan: "LoanDetails | None" = Field(default=None, description="The amount and purpose of the loan, if they were missing")
    fx_rate: DecimalText | None = Field(default=None, description="How much of the accounts' currency one unit of the price's currency is worth, if the official service doesn't have it")
    nothing: Literal["existing_debts", "signed_revenue"] | None = Field(default=None, description="The person says that there is none. It is kept as the company's own claim")


class SharePrice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    price: DecimalText
    currency: str = Field(min_length=3, max_length=3)
    day: date
    source: str | None = Field(default=None, max_length=200)


class LoanDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: DecimalText | None = None
    currency: str | None = Field(default=None, max_length=3)
    purpose: str | None = Field(default=None, min_length=2, max_length=500)


PlanEdit.model_rebuild()


def _plan(owner: Any, case: Case) -> Plan:
    return Plan(company=case.company, company_matches=case.company_matches, borrower_type=case.borrower_type, company_type=case.company_type, assumptions=case.assumptions, questions=owner.store.questions(case.id), share_count=share_count(owner.store, case),
                price_warning=price_problem(case.intake.share_price_date, case.as_of_date) if case.intake.share_price else None)


@router.get("/{case_id}/plan")
def get_plan(case_id: str, owner: CurrentOwner) -> Plan:
    return _plan(owner, owner.store.get_case(case_id))


@router.put("/{case_id}/plan")
def edit_plan(case_id: str, body: PlanEdit, owner: CurrentOwner) -> Plan:
    case = owner.store.get_case(case_id)
    if case.stage != "awaiting_approval":
        raise ApiError(409, "The plan can only be changed while it waits for approval", "wrong_stage")
    # Everything is checked before anything is saved, so a refused change leaves nothing behind
    if body.price:
        check_price(body.price.price, body.price.day, case.as_of_date)
    if body.loan and case.goal == "lender":
        check_loan(body.loan.amount)
    if body.fx_rate and Decimal(body.fx_rate) <= 0:
        raise ApiError(422, "The exchange rate must be above zero")
    if body.questions is not None and not body.questions:
        raise ApiError(422, "Keep at least one question")
    if body.price:
        intake = case.intake.model_copy(update={"share_price": body.price.price, "share_price_currency": body.price.currency.upper(), "share_price_date": body.price.day, "share_price_source": body.price.source})
        case = owner.store.update_case(case_id, intake=intake, assumptions=[text for text in case.assumptions if text != ASSUMPTIONS["equity"]["share_price"]])
    if body.loan and case.goal == "lender":
        given = {name: value for name, value in body.loan.model_dump().items() if value is not None}
        old = {text for name, text in ASSUMPTIONS["lender"].items() if name in given}
        case = owner.store.update_case(case_id, intake=case.intake.model_copy(update=given), assumptions=[text for text in case.assumptions if text not in old])
    if body.fx_rate:
        case = owner.store.update_case(case_id, intake=case.intake.model_copy(update={"fx_to_reporting_currency": body.fx_rate}))
    if body.nothing:
        case = owner.store.update_case(case_id, assumptions=list(dict.fromkeys([NOTHING[body.nothing], *case.assumptions])))
    if body.company and (body.company.legal_name, body.company.stock_code) != (case.company.legal_name, case.company.stock_code):
        drop_early(owner.store, case)  # Reports that were fetched for the other company
        if case.intake.share_price_source in AUTOMATIC and not body.price:  # And its price
            case = owner.store.update_case(case_id, intake=case.intake.model_copy(update={"share_price": None, "share_price_currency": None, "share_price_date": None, "share_price_source": None}))
    if body.company:
        case = owner.store.update_case(case_id, company=body.company.model_copy(update={"confirmed_by_user": True}))
    if body.borrower_type:
        case = owner.store.update_case(case_id, borrower_type="large" if case.company.stock_code else body.borrower_type)
    if body.company_type:
        case = owner.store.update_case(case_id, company_type=body.company_type)
    if body.questions is not None:
        # The user can reword, add, remove, put back and reorder. Which questions are critical is set by the checklist.
        critical = {rule["id"]: rule["critical"] for rule in checklist(case.goal)} | {question.id: question.critical for question in owner.store.questions(case_id)}
        owner.store.set_questions(case_id, [question.model_copy(update={"order": index, "status": "open", "status_reason": None,
                                                                        "critical": critical.get(question.id, False)}) for index, question in enumerate(body.questions)])
    return _plan(owner, case)


@router.get("/{case_id}/needs")
def get_needs(case_id: str, owner: CurrentOwner) -> list[Need]:
    """What a full result can't do without and the app doesn't have: reports, the share price, or a file that seems to be something else. Empty if nothing is missing. Asked once, before the research."""
    case = owner.store.get_case(case_id)
    tried = tried_before(owner.store, case)
    return needs(owner.store, case, tried, looked=tried is not None)


@router.post("/{case_id}/plan/approve")
def approve_plan(case_id: str, owner: CurrentOwner, request: Request) -> CaseView:
    case = owner.store.get_case(case_id)
    if case.stage != "awaiting_approval":
        raise ApiError(409, "This plan isn't waiting for approval", "wrong_stage")
    if not case.company.confirmed_by_user:
        raise ApiError(409, "Confirm the company first", "company_not_confirmed")
    if not in_scope(case.company):
        owner.store.set_stage(case_id, "out_of_scope", "The company isn't listed on HKEX and isn't registered in Hong Kong")
        return view(owner, owner.store.get_case(case_id))
    if not owner.store.questions(case_id):
        raise ApiError(409, "The plan has no questions", "empty_plan")
    if without := started_without(owner.store, case, looked=tried_before(owner.store, case) is not None):
        owner.store.update_case(case_id, assumptions=list(dict.fromkeys([*without, *case.assumptions])))
    owner.store.set_stage(case_id, "researching")
    request.app.state.jobs.start(owner, case_id)
    return view(owner, owner.store.get_case(case_id))

