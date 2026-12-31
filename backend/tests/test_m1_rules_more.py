"""The other real cases in the Finance Reference (A3.10, A3.11, A13.5, A13.7, A13.8) and the severity rules (A2.2 to A2.5)."""
from datetime import date
from decimal import Decimal

import pytest

from app.rules.compare import compare
from app.rules.engine import Evidence, run_rules
from app.rules.equity import firm_value, value_shares, yearly_return
from app.rules.figures import D, Fig, Figures, History
from app.rules.levels import grade, make_ratio
from app.rules.loans import yearly_payments
from app.rules.sources import tier_for, web_document_type
from app.rules.startup import note_conversion_price, preference_payout, startup_ratios
from app.rules.verdict import VerdictInputs, best_verdict, check_decision, confidence, count_high, label, missing_information, step
from app.schemas import Claim, Company, Decision, Finding, Intake, Judgement

from .builders import document, fact, gds_evidence, simple_evidence
from .conftest import make_case, make_questions

NEW_WORLD = {"adjusted_ebitda": "7604.1", "cash_tax": "4146.4", "maintenance_capex": "1228.6", "interest_expense": "5508.1", "cash_unrestricted": "27399.6", "undrawn_committed_lines": "18280.0",
             "short_term_debt": "42813.2", "long_term_debt": "108000", "capex_next_12m": "14800", "dividends_and_distributions": "2175.5"}
CLP = {"adjusted_ebitda": "23175", "cash_tax": "2247", "maintenance_capex": "9276", "interest_expense": "2254", "cash_unrestricted": "4976", "undrawn_lines_unconfirmed": "30982", "short_term_debt": "15997",
       "long_term_debt": "49800", "capex_next_12m": "18773", "dividends_and_distributions": "10091", "total_equity": "109600", "total_assets": "234000", "total_liabilities": "123800"}


# ------------------------------------------------------------------ A13.7
def test_new_world_fails_both_core_tests():
    results = run_rules(simple_evidence(make_case(name="New World Development"), make_questions("lender"), NEW_WORLD, end=date(2024, 6, 30)))
    assert results.ratio("L16").display == "0.40x"
    # Uses include 2,175.5 of perpetual coupons and the 2,050.4 shortfall after interest.
    assert results.ratio("L17").display == "0.74x"
    assert results.ratio("L13").display == "1.38x" and results.ratio("L13").level == "high"
    assert results.allowed.verdict == "no_lend" and results.allowed.row == "Core test fails"


def test_clp_is_strong_but_must_prove_its_bank_lines():
    results = run_rules(simple_evidence(make_case(name="CLP Holdings"), make_questions("lender"), CLP))
    assert (results.ratio("L16").display, results.ratio("L16", "downside").display) == ("5.17x", "2.41x")
    assert (results.ratio("L17").display, results.ratio("L17", "downside").display) == ("1.22x", "1.10x")
    assert results.ratio("L17", variant="without unproven lines").display == "0.53x"
    assert results.ratio("L1").display == "0.64x" and results.inputs.exception == "refinancing exception"
    assert next(finding for finding in results.findings if finding.code == "L1").severity == "medium"
    assert results.allowed.verdict == "lend_with_conditions" and "Unproven bank lines" in results.allowed.row
    proven = {**CLP, "undrawn_committed_lines": CLP["undrawn_lines_unconfirmed"]}
    del proven["undrawn_lines_unconfirmed"]
    assert run_rules(simple_evidence(make_case(name="CLP Holdings"), make_questions("lender"), proven)).allowed.verdict == "lend"


# ------------------------------------------------------------------ A3.10 and A3.11 examples
@pytest.mark.parametrize("months, paid, cover", [(60, "1159968", "0.86"), (95, "794958", "1.26"), (120, "666123", "1.50")])
def test_loan_payments_match_the_worked_example(months, paid, cover):
    yearly = yearly_payments(Decimal(5000000), Decimal("0.06"), months)[0]
    assert yearly.quantize(Decimal(1)) == Decimal(paid)
    assert (Decimal(1000000) / yearly).quantize(Decimal("0.01")) == Decimal(cover)


def sme_case(**intake):
    company = Company(legal_name="Kwun Tong Trading Limited", place_of_registration="Hong Kong", hong_kong_incorporated=True, confirmed_by_user=True)
    answers = dict(staff=20, group_sales_hkd="60000000", owner_guarantee_signed=True, credit_check_consent=True, years_trading="8")
    return make_case(company=company, borrower_type="sme", intake=Intake(**{**answers, **intake}))


MACHINE = dict(amount="5000000", currency="HKD", interest_rate="0.06", facility_type="equipment", purpose="A machine", asset_life_months=96)


def test_the_machine_loan_needs_a_longer_period_and_the_guarantee():
    case = sme_case(**MACHINE, tenor_months=60)
    # HK$1.0 million a year for debt, no spare cash, no other debt.
    figures = {"adjusted_ebitda": "1200000", "cash_tax": "100000", "maintenance_capex": "100000", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "0",
               "capital_spending": "100000", "revenue": "60000000"}
    results = run_rules(simple_evidence(case, make_questions("lender"), figures, scale="one"))
    assert results.ratio("T3").display == "0.86x" and results.ratio("T3").level == "high"
    assert results.allowed.verdict == "lend_with_conditions"
    assert any("95 months" in condition and "guarantee" in condition for condition in results.allowed.conditions)


def test_a_loan_that_no_schedule_can_cover_is_refused():
    figures = {"adjusted_ebitda": "500000", "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "0", "capital_spending": "1"}
    results = run_rules(simple_evidence(sme_case(**MACHINE, tenor_months=60), make_questions("lender"), figures, scale="one"))
    assert results.allowed.verdict == "no_lend" and any("T3" in reason for reason in results.allowed.reasons)


STATEMENTS = {"bank_receipts_6m": "6000000", "bank_payments_6m": "5400000", "interest_expense": "300000", "principal_due_12m": "600000", "cash_unrestricted": "2000000"}


def statement_run(case, figures):
    evidence = simple_evidence(case, make_questions("lender", LEN_5="not_found"), figures, scale="one", adjusted=False, documents={"page_A": document("A", "bank_statements")})
    return run_rules(evidence)


def test_sme_with_bank_statements_only_gets_conditions_at_best():
    results = statement_run(sme_case(), STATEMENTS)
    assert results.ratio("L1").display == "1.33x" and results.ratio("L1").estimate and results.ratio("L1").basis == "bank_statements"
    assert results.inputs.confidence == "medium"
    assert results.allowed.verdict == "lend_with_conditions"
    assert any("audited accounts" in condition for condition in results.allowed.conditions)


def test_sme_without_accounts_or_statements_is_no_lend_for_now():
    case = sme_case()
    results = run_rules(Evidence(case, [], {"page_A": document("D", "loan_application")}, make_questions("lender")))
    assert results.allowed.verdict == "no_lend_for_now"


@pytest.mark.parametrize("missing, words", [({"owner_guarantee_signed": False}, "guarantee signed"), ({"credit_check_consent": False}, "credit agency check")])
def test_sme_conditions(missing, words):
    figures = {"adjusted_ebitda": "9000000", "cash_tax": "100000", "maintenance_capex": "100000", "interest_expense": "300000", "short_term_debt": "500000", "long_term_debt": "1000000", "cash_unrestricted": "5000000",
               "capital_spending": "100000", "total_equity": "20000000", "total_assets": "30000000", "total_liabilities": "10000000"}
    clean = run_rules(simple_evidence(sme_case(), make_questions("lender"), figures, scale="one"))
    assert clean.allowed.verdict == "lend"
    results = run_rules(simple_evidence(sme_case(**missing), make_questions("lender"), figures, scale="one"))
    assert results.allowed.verdict == "lend_with_conditions" and any(words in condition for condition in results.allowed.conditions)


def test_a_business_under_one_year_old_gets_no_loan():
    results = run_rules(simple_evidence(sme_case(years_trading="0.5"), make_questions("lender"), {"revenue": "100"}))
    assert results.allowed.verdict == "no_lend"


# ------------------------------------------------------------------ A13.8 investing side
def share_case(price, revenue, before, cash_years, net_cash, minority, shares, fx, working_capital=("0", "0", "0")):
    def year(cash, sales):
        return Figures("y", {"operating_cash_flow": Fig(D(cash)), "capital_spending": Fig(D(0)), "revenue": Fig(D(sales))}, "RMB")
    years = [year(cash_years[0], revenue), year(cash_years[1], before), year(cash_years[2], before)]
    for figures, change in zip(years, working_capital):
        figures.values["working_capital_change"] = Fig(D(change))
    years[0].values |= {"cash_unrestricted": Fig(D(net_cash)), "short_term_debt": Fig(D(0)), "long_term_debt": Fig(D(0)), "minority_interests": Fig(D(minority)), "shares_diluted": Fig(D(shares))}
    return value_shares(History(years[0], years[1:]), Intake(share_price=price, share_price_currency="HKD", cost_of_equity="0.10", fx_to_reporting_currency=fx))


def test_li_ning_is_a_sell():
    # RMB billion. Cash flow before working capital: 2.236 then 3.257, a fall of 31%, so the latest year is used.
    value = share_case("57.70", "25.803", "22.572", ["2.236", "3.257", "1.693"], "19.05", "0.0025", "2.633", "0.877")
    assert abs(value.methods[0].value - Decimal("30.9")) < Decimal("0.3")
    assert (value.expected_return * 100).quantize(Decimal(1)) == -11


def test_tencent_uses_the_latest_year_and_is_still_a_hold():
    """A13.8 under version 6. Without working capital, cash flow rose 38% (106.9 to 147.8), not 89%, so the latest year is used."""
    value = share_case("288.9", "609.0", "554.6", ["167.0", "88.4", "108.1"], "54.74", "65.09", "9.610", "0.922", ("19.2", "-18.5", "0"))
    assert abs(value.methods[0].value - Decimal(326)) < 3
    assert (value.expected_return * 100).quantize(Decimal(1)) == 14 and value.required_return == Decimal("0.10")
    needed = next(ratio for ratio in value.ratios if ratio.code == "REVERSE_DCF")
    assert (D(needed.value) * 100).quantize(Decimal(1)) == 7
    allowed = best_verdict(equity_inputs(expected_return=str(value.expected_return), required_return="0.10", valuation_methods=len(value.methods), methods_agree=value.agree), [])
    assert allowed.verdict == "hold" and "Fewer than two valuation methods" in allowed.row


def test_return_formula_and_the_floor():
    assert (yearly_return(Decimal("30.9"), Decimal("57.7"), Decimal("0.10")) * 100).quantize(Decimal(1)) == -11
    with pytest.raises(ValueError):
        firm_value(Decimal(1), Decimal("0.05"), Decimal("0.03"))
    low = value_shares(History(Figures()), Intake(share_price="10", cost_of_equity="0.0306"))
    assert low.required_return == Decimal("0.08")


TARGETS = {"bull": {"price": "140", "probability": "0.25"}, "base": {"price": "125", "probability": "0.5"}, "bear": {"price": "105", "probability": "0.25"}}


def equity_inputs(**changes):
    return VerdictInputs(**{**dict(goal="equity", expected_return="0.2", required_return="0.1", valuation_methods=2, methods_agree=True, confidence="high"), **changes})


@pytest.mark.parametrize("changes, verdict", [
    ({}, "buy"), ({"expected_return": "-0.01"}, "sell"), ({"expected_return": "0.05"}, "hold"), ({"expected_return": "0.1"}, "buy"), ({"valuation_methods": 1}, "hold"), ({"methods_agree": False}, "hold"),
    ({"downside_failures": ["bear"]}, "hold")])
def test_equity_rows(changes, verdict):
    allowed = best_verdict(equity_inputs(**changes), [])
    assert allowed.verdict == verdict and allowed.missing_information is False


@pytest.mark.parametrize("changes", [{"confidence": "low"}, {"expected_return": None, "too_little": ["price"]}, {"required_is_estimate": True}])
def test_a_share_with_missing_information_is_a_hold_that_says_so(changes):
    allowed = best_verdict(equity_inputs(**changes), [])
    assert allowed.verdict == "hold" and allowed.missing_information
    assert (label("equity", "hold"), step("equity", "hold", True), step("equity", "hold")) == ("Hold", "Hold for information", "Watch")


def test_user_target_prices_set_the_return_after_costs():
    value = value_shares(History(Figures()), Intake(share_price="100", targets=TARGETS, expected_dividends="2", holding_years="1", cost_of_equity="0.09"))
    assert value.expected_return == Decimal("0.2375") + Decimal("0.02") - Decimal("0.00217")
    assert len(value.methods) == 1 and not value.agree


def test_missing_share_price_needs_more_information():
    results = run_rules(gds_evidence(make_case("equity"), make_questions("equity")))
    assert results.inputs.too_little and results.inputs.expected_return is None


def test_probabilities_must_add_up():
    with pytest.raises(ValueError, match="add up"):
        Intake(targets={**TARGETS, "bear": {"price": "1", "probability": "0.5"}})


# ------------------------------------------------------------------ banks and insurers (A13.5, A13.8)
def bank_case(goal="lender", kind="bank", **intake):
    return make_case(goal, name="Example Bank", company=Company(legal_name="Example Bank", stock_code="2388.HK", listed_on_hkex=True, hong_kong_incorporated=True, confirmed_by_user=True), company_type=kind, intake=Intake(**intake))


def test_boc_hong_kong_levels():
    figures = {"cet1_ratio": "0.2401", "cet1_requirement": "0.11", "bad_loan_ratio": "0.0114", "cost_to_income": "0.2362", "net_profit": "1"}
    results = run_rules(simple_evidence(bank_case(), make_questions("lender"), figures, adjusted=False))
    assert [results.ratio(code).level for code in ("K1", "K4", "K5")] == ["healthy"] * 3
    assert results.ratio("L3") is None


def test_aia_solvency():
    figures = {"solvency_capital_base": "81341", "solvency_prescribed_capital": "34949"}
    ratio = run_rules(simple_evidence(bank_case(kind="insurer"), make_questions("lender"), figures, adjusted=False)).ratio("N1")
    assert (ratio.display, ratio.level) == ("232.7%", "healthy")


def test_credit_suisse_is_no_lend():
    figures = {"cet1_ratio": "0.141", "cet1_requirement": "0.10", "lcr": "1.44", "cost_to_income": "1.217", "return_on_equity": "-0.161", "net_profit": "-7000", "deposits_change_quarter": "-0.4"}  # CHF 110.5bn left in a quarter, so K7 isn't High only because of the loss
    results = run_rules(simple_evidence(bank_case(cost_of_equity="0.10"), make_questions("lender"), figures, adjusted=False))
    assert (results.ratio("K5").level, results.ratio("K6").level, results.ratio("K7").level) == ("warning", "high", "high")
    assert results.allowed.verdict == "no_lend" and results.allowed.row == "High findings in two or more families"


def test_hsbc_is_lend():
    figures = {"cet1_ratio": "0.149", "cet1_requirement": "0.11", "bad_loan_ratio": "0.024", "cost_to_income": "0.502", "return_on_equity": "0.136", "net_profit": "24000", "deposits_change_quarter": "0.01"}
    assert run_rules(simple_evidence(bank_case(cost_of_equity="0.10"), make_questions("lender"), figures, adjusted=False)).allowed.verdict == "lend"


def test_zhongan_improving_combined_ratio_is_a_warning():
    case = bank_case("equity", "insurer", cost_of_equity="0.10")
    evidence = simple_evidence(case, make_questions("equity"), {}, adjusted=False)
    evidence.facts = [fact("combined_ratio", value, case=case, end=date(year, 12, 31)) for year, value in ((2020, "1.025"), (2019, "1.133"), (2018, "1.209"))]
    evidence.facts += [fact("net_profit", "1", case=case, end=date(year, 12, 31)) for year in (2020, 2019, 2018)] + [fact("return_on_equity", "0.015", case=case, end=date(2020, 12, 31))]
    results = run_rules(evidence)
    assert (results.ratio("N2").level, results.ratio("N3").level) == ("warning", "high")


def test_bank_below_a_legal_minimum_fails():
    figures = {"cet1_ratio": "0.09", "cet1_requirement": "0.075", "lcr": "0.98"}
    assert run_rules(simple_evidence(bank_case(), make_questions("lender"), figures, adjusted=False)).allowed.verdict == "no_lend"


# ------------------------------------------------------------------ start-ups
def startup(values, before=None, **intake):
    return {ratio.code: ratio for ratio in startup_ratios(History(Figures.of(values), [Figures.of(before)] if before else []), Intake(**intake))}


def test_startup_ratios():
    found = startup({"cash_balance": "1200", "client_money": "200", "customer_prepayments": "100", "monthly_net_burn": "100", "fixed_commitments": "21600", "revenue": "1000", "one_off_revenue": "940"})
    assert (found["S1"].display, found["S1"].level) == ("9.0 months", "warning")
    assert (found["S6"].display, found["S6"].level, found["S6"].capped) == ("24.00x", "warning", True)
    assert (found["S7"].display, found["S7"].level) == ("94.0%", "high")  # Prenetics 2021, High by exception


def test_boqii_is_shrinking():
    found = startup({"paying_customers": "71", "gross_margin": "0.181"}, {"paying_customers": "100", "gross_margin": "0.254"})
    assert found["S8"].level == "high"
    assert startup({"paying_customers": "95", "gross_margin": "0.3"}, {"paying_customers": "100", "gross_margin": "0.254"})["S8"].level == "warning"


def test_no_free_cash_while_burning_is_high_and_missing_inputs_are_not_found():
    found = startup({"cash_balance": "100", "customer_prepayments": "150", "monthly_net_burn": "10"})
    assert found["S1"].level == "high" and found["S3"].result == "not_found" and found["S3"].value is None


def test_round_terms():
    found = startup({"pre_money_valuation": "8000000", "new_investment": "2000000", "option_pool_new": "0.10"})
    assert (found["POST_MONEY"].display, found["INVESTOR_SHARE"].display, found["EARLIER_HOLDERS"].display) == ("10,000,000.00", "20.0%", "70.0%")
    assert note_conversion_price(Decimal(10), Decimal("0.2"), Decimal(5000000), Decimal(1000000)) == 5
    assert preference_payout(Decimal(100), Decimal("0.2"), Decimal(1000)) == 200


def test_startup_core_tests():
    case = make_case("startup", name="Example Labs", company=Company(legal_name="Example Labs", hong_kong_incorporated=True))
    claim = Claim(id="c1", question_id="STA-2", text="Revenue is signed", page_id="page_A", quote="signed revenue", label="contradicted", key=True)
    assert run_rules(Evidence(case, [], {}, make_questions("startup"), claims=[claim])).allowed.verdict == "dont_invest"
    losing = simple_evidence(case, make_questions("startup"), {"margin_per_transaction": "-2", "revenue": "100"}, adjusted=False)
    assert run_rules(losing).allowed.verdict == "dont_invest"
    regulator = Evidence(case, [fact("regulator_action", None, case=case, text_value="Banned", event_rule="regulator_action_main_business")], {"page_A": document("A", "regulator_record")}, make_questions("startup"))
    assert run_rules(regulator).allowed.verdict == "dont_invest_for_now"


def test_public_offer_uses_the_more_cautious_result():
    case = make_case("startup", name="Example Labs", company=Company(legal_name="Example Labs", hong_kong_incorporated=True), intake=Intake(public_offer=True))
    assert run_rules(Evidence(case, [], {}, make_questions("startup"))).allowed.verdict == "invest_with_conditions"


# ------------------------------------------------------------------ severity, families, confidence
def finding(code, family, severity, **rest):
    return Finding(id=f"find_{code}", source_type="ratio", source_id="r", code=code, family=family, severity=severity, severity_after=severity, summary=code, **rest)


def lender_inputs(**changes):
    return VerdictInputs(**{**dict(goal="lender", interest_cover="pass", cash_cover="pass", debt_service="pass", confidence="high"), **changes})


def test_warnings_in_three_families_count_as_one_high():
    two = [finding("L3", "debt_load", "medium"), finding("L4", "debt_load", "medium"), finding("L13", "interest_cover", "medium")]
    assert count_high(two) == ([], 0) and best_verdict(lender_inputs(), two).verdict == "lend"
    three = [*two, finding("L17", "short_term_cash", "medium")]
    assert count_high(three) == ([], 1) and best_verdict(lender_inputs(), three).verdict == "lend_with_conditions"
    capped = [*two, finding("L6", "short_term_cash", "medium", counts=False)]
    assert count_high(capped) == ([], 0)


def test_two_high_families_stop_everyone_except_ordinary_borrowers():
    high = [finding("a", "debt_load", "high"), finding("b", "interest_cover", "high")]
    assert best_verdict(lender_inputs(), high).verdict == "lend_with_conditions"
    assert best_verdict(lender_inputs(company_type="bank"), high).verdict == "no_lend"
    assert best_verdict(equity_inputs(), high).verdict == "sell"
    assert best_verdict(VerdictInputs(goal="startup", confidence="high"), high).verdict == "dont_invest"


def test_table_order_a_failed_core_test_comes_before_open_questions():
    both = lender_inputs(interest_cover="fail", cash_cover="fail", confidence="low")
    assert best_verdict(both, []).verdict == "no_lend"
    assert best_verdict(lender_inputs(confidence="low"), []).verdict == "no_lend_for_now"
    assert best_verdict(lender_inputs(cash_cover="unknown"), []).verdict == "no_lend_for_now"
    assert best_verdict(lender_inputs(interest_cover="fail"), []).verdict == "lend_with_conditions"


@pytest.mark.parametrize("code, value, level, capped", [("L6", "0.9", "warning", True), ("L11", "0.45", "warning", True), ("S4", "30", "warning", True), ("K4", "0.05", "high", False), ("K8", "0.6", "high", False),
                                                       ("K9", "0.94", "high", False), ("S7", "0.51", "high", False), ("L3", "5.01", "high", False), ("L3", "5.0", "warning", False), ("L3", "3.0", "healthy", False), ("K5", "0.9", "warning", False)])
def test_levels_caps_and_exceptions(code, value, level, capped):
    ratio = make_ratio(code, Fig(D(value)))
    assert (ratio.level, ratio.capped) == (level, capped)


def test_on_the_line_takes_the_better_level():
    assert grade("L1", Decimal("1.25")) == "healthy" and grade("L1", Decimal("1.00")) == "warning" and grade("L1", Decimal("0.9999")) == "high"


def test_confidence_leaves_out_loan_questions_when_there_is_no_loan():
    questions = make_questions("lender", LEN_1="not_found", LEN_6="not_found", LEN_7="not_found")
    assert confidence("lender", questions)[0] == "high"
    assert confidence("lender", questions, loan_request=True)[0] == "low"
    assert confidence("lender", make_questions("lender", LEN_2="conflicting"))[0] == "medium"
    assert confidence("lender", make_questions("lender", LEN_3="single_source"))[0] == "medium"
    assert confidence("lender", make_questions("lender", LEN_2="not_found", COM_4="no_access"))[0] == "low"
    # COM-1 and LEN-7 are parts of the same critical question (A2.3 number 1).
    assert confidence("lender", make_questions("lender", COM_1="not_found", LEN_7="not_found"), loan_request=True)[0] == "medium"


def event_run(rule, tier, kind, **rest):
    case = make_case()
    evidence = gds_evidence(case, make_questions("lender"))
    evidence.facts.append(fact("event", None, case=case, page="page_N", text_value="It happened", event_rule=rule, end=None))
    evidence.documents["page_N"] = document(tier, kind, **rest)
    return run_rules(evidence)


def test_news_rules():
    assert event_run("A3.6-1", "A", "regulator_record").allowed.verdict == "no_lend"
    possible = event_run("13.25", "C", "news")
    assert possible.allowed.verdict == "no_lend_for_now" and "not confirmed" in possible.allowed.row
    assert event_run("investigation", "C", "news").allowed.verdict == "no_lend_for_now"
    assert event_run("investigation", "B", "company_announcement").allowed.verdict == "lend_with_conditions"
    claim = next(finding for finding in event_run("fraud_claim", "D", "short_seller_report").findings if finding.code == "fraud_claim")
    assert claim.severity == "medium"
    assert not [finding for finding in event_run("fraud_claim", "D", "social_post").findings if finding.code == "fraud_claim"]


def test_trend_flag_is_a_warning_that_never_counts():
    case = make_case(name="Trend Limited")
    evidence = simple_evidence(case, make_questions("lender"), {"operating_profit": "310", "interest_expense": "100"}, adjusted=False)
    evidence.facts += [fact("operating_profit", "800", case=case, end=date(2023, 12, 31), currency="HKD"), fact("interest_expense", "100", case=case, end=date(2023, 12, 31), currency="HKD")]
    trend = next(finding for finding in run_rules(evidence).findings if finding.code == "L2-trend")
    assert trend.severity == "medium" and trend.counts is False and "61%" in trend.summary


# ------------------------------------------------------------------ limits on the Decision agent
def decision(verdict, *judgements):
    return Decision(id="d", run_number=1, judgements=list(judgements), verdict=verdict, reasons_for=[], reasons_against=[], would_change_verdict=[])


def judge(code, answer, *facts):
    return Judgement(finding_id=f"find_{code}", answer=answer, reason="because", source_fact_ids=list(facts))


def test_agent_limits():
    findings = [finding("L3", "debt_load", "high")]
    inputs = lender_inputs()
    problems, allowed, _ = check_decision(decision("lend", judge("L3", "keep")), findings, inputs, {"f1"})
    assert allowed.verdict == "lend_with_conditions" and any("more positive" in problem for problem in problems)
    problems, allowed, after = check_decision(decision("lend", judge("L3", "lower", "f1")), findings, inputs, {"f1"})
    assert not problems and after[0].severity_after == "medium" and allowed.verdict == "lend"
    assert any("without a cited source" in problem for problem in check_decision(decision("lend_with_conditions", judge("L3", "lower")), findings, inputs, {"f1"})[0])
    assert any("unknown facts" in problem for problem in check_decision(decision("lend_with_conditions", judge("L3", "lower", "nope")), findings, inputs, {"f1"})[0])
    assert any("needs a rule" in problem for problem in check_decision(decision("no_lend", judge("L3", "keep")), findings, inputs, set())[0])
    assert any("No judgement" in problem for problem in check_decision(decision("lend_with_conditions"), findings, inputs, set())[0])


def test_critical_findings_and_failed_core_tests_never_move():
    fixed = [finding("X", "recent_events", "critical"), finding("L16", "interest_cover", "high", can_lower=False)]
    problems, allowed, after = check_decision(decision("lend", judge("X", "lower", "f"), judge("L16", "lower", "f")), fixed, lender_inputs(), {"f"})
    assert [item.severity_after for item in after] == ["critical", "high"] and allowed.verdict == "no_lend" and len(problems) >= 3


# ------------------------------------------------------------------ comparing and source tiers
def test_gds_debt_difference_is_rounding():
    case = make_case()
    short, long, total = fact("short_term_debt", "3648.9", case=case), fact("long_term_debt", "42561.6", case=case), fact("long_term_debt", "46210.4", case=case, id="t")
    assert compare([fact("long_term_debt", "46210.5", case=case)], [total]).cause == "rounding"
    result = compare([short, long], [total])
    assert result.harmless and result.cause == "rounding" and result.difference == 100000


def test_compare_other_causes():
    case = make_case()
    one = fact("revenue", "11432.3", case=case)
    assert compare([one], [fact("revenue", "11.4", case=case, scale="billion")]).cause == "rounding"
    assert compare([one], [fact("revenue", "10322.1", case=case, end=date(2024, 12, 31))]).cause == "period"
    assert compare([one], [fact("revenue", "11432.3", case=case, scope="segment")]).cause == "scope"
    real = compare([one], [fact("revenue", "11000.0", case=case)])
    assert not real.harmless and real.cause is None
    abroad = fact("revenue", "1600", case=case, currency="USD")
    assert not compare([one], [abroad]).harmless
    assert compare([one], [abroad], {("USD", "RMB"): Decimal("7.1451875")}).harmless


def test_an_open_conflict_is_high_only_if_it_changes_the_verdict():
    from app.schemas import Conflict, HarmlessCheck
    case = make_case()
    evidence = gds_evidence(case, make_questions("lender"))
    rival = fact("cash_unrestricted", "1000", case=case, page="page_B", id="rival")
    evidence.facts.append(rival)
    evidence.documents["page_B"] = document("B", "results_announcement")
    first = next(item for item in evidence.facts if item.item == "cash_unrestricted")
    evidence.conflicts = [Conflict(id="c", question_id="LEN-4", type="number", fact_ids=[first.id, "rival"], harmless_causes_checked=[HarmlessCheck(cause="period", ruled_out=True, result="same")],
                                   likely_explanation="Unknown", settling_action="Ask the company", state="open")]
    found = next(item for item in run_rules(evidence).findings if item.source_type == "conflict")
    assert found.severity == "high"  # With 1,000 of cash, L17 fails too and the answer would be No lend
    rival.value = "14300.0"
    assert next(item for item in run_rules(evidence).findings if item.source_type == "conflict").severity == "medium"


def test_tiers():
    assert tier_for("audited_accounts") == "A" and tier_for("loan_application", "sme") == "D" and tier_for("pitch_deck") == "D"
    assert tier_for("credit_report", "sme") == "A" and tier_for("facility_letter") == "D" and tier_for("facility_letter", signed_and_complete=True) == "A"
    assert tier_for("bank_statements", "sme") == "B" and tier_for("bank_statements", "sme", from_bank=True) == "A"
    assert web_document_type("https://www.reuters.com/x") == "news" and web_document_type("https://example.blog/x") == "web_page"
    assert web_document_type("https://www.sec.gov/Archives/edgar/data/1/x.htm") == "company_announcement" and web_document_type("https://www.sec.gov/litigation/x") == "regulator_record"
    assert web_document_type("https://notreuters.com/x") == "web_page" and web_document_type("https://investors.gds-services.com/news", "www.gds-services.com") == "company_announcement"


def test_tier_d_figures_are_never_used_for_a_lender():
    case = make_case()
    evidence = simple_evidence(case, make_questions("lender"), {"current_assets": "200", "current_liabilities": "100"}, adjusted=False, documents={"page_A": document("D", "pitch_deck")})
    assert run_rules(evidence).ratio("L6").result == "not_found"


def test_last_twelve_months():
    case = make_case()
    evidence = simple_evidence(case, make_questions("lender"), {"operating_profit": "100", "interest_expense": "20"}, adjusted=False)
    for year, profit, interest in ((2025, "70", "12"), (2024, "40", "9")):
        for item, value in (("operating_profit", profit), ("interest_expense", interest)):
            evidence.facts.append(fact(item, value, case=case, start=date(year, 1, 1), end=date(year, 6, 30), currency="HKD"))
    ratio = run_rules(evidence).ratio("L2")
    assert D(ratio.value) == Decimal(130) / Decimal(23) and "last 12 months" in ratio.period
