"""The analysis fixes of the overnight plan (A6 to A33). Every company here is invented."""
from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest

from app.agents.checking import EventCheck, ask_for_market_proof, deck_against_accounts, log_deck_differences, name_warnings, unnamed_warnings
from app.agents.crucial import all_classes
from app.agents.models import ModelFailed
from app.rules.engine import Evidence, is_secured, run_rules
from app.rules.figures import Fig, Figures, History
from app.rules.findings import make_finding
from app.rules.lender import clean_base
from app.rules.loans import repayment_plans
from app.rules.startup import round_terms
from app.rules.verdict import VerdictInputs, apply_judgements, check_decision, same_risk
from app.schemas import Claim, Decision, Intake, Judgement
from app.tools.base import ToolProblem, call_tool
from app.tools.records import evidence_status, main_facts_missing

from .builders import document, fact
from .conftest import make_case, make_questions
from .fakes import make_context

TODAY, YEAR = date(2027, 1, 2), (date(2025, 1, 1), date(2025, 12, 31))


def started(store, text: str, goal="startup", kind="upload", document_type="audited_accounts", tier="A", **rest):
    case = store.add_case(make_case(goal=goal, as_of=TODAY, **rest))
    store.set_questions(case.id, make_questions(goal, status="open"))
    return case, make_context(store, case), add(store, case, text, kind, document_type, tier)


def add(store, case, text, kind="upload", document_type="audited_accounts", tier="A", publisher=None) -> str:
    kept = store.add_document(case.id, title="Paper", kind=kind, document_type=document_type, tier=tier, content=text.encode(), pages=[{"text": text}], publisher=publisher)
    return store.pages(case.id, kept.id)[0].id


def save(ctx, page, item, value, quote, question="STA-2", **rest):
    return call_tool(ctx, "goal", "save_fact", {"question_id": question, "item": item, "value": value, "quote": quote, "page_id": page, "scale": "one", **rest})


# ------------------------------------------------------------------ A6, A28: a serious event that no agent named
@pytest.mark.parametrize("goal, words, code", [
    ("lender", "The borrower failed to pay the instalment due on its bank loan in March 2026.", "A3.6-5"),
    ("lender", "Two bank loans of HK$40 million were overdue at the year end.", "A3.6-5"),
    ("lender", "該公司的銀行借款於二零二五年十二月三十一日已逾期。", "A3.6-5"),
    ("lender", "During the year the Group breached a financial covenant of its syndicated loan.", "A3.6-1"),
    ("startup", "The core patent is registered in the name of the founder, Dr Lee.", "ip_not_assigned"),
    ("startup", "The source code has not yet been assigned to the company.", "ip_not_assigned"),
    ("startup", "The founder leases the laboratory to the company for HK$90,000 a month.", "founder_deal")])
def test_an_unnamed_event_is_found(store, goal, words, code):
    _, ctx, _ = started(store, f"Notes to the accounts. {words} The next note follows.", goal)
    assert [one[0] for one in unnamed_warnings(ctx)] == [code]


@pytest.mark.parametrize("words", ["The Group has not defaulted on any loan payment during the year.", "If the company fails to pay interest, the bank may demand repayment.", "There was no breach of any loan covenant.", "Events of default include failure to pay any loan instalment.", "Customers who default on payment are followed up as overdue trade receivables."])
def test_a_risk_or_a_denial_isnt_an_event(store, words):
    _, ctx, _ = started(store, words, "lender")
    assert unnamed_warnings(ctx) == []


def test_a_model_judges_the_passage_and_silence_stays_open(store, monkeypatch):
    words = "The borrower failed to pay the instalment due on its bank loan in March 2026."
    for answer, events, gaps in ((EventCheck(happened=True, about_this_company=True, reason="One instalment was missed"), 1, 0), (EventCheck(happened=False, about_this_company=True, reason="Only a risk"), 0, 0), (None, 0, 1)):
        case, ctx, _ = started(store, words, "lender")

        def structured(*_, **__):
            if answer is None:
                raise ModelFailed("no answer")
            return answer
        monkeypatch.setattr(ctx.services.models, "structured", structured, raising=False)
        name_warnings(ctx)
        name_warnings(ctx)  # Asked once only
        assert (len([one for one in store.facts(case.id) if one.event_rule == "A3.6-5"]), len(store.gaps(case.id))) == (events, gaps)


# ------------------------------------------------------------------ A9: one High risk, and a fact about that risk
def judged(*lowered: tuple[str, str]):
    findings = [make_finding("ratio", "r1", "L3", "debt_load", "high", "Net leverage of 6.0x"), make_finding("ratio", "r2", "E4", "dividends", "high", "Dividend cover of 0.5x")]
    case = make_case()
    facts = {"f_debt": fact("long_term_debt", "5", case=case, id="f_debt"), "f_paid": fact("dividend_per_share", "1", case=case, id="f_paid", unit="per_share")}
    cited = dict(lowered)
    judgements = [Judgement(finding_id=one.id, answer="lower" if one.code in cited else "keep", reason="because of this", source_fact_ids=[cited[one.code]] if one.code in cited else []) for one in findings]
    decision = Decision(id="d", run_number=1, judgements=judgements, verdict="dont_invest" if False else "no_lend", reasons_for=[], reasons_against=[], would_change_verdict=[])
    return check_decision(decision, findings, VerdictInputs(goal="lender"), facts)[0], apply_judgements(findings, judgements), findings, facts


def test_only_one_high_risk_is_lowered_and_only_by_its_own_fact():
    assert not any("lowered" in problem for problem in judged(("L3", "f_debt"))[0])
    assert any("something else" in problem for problem in judged(("L3", "f_paid"))[0])
    problems, after, *_ = judged(("L3", "f_debt"), ("E4", "f_paid"))
    assert any("Only one High finding" in problem for problem in problems) and [one.severity_after for one in after] == ["high", "high"]
    event = make_finding("event", "f9", "investigation", "recent_events", "high", "Open regulator investigation into the company (confirmed by an official source)")
    case = make_case()
    assert same_risk(event, [fact("note", None, case=case, text_value="The regulator closed its investigation")]) and not same_risk(event, [fact("revenue", "5", case=case)])


# ------------------------------------------------------------------ A7: Verified needs the main figures
def test_one_small_official_fact_doesnt_verify_a_question(store):
    case, ctx, page = started(store, "The interest rate risk is managed centrally. Finance costs 12", "lender")
    assert "fact_id" in call_tool(ctx, "financial", "save_fact", dict(question_id="LEN-2", item="interest_expense", value="12", currency="HKD", scale="million", period_start="2025-01-01", period_end="2025-12-31", page_id=page, quote="Finance costs 12"))
    assert not evidence_status(ctx, "LEN-2")[0] and "operating_cash_flow" in main_facts_missing(ctx, "LEN-2")
    assert main_facts_missing(ctx, "LEN-5") == []


# ------------------------------------------------------------------ A16: "None" is no security
def test_none_isnt_security():
    secured = lambda words: is_secured(make_case(intake=Intake(collateral=words)))  # noqa: E731
    assert not any(secured(words) for words in (None, "", "None", "none offered", "No security", "No collateral", "unsecured", "N/A", "Nil.", "無"))
    assert secured("First charge on a factory in Kwun Tong") and secured("Nonsuch House, first mortgage")


# ------------------------------------------------------------------ A17: a repayment during our loan
def test_a_large_repayment_needs_a_plan_six_months_before():
    figures = Figures.of({"operating_profit": "100", "depreciation_amortisation": "0", "cash_unrestricted": "20", "short_term_debt": "10", "long_term_debt": "500"}, currency="HKD")
    base = clean_base(figures, None)
    asked = repayment_plans(base, Fig(D(100)), D(20), {3: Fig(D(450))}, date(2025, 12, 31), 3, "HKD")
    assert len(asked) == 1 and "due in year 3, by 2027-06-28" in asked[0]
    assert repayment_plans(base, Fig(D(900)), D(20), {3: Fig(D(450))}, date(2025, 12, 31), 3, "HKD") == []
    assert "full repayment list" in repayment_plans(base, Fig(D(100)), D(20), {}, date(2025, 12, 31), 3, "HKD")[0]


# ------------------------------------------------------------------ A20, A21: how many shares
def test_every_class_of_share_counts(store):
    assert all_classes(["The issued shares comprised 800,000,000 A shares and 200,000,000 H shares."]) == 1_000_000_000
    assert all_classes(["200,000,000 H shares", "800,000,000 A shares"]) is None and all_classes(["200,000,000 H shares"]) is None
    _, ctx, page = started(store, "200,000,000 H shares in issue\n800,000,000 A shares in issue", "equity", kind="filing", document_type="annual_report")
    give = lambda **rest: call_tool(ctx, "goal", "save_fact", dict(question_id="EQ-3", item="shares_outstanding", page_id=page, period_end="2025-12-31", **rest))  # noqa: E731
    assert "one class" in give(value="200000000", quote="200,000,000 H shares in issue")["error"]
    assert "fact_id" in give(value=None, quote="200,000,000 H shares in issue", parts=[{"label": "H shares", "value": "200000000", "quote": "200,000,000 H shares in issue", "page_id": page}, {"label": "A shares", "value": "800000000", "quote": "800,000,000 A shares in issue", "page_id": page}])


def test_the_newest_share_count_sets_the_value_per_share():
    case = make_case(goal="equity", as_of=TODAY, intake=Intake(share_price="10", share_price_currency="RMB", share_price_date=TODAY))
    facts = [fact("net_profit", "50", case=case), fact("shares_outstanding", "100", case=case), fact("shares_diluted", "105", case=case), fact("shares_outstanding", "150", case=case, page="page_N", end=date(2026, 9, 30))]
    history = run_rules(Evidence(case, facts, {"page_A": document(published=date(2026, 3, 1)), "page_N": document("B", "company_announcement", date(2026, 10, 2))}, make_questions("equity"))).history
    assert history.current.values["shares_now"].value == 150 and history.current.get("shares_diluted").value == 155 and history.current.get("shares_outstanding").value == 100
    assert any("150 shares at 2026-09-30" in note for note in history.notes)


# ------------------------------------------------------------------ A22: similar companies
@pytest.mark.parametrize("end, explained, used", [(date(2026, 11, 30), True, True), (date(2019, 12, 31), True, False), (date(2026, 11, 30), False, False)])
def test_a_similar_company_needs_a_reason_and_a_new_multiple(end, explained, used):
    case = make_case(goal="equity", as_of=TODAY)
    facts = [fact("net_profit", "50", case=case), fact("peer_pe", "10", case=case, company="Peer One", end=end)]
    facts += [fact("peer_business", None, case=case, company="Peer One", text_value="Runs the same kind of shops in Hong Kong")] if explained else []
    history = run_rules(Evidence(case, facts, {"page_A": document(published=date(2026, 12, 1))}, make_questions("equity"))).history
    assert bool(history.peers) is used and (used or any("Not used" in note for note in history.notes))


# ------------------------------------------------------------------ A23, A25, A31: the number has to be what its name says
@pytest.mark.parametrize("item, value, quote, saved", [
    ("short_term_debt", "900", "Customer deposits 900", False), ("short_term_debt", "900", "Bank loans and other borrowings 900", True),
    ("revenue", "500", "Letters of intent worth 500", False), ("revenue", "500", "Platform sales (GMV) 500", False), ("revenue", "500", "Revenue from pilot programmes 500", False), ("revenue", "500", "Revenue 500", True),
    ("paying_customers", "800", "800 registered users on the free plan", False), ("paying_customers", "800", "800 trial users", False), ("paying_customers", "800", "800 paying customers", True), ("new_customers", "60", "60 new sign-ups in the quarter", False)])
def test_a_number_is_what_its_name_says(store, item, value, quote, saved):
    _, ctx, page = started(store, quote)
    period = {} if item.endswith("customers") else {"currency": "HKD", "period_start": None if "debt" in item else "2025-01-01", "period_end": "2025-12-31"}
    assert ("fact_id" in save(ctx, page, item, value, quote, **period)) is saved


# ------------------------------------------------------------------ A26, A27: claims and the price of a round
def test_an_unproven_key_claim_gives_conditions_at_best():
    def verdict(label, key=True):
        case = make_case(goal="startup", as_of=TODAY)
        facts = [fact(item, value, case=case, currency="USD") for item, value in {"cash_balance": "60", "revenue": "100", "cost_of_sales": "20"}.items()] + [fact("monthly_net_burn", "1", case=case, currency="USD")]
        claims = [Claim(id="c1", question_id="STA-1", text="The product is used by three hospitals", page_id="page_A", quote="three hospitals", label=label, key=key)]
        return run_rules(Evidence(case, facts, {"page_A": document()}, make_questions("startup"), claims=claims)).allowed
    assert verdict("proven").verdict == "invest" == verdict("unproven", key=False).verdict
    assert verdict("unproven").verdict == "invest_with_conditions" and any("three hospitals" in text for text in verdict("unproven").conditions)


def test_the_price_of_a_round_is_shown_against_sales():
    def multiple(sales):
        figures = Figures.of({"pre_money_valuation": "10000", "new_investment": "1000", **({"revenue": sales} if sales else {})}, currency="USD")
        return next((one for one in round_terms(figures, Intake(), History(figures)) if one.code == "VALUE_TO_SALES"), None)
    assert multiple("1").display == "10,000.00x" and multiple("2000").display == "5.00x" and multiple(None) is None
    assert multiple("0").result == "not_meaningful"


# ------------------------------------------------------------------ A29: who proves a claim
def test_a_company_cant_prove_its_own_claim(store):
    case, ctx, page = started(store, "We have 40 hospitals as customers", document_type="pitch_deck", tier="D")
    claim = call_tool(ctx, "goal", "save_claim", dict(question_id="STA-1", text="The company has 40 hospitals as customers", page_id=page, quote="We have 40 hospitals as customers"))["claim_id"]
    ids = {}
    for name, words, kind, tier in (("press", "The company now serves 40 hospitals as customers", "company_announcement", "B"), ("other", "Registered capital is HK$1 million", "registry_record", "A"), ("news", "Forty of the city's clinics, and 40 hospitals, are customers of the firm", "news", "C")):
        ids[name] = call_tool(ctx, "legal", "save_fact", dict(question_id="STA-1", item="customer_note", text_value=words, page_id=add(store, case, words, "web_extract", kind, tier), quote=words))["fact_id"]
    prove = lambda name: call_tool(ctx, "legal", "label_claim", dict(claim_id=claim, label="proven", evidence_fact_ids=[ids[name]], reason="The source shows it"))  # noqa: E731
    assert "own press release" in prove("press")["error"] and "something else" in prove("other")["error"] and prove("news")["label"] == "proven"


# ------------------------------------------------------------------ A30, A33: what only the deck says
def test_a_market_size_from_the_deck_is_asked_about(store):
    case, ctx, page = started(store, "The total addressable market is US$9 billion", document_type="pitch_deck", tier="D")
    store.add_claim(case.id, question_id="STA-4", text="The total addressable market is US$9 billion", page_id=page, quote="US$9 billion", key=False, label="untested", evidence_fact_ids=[], reason=None)
    ask_for_market_proof(ctx)
    ask_for_market_proof(ctx)
    assert [gap.item for gap in store.gaps(case.id)] == ["Source and method of the market size"]


@pytest.mark.parametrize("words, differs", [("Sales were US$12 million in 2025", True), ("ARR of $12m in 2025", True), ("Sales were US$8.1 million in 2025", False), ("Sales will be US$30 million in 2025 on our forecast", False), ("Sales were US$12 million in 2024", False)])
def test_the_deck_is_compared_with_the_accounts(store, words, differs):
    case, ctx, page = started(store, "Revenue 8,000")
    assert "fact_id" in call_tool(ctx, "goal", "save_fact", dict(question_id="STA-2", item="revenue", value="8000", currency="USD", scale="thousand", period_start="2025-01-01", period_end="2025-12-31", page_id=page, quote="Revenue 8,000"))
    store.add_claim(case.id, question_id="STA-2", text=words, page_id=add(store, case, words, document_type="pitch_deck", tier="D"), quote=words, key=True, label="untested", evidence_fact_ids=[], reason=None)
    assert bool(deck_against_accounts(ctx)) is differs
    log_deck_differences(ctx)
    log_deck_differences(ctx)
    assert len(store.conflicts(case.id)) == int(differs)
