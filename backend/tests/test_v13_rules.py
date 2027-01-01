"""Rule version 13: changes 141 to 147 of the finance reference (C1)."""
from datetime import date
from decimal import Decimal

import pytest

from app.agents.crucial import NOTHING, accounts_currency, needs, share_count
from app.rules.engine import Evidence, run_rules
from app.rules.equity import Method, Valuation, yearly_tables
from app.rules.figures import Fig, Figures
from app.rules.lender import same_debt_parts
from app.schemas import Company, Intake

from .builders import document, fact
from .conftest import make_case, make_questions, register
from .test_fix_list import ANNUAL, put
from .test_m4_api import make_client, new_case, until

YEAR, BEFORE = date(2025, 12, 31), date(2024, 12, 31)


# ------------------------------------------------------------------ 141
def test_new_bonds_are_a_real_rise_in_debt():
    """Both years from one balance sheet: the year without bonds shows a dash, so its debt is whole."""
    none = Figures.of({"short_term_borrowings": "50", "short_term_debt": "50", "long_term_borrowings": "100", "long_term_debt": "100"})
    bonds = Figures.of({"short_term_borrowings": "50", "short_term_debt": "50", "long_term_borrowings": "100", "long_term_debt": "600"})
    assert same_debt_parts(bonds, none)
    assert not same_debt_parts(bonds, Figures.of({"short_term_borrowings": "50", "long_term_borrowings": "100"}))  # The bonds of that year weren't looked for


# ------------------------------------------------------------------ 142
FLOWS = {"revenue": "1000", "operating_profit": "200", "interest_expense": "20", "net_profit": "120", "income_tax_expense": "30", "operating_cash_flow": "150", "capital_spending": "40", "depreciation_amortisation": "50"}
SHEET = {"cash_unrestricted": "300", "short_term_debt": "100", "long_term_debt": "400", "total_equity": "1000", "total_assets": "2000", "total_liabilities": "1000"}


def evidence(goal="lender", *, nine=(), newer=None, half=True, cash="150"):
    case = make_case(goal)
    made = [fact(item, value, case=case, end=end, currency="HKD") for end in (YEAR, BEFORE) for item, value in {**FLOWS, **SHEET}.items()]
    if half:
        for year in (2026, 2025):
            made += [fact(item, str(Decimal(value) * (Decimal("0.6") if year == 2026 else Decimal("0.5"))), case=case, start=date(year, 1, 1), end=date(year, 6, 30), currency="HKD") for item, value in FLOWS.items()]
        made += [fact(item, value, case=case, end=date(2026, 6, 30), currency="HKD") for item, value in SHEET.items()]
    made += [fact(item, "700", case=case, start=date(2026, 1, 1), end=date(2026, 9, 30), currency="HKD") for item in nine]
    made += [fact(item, value, case=case, end=date(2026, 9, 30), currency="HKD") for item, value in (newer or {}).items()]
    return Evidence(case, [one.model_copy(update={"id": f"fact_{number}"}) for number, one in enumerate(made)], {"page_A": document()}, make_questions(goal))


def test_an_incomplete_nine_months_falls_back_to_the_half_year():
    results = run_rules(evidence(nine=("revenue",)))
    assert results.ratio("L2").period == "last 12 months to 2026-06-30"
    assert "Interim figures to 2026-09-30 are incomplete (revenue is missing), so the last 12 months to 2026-06-30 are used" in results.assumptions


def test_complete_nine_months_are_used_instead_of_the_half_year():
    whole = evidence()
    nine = [fact(item, str(Decimal(value) * (Decimal("0.9") if year == 2026 else Decimal("0.75"))), case=whole.case, start=date(year, 1, 1), end=date(year, 9, 30), currency="HKD") for year in (2026, 2025) for item, value in FLOWS.items()]
    nine += [fact(item, value, case=whole.case, end=date(2026, 9, 30), currency="HKD") for item, value in SHEET.items()]
    both = Evidence(whole.case, whole.facts + [one.model_copy(update={"id": f"fact_n{number}"}) for number, one in enumerate(nine)], whole.documents, whole.questions)
    results = run_rules(both)
    assert results.ratio("L2").period == "last 12 months to 2026-09-30" and not any("incomplete" in text for text in results.assumptions)
    assert results.ratio("L2").display == "10.00x"  # Both parts grew by the same share
    no_sheet = Evidence(whole.case, [one for one in both.facts if not (one.item == "total_equity" and one.period_end == date(2026, 9, 30))], whole.documents, whole.questions)
    left = run_rules(no_sheet)  # Complete results, but no complete balance sheet
    assert left.ratio("L2").period == "last 12 months to 2026-06-30" and "The balance sheet of 2026-09-30 is incomplete (total_equity), so the last 12 months to 2026-06-30 are used" in left.assumptions


def test_two_incomplete_part_years_are_both_named():
    whole = evidence(nine=("revenue",))
    cut = Evidence(whole.case, [one for one in whole.facts if not (one.item == "operating_cash_flow" and one.period_end == date(2026, 6, 30))], whole.documents, whole.questions)
    results = run_rules(cut)
    assert results.ratio("L2").period == "year to 2025-12-31" and sum("so the last full year is used" in text for text in results.assumptions) == 2


def test_without_any_complete_part_year_the_full_year_is_used():
    results = run_rules(evidence(half=False, nine=("revenue",)))
    assert results.ratio("L2").period == "year to 2025-12-31" and any("2026-09-30 are incomplete" in text for text in results.assumptions)


def test_a_newer_balance_sheet_is_shown_beside_the_main_result():
    results = run_rules(evidence(newer={**SHEET, "long_term_debt": "900", "cash_unrestricted": "0", "total_liabilities": "1400"}))
    assert results.ratio("L8").display == "20.0%" and results.ratio("L8").sets_level
    beside = results.ratio("L8", variant="at 2026-09-30")
    assert beside.display == "100.0%" and beside.level is None and not beside.sets_level and results.ratio("L9", variant="at 2026-09-30").display == "70.0%"
    assert not any(finding.source_id == beside.id for finding in results.findings)


def test_a_new_negative_free_cash_flow_is_listed_and_changes_nothing():
    with_it = evidence()
    worse = with_it.facts + [fact("free_cash_flow", "-69", case=with_it.case, start=date(2026, 7, 1), end=date(2026, 9, 30), currency="HKD").model_copy(update={"id": "fact_fcf"})]
    before, after = run_rules(with_it), run_rules(Evidence(with_it.case, worse, with_it.documents, with_it.questions))
    listed = next(finding for finding in after.findings if finding.code == "newest-free-cash-flow")
    assert listed.severity == "low" and not listed.counts and "-HKD 69.0 million" in listed.summary
    assert after.allowed.verdict == before.allowed.verdict


# ------------------------------------------------------------------ 147
def valued(price, *methods):
    return Valuation(price=Fig(Decimal(price)), methods=list(methods))


def dcf(bear, base, bull):
    return Method("Discounted cash flow", Decimal(base), (), (), {"bear": Decimal(bear), "base": Decimal(base), "bull": Decimal(bull)})


def test_the_example_of_the_finance_reference():
    [table] = yearly_tables(valued("10", dcf("10.20", "12.60", "15.00")), Intake(), Decimal("0.09"), suspended=False)
    rows = {row["case"]: row for row in table["rows"]}
    assert [round(float(rows[name]["yearly_return"]) * 100, 1) for name in ("bear", "base", "bull")] == [9.6, 17.6, 24.7]
    assert [rows[name]["worth_more"] for name in ("bear", "base", "bull")] == ["Too close to call", "Yes", "Yes"]
    assert rows["bear"]["years"] == ["10.96", "12.02", "13.18"] and rows["base"]["years"] == ["11.76", "13.84", "16.28"] and rows["bull"]["years"] == ["12.47", "15.55", "19.38"]


def test_when_there_is_no_table():
    one = valued("10", dcf("10", "12", "14"))
    assert yearly_tables(valued("10"), Intake(), Decimal("0.09"), suspended=False) == [] and yearly_tables(one, Intake(), Decimal("0.09"), suspended=True) == []
    assert yearly_tables(one, Intake(public_offer=True), Decimal("0.09"), suspended=False) == [] and yearly_tables(Valuation(methods=one.methods), Intake(), Decimal("0.09"), suspended=False) == []


def test_methods_that_disagree_each_get_a_table():
    peers = Method("Peer multiples", Decimal("8"), (), (), {})
    tables = yearly_tables(valued("10", dcf("10", "12", "14"), peers), Intake(), Decimal("0.09"), suspended=False)
    assert [table["method"] for table in tables] == ["Discounted cash flow", "Peer multiples"] and tables[1]["rows"][0]["worth_more"] == "No"


# ------------------------------------------------------------------ 144
def asked(store, case):
    return [need.key for need in needs(store, case)]


def private(store, goal="lender", **intake):
    return store.add_case(make_case(goal=goal, company=Company(legal_name="Good Company Limited", place_of_registration="Hong Kong"), intake=Intake(**intake)))


def test_what_a_small_borrower_is_asked_for(store):
    case = private(store)
    assert asked(store, case) == ["accounts", "existing_debts"]  # Nobody asked for a loan, so its amount isn't asked for
    put(store, case, ANNUAL, "audited_accounts")
    store.update_case(case.id, assumptions=[NOTHING["existing_debts"]])
    assert asked(store, store.get_case(case.id)) == []
    half = private(store, amount="5000000")
    need = next(need for need in needs(store, half) if need.key == "loan_details")
    assert need.title == "The loan's purpose" and "loan_details" not in asked(store, private(store, amount="5000000", purpose="Stock"))


def test_what_a_start_up_is_asked_for(store):
    case = private(store, goal="startup")
    assert asked(store, case) == ["cash_and_spending", "signed_revenue", "round_terms"]
    put(store, case, ANNUAL, "bank_statements")
    assert asked(store, case) == ["round_terms"] and asked(store, private(store, goal="startup", proposed_amount="1000000")) == ["cash_and_spending", "signed_revenue"]


def test_answers_on_the_plan_page(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, intake={"amount": "5000000", "currency": "HKD"})
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        keys = lambda: [need["key"] for need in client.get(f"/api/cases/{case_id}/needs", headers=alice).json()]  # noqa: E731
        edit = lambda **body: client.put(f"/api/cases/{case_id}/plan", json=body, headers=alice)  # noqa: E731
        assert keys() == ["loan_details"] and edit(loan={"amount": "0"}).status_code == 422
        answer = edit(loan={"purpose": "Refurbish the hotel"})
        assert answer.status_code == 200 and keys() == [] and not any("purpose isn't known" in text for text in answer.json()["assumptions"])
        assert NOTHING["existing_debts"] in edit(nothing="existing_debts").json()["assumptions"]


@pytest.mark.parametrize("day", ["2026-12-29"])
def test_the_value_of_the_whole_company_stands_beside_the_price(day):
    from app.agents.selecting import price_lines

    case = make_case(goal="equity", intake=Intake(share_price="350.60", share_price_currency="HKD", share_price_date=date.fromisoformat(day)))
    count = fact("shares_outstanding", "9092234841", case=case, scale="one", currency=None).model_copy(update={"unit": "shares"})
    assert price_lines(case, [count], {"page_A": document()})[1] == "At this price the whole company is worth about HKD 3,187.7 billion. If that looks wrong, check the price for a typing mistake."


# ------------------------------------------------------------------ 143 and the rest of A1.4
def listed(store, kind="ordinary", **intake):
    return store.add_case(make_case(goal="equity", company_type=kind, company=Company(legal_name="Good Company Limited", stock_code="0999.HK", listed_on_hkex=True), intake=Intake(share_price="10", share_price_currency="HKD", share_price_date=date(2026, 12, 29), **intake)))


@pytest.mark.parametrize("words", ["At 30 June 2026 there were 9,092,234,841 shares in issue.", "Total number of issued shares of the Company as at 30 June 2026: 9,092,234,841", "on the number of total issued Shares as at 30 June 2026, being 9,092,234,841 Shares.\nGrants cover 51,664,046 issued shares and 51,664,046 issued shares", "Ordinary shares, issued and fully paid:\nAt beginning of period 9,120,235,999 9,224,914,953\nShares allotted 22,409,942 26,805,669\nAt end of period 9,092,234,841 9,165,513,622"])
def test_the_number_of_shares_is_read_from_the_newest_report(store, words):
    case = listed(store)
    put(store, case, [*ANNUAL, "There were 8,000,000,000 shares in issue."], "annual_report")
    put(store, case, ["Good Company Limited\n2026 INTERIM REPORT", words], "interim_results")
    found = share_count(store, case)
    assert found.count == "9092234841" and found.source.endswith("page 2")
    assert share_count(store, listed(store)) is None  # No report, no guess


def test_a_rate_is_asked_for_only_if_code_cannot_get_it(store):
    page = "CONSOLIDATED INCOME STATEMENT\nFor the year ended 31 December 2025\n{} million\nRevenue 100 90"
    assert accounts_currency({"d": [page.format("RMB")]}) == "RMB" and accounts_currency({"d": ["Nothing"]}) is None
    for money, asked_for in (("RMB", False), ("HK$", False), ("US$", False), ("KZT", True)):
        case = listed(store)
        put(store, case, [*ANNUAL, page.format(money)], "annual_report")
        assert ("exchange_rate" in asked(store, case)) is asked_for, money
    store.update_case(case.id, intake=case.intake.model_copy(update={"fx_to_reporting_currency": "60"}))
    assert "exchange_rate" not in asked(store, store.get_case(case.id))


def test_a_bank_is_asked_for_its_capital_figures(store):
    bank = listed(store, kind="bank")
    put(store, bank, ANNUAL, "annual_report")
    assert "capital_figures" in asked(store, bank)
    put(store, bank, ["Good Company Limited\n2026 INTERIM REPORT", "The CET1 ratio was 17.2%"], "interim_results")
    assert "capital_figures" not in asked(store, bank)


def test_one_year_of_accounts_is_enough_for_a_small_borrower(store):
    """Change 145: two earlier years are asked for if they exist, and having fewer is never held against the borrower."""
    case = private(store)
    assert "two years before as well, if they exist" in next(need for need in needs(store, case) if need.key == "accounts").why
    put(store, case, ANNUAL, "audited_accounts")
    assert "accounts" not in asked(store, case)
    full = evidence()
    one_year = Evidence(full.case, [one for one in full.facts if one.period_end != BEFORE], full.documents, full.questions)
    assert run_rules(one_year).allowed.verdict == run_rules(full).allowed.verdict


def test_a_note_about_left_out_figures_belongs_to_one_calculation(store):
    """After an update that brings the missing figure, the old note is gone."""
    from app.agents.deciding import run_calculation
    from app.rules.figures import LEFT_OUT

    from .fakes import make_context

    case = listed(store)
    old = "Interim figures to 2026-09-30 are incomplete (revenue is missing), so the last 12 months to 2026-06-30 are used"
    store.set_questions(case.id, make_questions("equity"))
    store.update_case(case.id, assumptions=[old, "The balance sheet of 2026-06-30 is incomplete (total_equity), so the last full year is used", "No peers were named."])
    assert LEFT_OUT.search(old)
    ctx = make_context(store, case)
    ctx.run_id = "run"
    run_calculation(ctx)
    assert not any(LEFT_OUT.search(text) for text in store.get_case(case.id).assumptions) and "No peers were named." in store.get_case(case.id).assumptions
