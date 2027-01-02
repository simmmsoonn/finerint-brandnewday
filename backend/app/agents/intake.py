"""Stage intake: confirms the company, checks the Hong Kong scope and drafts the plan."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from ..rules.engine import about_a_loan
from ..rules.loans import answered
from ..schemas import Case, Document, Question
from ..settings import config
from ..tools import call_tool
from ..tools.loan_form import form_answers
from ..tools.own_site import find_website
from ..data.net import ServiceError
from ..rules.figures import company_words
from ..tools.companies import can_hold, hong_kong_arm, owner_of, same_record
from ..tools.records import NO_RECORD, adopt_match, plan_rules
from .common import as_json, case_facts, prompt
from .crucial import NO_PRICE_GIVEN, look_early
from .models import ModelFailed, run_agent
from .scope import hkex_code, in_scope, registered_in_hong_kong

if TYPE_CHECKING:
    from .context import Context

# Unknown answers that matter, and the assumption each becomes (PRD section 4).
ASSUMPTIONS = {
    "lender": {"facility_type": "The facility type isn't known, so a general loan is assumed if an amount is given.", "amount": "The loan amount isn't known, so the decision covers the borrower and not a particular loan.",
               "tenor_months": "The loan period isn't known, so the longest period we offer is assumed.", "purpose": "The loan's purpose isn't known.", "repayment_source": "The repayment source isn't known, so operating cash flow is assumed.",
               "collateral": "No security was named, so the loan is treated as unsecured.", "guarantor": "No guarantor was named.", "ratio_limits": "The bank's own ratio limits weren't given, so the draft levels are used."},
    "equity": {"share_price": NO_PRICE_GIVEN, "targets": "No target prices were given, so the default DCF recipe is used if its figures can be found.", "expected_dividends": "Expected dividends weren't given, so none are assumed.",
               "holding_years": "The holding period wasn't given, so one year is assumed for target prices.", "peers": "No peers were named.", "cost_of_equity": "The cost of equity wasn't given, so it has to be found."},
    "startup": {"round_stage": "The stage of the round isn't known.", "proposed_amount": "The proposed amount isn't known.", "pre_money_valuation": "The valuation isn't known.", "pitch_claims": "No pitch claims were listed, so they are taken from the documents.",
                "must_have_conditions": "No must-have conditions were given."},
}


NO_LOAN = "No loan was requested, so this covers the borrower only. Questions about a loan's purpose, security and approval are left out (A2.3)."


def stated_assumptions(case: Case, documents: list[Document] | None = None) -> list[str]:
    """One sentence for every unknown answer, written by code so none is missed."""
    if case.goal == "lender" and not about_a_loan(case, documents or []):
        return [NO_LOAN, *([ASSUMPTIONS["lender"]["ratio_limits"]] if not case.intake.ratio_limits else [])]
    return [text for name, text in ASSUMPTIONS[case.goal].items() if (given := getattr(case.intake, name)) in (None, [], {}) or (isinstance(given, str) and not answered(given))]


def run_intake(ctx: "Context") -> str:
    """Returns the next stage: awaiting_approval or out_of_scope. An unknown answer becomes a stated assumption, so nobody is asked."""
    _drop_another_companys_code(ctx)
    case = ctx.case
    ctx.say("intake", f"Looking up {case.company.legal_name}", "started")
    _read_form(ctx)
    case = ctx.case
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*stated_assumptions(case, ctx.store.documents(ctx.case_id)), *case.assumptions])))
    questions = plan_rules(ctx)
    files = [{"document_id": document.id, "title": document.title, "type": document.document_type, "pages": document.page_count} for document in ctx.store.documents(ctx.case_id)]
    user = as_json({**case_facts(ctx), "uploaded_files": files, "checklist": [{"id": rule["id"], "text": rule["text"], "critical": rule["critical"]} for rule in questions]})
    done = lambda: bool(ctx.inbox.get("plan_saved"))  # noqa: E731
    try:
        run_agent(ctx, "intake", "research", prompt("intake"), user, steps=config()["limits"]["intake_steps"], finished=done, unfinished=lambda: "The plan isn't saved yet. Call save_plan with every checklist question.")
    except ModelFailed as error:
        ctx.say("intake", f"{error}. The standard checklist is used")
    if not ctx.inbox.get("plan_saved"):
        _standard_plan(ctx)
    _look_once_more(ctx)
    _look_in_the_group(ctx)
    ctx.store.update_case(ctx.case_id, assumptions=_said_once(ctx.case.assumptions, stated_assumptions(ctx.case, ctx.store.documents(ctx.case_id))))
    if not ctx.case.company.website and (site := find_website(ctx)):
        ctx.store.update_case(ctx.case_id, company=ctx.case.company.model_copy(update={"website": site}))
        ctx.say("intake", f"The company's own website seems to be {site}. Its reports there count as the company's own")
    stage = _scope(ctx)
    if stage == "awaiting_approval":
        look_early(ctx)
    return stage


def _read_form(ctx: "Context") -> None:
    """The answers on an uploaded application form become answers of the case, so nobody has to type them again and no report says "Not found" for them."""
    given = form_answers(ctx.case, ctx.store.documents(ctx.case_id), ctx.store.pages(ctx.case_id))
    if given:
        ctx.store.update_case(ctx.case_id, intake=ctx.case.intake.model_validate({**ctx.case.intake.model_dump(), **given}))
        ctx.say("intake", f"Read from the application form: {', '.join(name.replace('_', ' ') for name in given if name != 'currency')}")


def _drop_another_companys_code(ctx: "Context") -> None:
    """"Tencent Holdings" typed with HSBC's stock code 0005 would be valued at HSBC's share price. The name stays, and the person confirms the company that is found."""
    company = ctx.case.company
    code = hkex_code(company.stock_code)
    if company.confirmed_by_user or code is None or can_hold(company, code):
        return
    note = f"The stock code {code.split('.')[0]} belongs to {owner_of(code).legal_name}, so it isn't used for {company.legal_name}. Confirm which company you mean."
    ctx.store.update_case(ctx.case_id, company=company.model_copy(update={"stock_code": None}), assumptions=list(dict.fromkeys([note, *ctx.case.assumptions])))
    ctx.say("intake", note)


def _look_once_more(ctx: "Context") -> None:
    """One more look by code, if the agent never looked the company up, or a service failed while it did. In a live run SEC's search failed
    for one of two runs that started together, and a listed company was then shown as unchecked."""
    problems = ctx.inbox.get("company_problems")
    again = problems is None or bool(problems)
    if again:
        call_tool(ctx, "intake", "find_company", {"name": ctx.case.company.legal_name[:200], "stock_code": hkex_code(ctx.case.company.stock_code)})
    case = ctx.case
    if (again or case.company.confirmed_by_user) and (match := next((company for company in case.company_matches if same_record(company, case.company) and (company.lei or company.cik or company.listed_on_hkex)), None)):
        adopt_match(ctx, match)


def _look_in_the_group(ctx: "Context") -> None:
    """A start-up is often a Hong Kong company whose parent files with the SEC. If the parent's own list of subsidiaries shows it, that proves where it is registered,
    and the parent's filings have its accounts. Only for a start-up: a loan to a subsidiary must not be tested on its parent's figures."""
    case = ctx.case
    company = case.company
    if case.goal != "startup" or in_scope(company) or company.cik or company.lei or company.place_of_registration:
        return
    for group in case.company_matches:
        if not group.cik or not company_words(company.legal_name) < company_words(group.legal_name):
            continue
        try:
            proof = hong_kong_arm(ctx.services, company.legal_name, group, case.as_of_date)
        except ServiceError:
            continue  # The person can still say where it is registered
        if proof:
            ctx.store.update_case(ctx.case_id, company=company.model_copy(update={"place_of_registration": "Hong Kong", "hong_kong_incorporated": True, "cik": group.cik, "scope_evidence": f"{proof}. {group.scope_evidence or ''}".strip()}),
                                  assumptions=[*(text for text in case.assumptions if not text.startswith(NO_RECORD)), f"{company.legal_name} has no accounts of its own in public, so the figures are those of its group, {group.legal_name}."])
            ctx.say("intake", proof)
            return


_COMMON = {"the", "and", "for", "are", "was", "were", "not", "isn", "aren", "wasn", "weren", "known", "given", "assumed", "user", "this", "that", "with", "its", "has", "have", "been", "provided", "stated", "specified", "yet"}


def _said_once(assumptions: list[str], by_code: list[str]) -> list[str]:
    """Without the agent's own version of what code says already, such as "The valuation is not known" beside "The valuation isn't known"."""
    words = lambda text: {word for word in re.findall(r"[a-z]{3,}", text.casefold()) if word not in _COMMON}  # noqa: E731
    first = lambda text: words(text.split(", so ")[0])  # noqa: E731 - the unknown itself. What follows from it can differ
    said = [first(text) for text in by_code]
    return [text for text in dict.fromkeys(assumptions) if text in by_code or not first(text) or not any(known and len(first(text) & known) >= 0.66 * len(first(text)) for known in said)]


def _standard_plan(ctx: "Context") -> None:
    """The checklist in its own order, if the agent didn't save a plan."""
    case = ctx.case
    if not case.company_matches:
        call_tool(ctx, "intake", "find_company", {"name": case.company.legal_name, "stock_code": case.company.stock_code})
        case = ctx.case
    if case.company_matches:
        match = next((company for company in case.company_matches if in_scope(company)), case.company_matches[0])
        adopt_match(ctx, match)
    ctx.store.set_questions(ctx.case_id, [Question(id=rule["id"], text=rule["text"], order=index, researcher=rule["researcher"], critical=rule["critical"]) for index, rule in enumerate(plan_rules(ctx))])


def _scope(ctx: "Context") -> str:
    """The rule is applied by code. A company is refused only if its records show that it is neither listed nor registered in Hong Kong."""
    case = ctx.case
    company = case.company
    if in_scope(company):
        why = "is listed on HKEX" if company.listed_on_hkex else "is registered in Hong Kong" if registered_in_hong_kong(company) else f"has the Hong Kong stock code {hkex_code(company.stock_code)}, which you confirmed"
        ctx.say("intake", f"{company.legal_name} {why}, so it is in scope. Confirm {'the plan' if company.confirmed_by_user else 'the company and the plan'}", "finished")
        return "awaiting_approval"
    if not company.confirmed_by_user and (other := next((match for match in case.company_matches if in_scope(match)), None)):
        adopt_match(ctx, other)  # The user still confirms it, or picks it from the matches
        ctx.say("intake", "Confirm the company and the plan", "finished")
        return "awaiting_approval"
    if hkex_code(company.stock_code):
        note = f"The Hong Kong stock code {hkex_code(company.stock_code)} couldn't be checked automatically. Confirm it before research starts."
    elif ctx.inbox.get("company_problems") and not company.cik and company.place_of_registration:
        note = f"We couldn't check whether {company.legal_name} is listed in Hong Kong. Add its stock code before research starts, if it has one."
    elif company.place_of_registration or company.cik:
        ctx.say("intake", f"{company.legal_name} isn't a Hong Kong company", "finished")
        return "out_of_scope"
    else:
        note = "No public record shows where this company is registered. Confirm that it is registered in Hong Kong before research starts."
    ctx.store.update_case(ctx.case_id, assumptions=list(dict.fromkeys([*case.assumptions, note])))
    ctx.say("intake", note, "finished")
    return "awaiting_approval"


OUT_OF_SCOPE = "This company isn't listed on HKEX and isn't registered in Hong Kong. Version 1 covers Hong Kong companies only."
