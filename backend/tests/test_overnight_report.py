"""The report text fixes of the overnight plan (R5 to R11, A10 to A14). Every company here is invented."""
from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest

from app.agents.completing import Contradictions, Pair, by_code, contradictions, is_weak, large_debts, missing_risks, rebuilt
from app.agents.said import wrong_detail, wrong_level, wrong_period
from app.agents.writing import leave_out_unsupported, run_verification
from app.data.store import new_id
from app.rules.claims import bare_claim
from app.rules.conditions import how_to_check, is_condition, when_due
from app.rules.engine import _own_checks, is_secured
from app.rules.figures import Fig
from app.rules.findings import make_finding
from app.rules.levels import make_ratio
from app.schemas import Intake, Section, Sentence
from app.tools.loan_form import clean_answer, form_answers, read_form

from .builders import fact
from .conftest import make_case, make_questions
from .fakes import make_context

TODAY = date(2027, 1, 2)
YEAR, HALF, QUARTER = (date(2025, 1, 1), date(2025, 12, 31)), (date(2026, 1, 1), date(2026, 6, 30)), (date(2026, 4, 1), date(2026, 6, 30))
CASE = make_case(as_of=TODAY)
US = CASE.company.legal_name


def flow(item, value, period, **rest):
    return fact(item, value, case=CASE, start=period[0], end=period[1], **{"id": f"fact_{item}_{value}", **rest})


# ------------------------------------------------------------------ R6: the period
@pytest.mark.parametrize("text, period, wrong", [
    ("Revenue was RMB 500.0 million in the six months to 30 June 2026.", QUARTER, True), ("Revenue was RMB 500.0 million in the second quarter of 2026.", QUARTER, False), ("Half-year revenue was RMB 500.0 million.", HALF, False),
    ("Revenue for the full year was RMB 500.0 million.", HALF, True), ("Revenue was RMB 500.0 million in the year to 31 December 2025.", YEAR, False), ("Revenue was RMB 500.0 million, a quarter of the group's sales.", YEAR, False),
    ("Revenue was RMB 500.0 million.", QUARTER, False), ("Revenue was RMB 500.0 million, enough for the debt due within 12 months.", HALF, False)])
def test_the_period_in_words_is_the_period_of_the_figure(text, period, wrong):
    assert bool(wrong_period(text, [flow("revenue", "500", period)])) is wrong


def test_a_balance_has_no_length():
    assert wrong_period("Cash was RMB 500.0 million after six months.", [fact("cash_unrestricted", "500", case=CASE, end=date(2026, 6, 30))]) is None


# ------------------------------------------------------------------ A10: year, currency, company, name
@pytest.mark.parametrize("text, problem", [
    ("Revenue was RMB 500.0 million in 2025.", None), ("Revenue was RMB 500.0 million in 2024.", "not for 2024"), ("Revenue was RMB 500.0 million for the year to 31 December 2024.", "not for 2024"),
    ("Revenue was HK$500.0 million in 2025.", "is in RMB"), ("Revenue was CNY 500.0 million in 2025.", None), ("Operating profit was RMB 500.0 million in 2025.", "is revenue in its source"),
    ("In 2024 the company moved. Revenue was RMB 500.0 million in 2025.", None), ("Sales rose to RMB 500.0 million.", None)])
def test_what_stands_beside_a_number_is_checked(text, problem):
    found = wrong_detail(text, [flow("revenue", "500", YEAR)], US)
    assert (found is None) if problem is None else problem in found


def test_each_number_keeps_its_own_year():
    both = [flow("revenue", "500", YEAR), flow("revenue", "400", (date(2024, 1, 1), date(2024, 12, 31)))]
    assert wrong_detail("Revenue was RMB 500.0 million in 2025, against RMB 400.0 million in 2024.", both, US) is None
    assert "not for 2024" in wrong_detail("Revenue was RMB 500.0 million in 2024, against RMB 400.0 million in 2025.", both, US)


def test_a_figure_of_another_company_needs_its_name():
    peer = [flow("revenue", "500", YEAR, company="Blue Harbour Foods Limited")]
    assert "Blue Harbour Foods" in wrong_detail("Revenue was RMB 500.0 million.", peer, US)
    assert wrong_detail("Blue Harbour had revenue of RMB 500.0 million.", peer, US) is None


def test_a_level_in_words_is_the_level_of_the_rules():
    ratio = make_ratio("L3", Fig(D("6.1")))
    assert ratio.level == "high"
    assert "High, not Healthy" in wrong_level("Net leverage of 6.1x is Healthy.", [ratio]) and wrong_level("Net leverage of 6.1x is High.", [ratio]) is None and wrong_level("Healthy sales don't change this.", [ratio]) is None


# ------------------------------------------------------------------ A11: a fact that is called an opinion
@pytest.mark.parametrize("text, claim", [
    ("The company has never defaulted on any loan.", True), ("There are no lawsuits against the company.", True), ("The company is the largest maker of toys in Asia.", True), ("The group acquired two rivals.", True),
    ("The debt is high for a company of this size.", False), ("A weak year could leave too little cash for the loan.", False), ("The guarantor wasn't named.", False), ("No audited accounts were found.", False), ("We think that the owner should sign.", False), ("This supports short-term repayment.", False)])
def test_a_claim_about_the_world_needs_a_source(text, claim):
    assert bare_claim(text) is claim


# ------------------------------------------------------------------ R5, R10: conditions that somebody can meet and check
def test_a_ratio_far_from_its_limit_asks_for_a_plan():
    far, near = make_ratio("L9", Fig(D("0.90"))), make_ratio("L9", Fig(D("0.72")))
    made = _own_checks([far, near], "2027-04-02")
    assert made[far.id].startswith("Get a signed plan by 2027-04-02") and "with dates and amounts" in made[far.id] and made[near.id].startswith("Show ")


def test_each_condition_says_how_who_and_when():
    text = "Show net debt to EBITDA of 3.0x or less in the company's own figures by 2027-04-02. It is 3.4x now"
    check, who = how_to_check(text)
    assert "signed accounts" in check and "borrower" in who and when_due(text) == "Before any payout, by 2 April 2027" and when_due("Get the guarantee signed") == "Before any payout"
    assert is_condition(text) and is_condition("The loan must be shorter than the asset's useful life") and not is_condition("A start-up gets Lend with conditions at best (A3.10)") and not is_condition("Leverage is high")


# ------------------------------------------------------------------ R9: the form
FORM = """Applicant | Green Lantern Trading Limited
Amount requested | HK$2.5 million [test value]
Loan period | 3 years
Interest rate proposed | 6.25% a year, fixed
Loan purpose | ☐ Working capital   ☐ Property   ☒ Other: a second shop [test value]
Source of repayment | Cash from sales (1)
Security offered | None. Unsecured [test value]
Guarantor | Left blank. Personal data
Purpose | Not this one"""


def test_the_form_is_read_by_code():
    assert read_form(FORM) == {"amount": "2500000", "currency": "HKD", "tenor_months": 36, "interest_rate": "0.0625", "purpose": "a second shop", "repayment_source": "Cash from sales", "collateral": "None. Unsecured"}
    assert read_form("Interest rate: HIBOR + 2%") == {} and read_form("Loan period: to be confirmed") == {} and clean_answer("☐ Yes ☐ No") == ""
    assert not is_secured(make_case(intake={"collateral": "None. Unsecured"})) and is_secured(make_case(intake={"collateral": "Factory in Tai Po"}))


def test_what_the_person_typed_counts_before_the_form(store):
    case = store.add_case(make_case(as_of=TODAY, intake={"amount": "1000000", "currency": "USD", "purpose": None, "repayment_source": None, "tenor_months": None, "interest_rate": None, "collateral": None}))
    store.add_document(case.id, title="Application", kind="upload", document_type="loan_application", tier="D", content=b"x", pages=[{"text": FORM}])
    given = form_answers(store.get_case(case.id), store.documents(case.id), store.pages(case.id))
    assert "amount" not in given and "currency" not in given and given["tenor_months"] == 36
    assert Intake(**given).purpose == "a second shop"


# ------------------------------------------------------------------ R7, R8: risks that may not be missing
def written(store, sentences=(), goal="lender", intake=None):
    case = store.add_case(make_case(goal=goal, as_of=TODAY, **({"intake": intake} if intake else {})))
    store.set_questions(case.id, make_questions(goal, status="open"))
    store.set_stage(case.id, "intake") if case.stage == "created" else None
    ctx = make_context(store, case)
    report = store.start_report(case.id)
    store.save_section(case.id, report.id, Section(key="risks_and_changes", sentences=list(sentences) or [Sentence(id=new_id("sent"), text="Prices could fall.", kind="judgement")]))
    return case, ctx, report


def page_of(store, case, text, document_type="annual_report", tier="A"):
    kept = store.add_document(case.id, title="Paper", kind="upload", document_type=document_type, tier=tier, content=text.encode(), pages=[{"text": text}])
    return store.pages(case.id, kept.id)[0].id


def keep(store, case, page, item, quote, **rest):
    return store.add_fact(case.id, question_id=rest.pop("question_id", "LEN-3"), company=case.company.legal_name, scope="group", item=item, page_id=page, quote=quote, saved_by="financial", **rest)


def test_a_large_debt_during_our_loan_is_a_main_risk(store):
    case, ctx, _ = written(store, intake={"amount": "1000000", "currency": "HKD", "tenor_months": 36, "purpose": "Stock"})
    page = page_of(store, case, "Due in 2028: 2,600. Due in 2029: 50. Due in 2035: 3,000. Total debt 5,700.")
    due = lambda year, value: keep(store, case, page, "debt_due_by_year", "Due in", value=value, scale="million", currency="USD", unit="currency", period_end=date(year, 3, 31))  # noqa: E731
    large, *_ = due(2028, "2600"), due(2029, "50"), due(2035, "3000"), keep(store, case, page, "total_debt_reported", "Total debt", value="5700", scale="million", currency="USD", unit="currency", period_end=date(2026, 9, 30))
    assert [one.id for one in large_debts(store.facts(case.id), case.company.legal_name, TODAY, 36)] == [large.id]
    rows = missing_risks(ctx)
    assert len(rows) == 1 and rows[0].fact_ids == [large.id] and "2,600" in rows[0].text and "during our loan" in rows[0].text


def test_a_serious_event_without_a_code_is_a_main_risk(store):
    case, ctx, report = written(store)
    page = page_of(store, case, "A phone company banned it.", "news", "C")
    bad = keep(store, case, page, "customer_ban", "banned it", question_id="COM-4", text_value="A large phone company banned the supplier from its tenders until August 2028", period_end=date(2026, 8, 1))
    keep(store, case, page, "policy", "banned it", question_id="COM-4", text_value="The company has never been banned by any customer")
    keep(store, case, page, "old", "banned it", question_id="COM-4", text_value="A city banned one product", period_end=date(2019, 8, 1))
    rows = missing_risks(ctx)
    assert [row.fact_ids for row in rows] == [[bad.id]]
    store.save_section(case.id, report.id, Section(key="risks_and_changes", sentences=rows))
    assert missing_risks(ctx) == []  # Said once


def test_a_high_finding_is_a_main_risk(store):
    case, ctx, _ = written(store)
    ratio = make_ratio("L3", Fig(D("6.1")))
    store.save_results(case.id, [ratio], [make_finding("ratio", ratio.id, "L3", "debt_load", "high", "Net leverage of 6.1x")])
    rows = missing_risks(ctx)
    assert len(rows) == 1 and rows[0].ratio_ids == [ratio.id] and "High under our rules" in rows[0].text


# ------------------------------------------------------------------ A12, A13
def test_a_badly_written_risk_is_replaced_by_its_own_fact(store):
    case, ctx, _ = written(store)
    page = page_of(store, case, "The largest customer made 41% of sales in 2025.")
    kept = keep(store, case, page, "largest_customer", "made 41% of sales", question_id="COM-3", text_value="The largest customer made 41% of sales in 2025")
    weak = Sentence(id=new_id("sent"), text="The largest customer made 41% of sales and is about to leave.", kind="fact", fact_ids=[kept.id], cells={"Likelihood": "High", "Impact": "Sales fall by 41%", "When": "2027"}, citation_result="partly_supported", citation_reason="Nothing about leaving")
    store.save_section(case.id, store.report(case.id).id, Section(key="risks_and_changes", sentences=[weak]))
    assert leave_out_unsupported(ctx) == 1
    row, = store.report(case.id).sections[0].sentences
    assert row.text == "The largest customer made 41% of sales in 2025." and row.cells["Likelihood"] == "High" and row.cells["Impact"] == "–" and not is_weak(row)


def test_two_statements_that_cant_both_be_true(store, monkeypatch):
    opinion, line = Sentence(id=new_id("sent"), text="No single customer matters much.", kind="judgement"), by_code("The largest customer made 41% of sales.")
    case, ctx, report = written(store, [opinion, Sentence(id=new_id("sent"), text="Sales depend on one buyer.", kind="judgement"), line])
    monkeypatch.setattr(ctx.services.models, "structured", lambda *_, **__: Contradictions(pairs=[Pair(first=1, second=3, why="One buyer is 41%"), Pair(first=9, second=1, why="No such number"), Pair(first=2, second=2, why="Itself")]), raising=False)
    (weaker, reason), = contradictions(ctx)
    assert weaker.id == opinion.id and "41% of sales" in reason
    assert [sentence.id for sentence in run_verification(ctx)] == [opinion.id]
    leave_out_unsupported(ctx)
    assert opinion.id not in {sentence.id for section in store.report(case.id).sections for sentence in section.sentences}


def test_nothing_is_rebuilt_without_a_record():
    assert rebuilt(Sentence(id=new_id("sent"), text="All is well.", kind="judgement"), {}, {}, {}) is None


def test_an_opinion_with_a_wrong_figure_is_refused(store, monkeypatch):
    case, ctx, report = written(store)
    monkeypatch.setattr(ctx.services.models, "structured", lambda *_, **__: Contradictions(), raising=False)
    page = page_of(store, case, "Cash 500 million")
    cash = keep(store, case, page, "cash_unrestricted", "Cash 500 million", value="500", scale="million", currency="HKD", unit="currency", period_end=date(2026, 6, 30))
    wrong, right = (Sentence(id=new_id("sent"), text=f"Cash of HK${value} million looks thin.", kind="judgement", fact_ids=[cash.id]) for value in ("900.0", "500.0"))
    store.save_section(case.id, report.id, Section(key="risks_and_changes", sentences=[wrong, right]))
    assert [sentence.id for sentence in run_verification(ctx)] == [wrong.id]




# ------------------------------------------------------------------ the prompts name only what exists
def test_the_prompts_name_only_figures_tools_and_codes_that_exist():
    import re

    from app.agents.common import PROMPTS, prompt
    from app.settings import event_rules, figure_names
    from app.tools import AGENT_TOOLS

    agents = {"researcher_financial": "financial", "researcher_goal": "goal", "researcher_legal": "legal", "researcher_business": "business", "report_writer": "writer"}
    calls = {name for tools in AGENT_TOOLS.values() for name in tools}
    for path in PROMPTS.glob("*.md"):
        if path.stem == "chat":
            continue
        text = prompt(path.stem)
        mine = set(AGENT_TOOLS[agents.get(path.stem, path.stem)])
        assert {name for name in re.findall(r"`(\w+)[`(]", text) if name in calls} <= mine, path.name
        if path.stem.startswith("researcher"):
            named = {name for name in re.findall(r"`([a-z]\w*_\w+)`", text)}
            known = set(figure_names()) | set(event_rules()) | calls | {"your_questions", "figure_names", "stored_documents", "other_facts_saved", "warning_event_codes", "claims_to_test", "loan_requested", "legal_name", "as_of_date", "borrower_type", "company_type", "intake_answers", "page_id", "event_rule", "text_value", "period_end", "annual_report"}
            assert named <= known, (path.name, named - known)


def test_progress_names_what_is_missing_and_what_doesnt_agree(store):
    from app.tools.base import call_tool

    case, ctx, _ = written(store)
    page = page_of(store, case, "Total assets 900")
    one = keep(store, case, page, "total_assets", "Total assets 900", value="900", scale="million", currency="HKD", unit="currency", period_end=date(2026, 6, 30))
    store.judge_fact(case.id, one.id, "disagrees", "Assets aren't debt and equity together")
    rows = call_tool(ctx, "supervisor", "get_progress", {})["questions"]
    assert any("total_assets" in row.get("figures_that_dont_agree", []) for row in rows) and any("revenue" in row.get("figures_not_found", []) for row in rows)
