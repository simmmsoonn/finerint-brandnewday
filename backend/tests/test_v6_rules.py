"""Rule version 6: the five fixes of round 3, checked against the real cases in the team's test log.

Inputs for WellChange come from its prospectus of 2 October 2024 and for Masonglory from its prospectus of 8 July 2025
(both on SEC EDGAR). The other figures are the ones printed in test_log.md.
"""
from datetime import date
from decimal import Decimal

import pytest

from app.rules.engine import Evidence, run_rules
from app.rules.figures import D, Fig, SourceInfo, build_history
from app.rules.lender import ON_DEMAND, Base
from app.rules.loans import classify, other_repayments
from app.rules.sources import tier_for, web_document_type
from app.rules.verdict import VerdictInputs, best_verdict, missing_information
from app.schemas import Company, Intake
from app.settings import checklist, config, figure_names, figures_for

from .builders import document, fact, gds_evidence, simple_evidence
from .conftest import make_case, make_questions

LOAN = dict(amount="3000000", currency="HKD", interest_rate="0.06", tenor_months=60, facility_type="general", purpose="Working capital for growth")


def sme(name, **intake):
    company = Company(legal_name=name, place_of_registration="Hong Kong", hong_kong_incorporated=True, confirmed_by_user=True)
    answers = dict(staff=10, group_sales_hkd="60000000", owner_guarantee_signed=True, credit_check_consent=True, years_trading="5")
    return make_case(company=company, borrower_type="sme", intake=Intake(**{**answers, **LOAN, **intake}))


def two_years(case, now, before, end, **rest):
    evidence = simple_evidence(case, make_questions("lender"), now, scale=rest.pop("scale", "one"), currency="USD", end=end, **rest)
    evidence.facts += [fact(item, value, case=case, scale=evidence.facts[0].scale, currency="USD", end=date(end.year - 1, end.month, end.day)) for item, value in before.items()]
    return evidence


# ------------------------------------------------------------------ fix 65 and 66: WellChange, year 2023, US$
WELLCHANGE = {"operating_profit": "1183437", "depreciation_amortisation": "186786", "interest_expense": "17383", "income_tax_expense": "231030", "capital_spending": "566692", "operating_cash_flow": "797205", "interest_paid": "17383",
              "cash_unrestricted": "12783", "short_term_debt": "496517", "long_term_debt": "0", "lease_liabilities_due_12m": "84883", "debt_repayable_on_demand": "496517", "on_demand_due_after_12m": "431381"}
WELLCHANGE_2022 = {"operating_cash_flow": "1168362", "interest_paid": "14463", "operating_profit": "938961"}
END_2023 = date(2023, 12, 31)


def wellchange(**changes):
    figures = {name: value for name, value in {**WELLCHANGE, **changes}.items() if value is not None}
    return two_years(sme("WellChange Holdings", staff=6), figures, WELLCHANGE_2022, END_2023, adjusted=False)


def test_wellchange_counts_its_loan_on_the_agreed_schedule():
    results = run_rules(wellchange())
    assert (results.ratio("L16").display, results.ratio("L17").display) == ("54.79x", "1.58x")
    assert results.ratio("L17", variant=ON_DEMAND).display == "0.99x" and results.ratio("L17", variant=ON_DEMAND).sets_level is False
    assert results.ratio("L5").level == "high"
    # US$65,136 is due in 2024, not the US$496,517 that the balance sheet shows as current.
    assert D(results.ratio("L1").value) == Decimal(952407) / Decimal(17383 + 65136)
    assert any("agreed schedule" in note for note in results.ratio("L17").notes)
    assert results.allowed.verdict == "lend_with_conditions"


def test_the_second_l17_is_a_listed_risk_that_never_changes_the_decision():
    results = run_rules(wellchange())
    risk = next(finding for finding in results.findings if finding.code == "L17-on-demand")
    assert (risk.severity, risk.counts) == ("low", False) and "0.99x, not 1.58x" in risk.summary
    without = [finding for finding in results.findings if finding is not risk]
    assert best_verdict(results.inputs, without) == results.allowed


def test_a_loan_without_a_schedule_counts_in_full():
    results = run_rules(wellchange(on_demand_due_after_12m=None))
    assert results.ratio("L17").display == "0.99x" and results.ratio("L17", variant=ON_DEMAND) is None
    assert any("schedule isn't known" in note for note in results.ratio("L17").notes)
    # The schedule for all debt is enough: whatever is above it is current only because of the clause.
    assert run_rules(wellchange(on_demand_due_after_12m=None, principal_due_12m="65136")).ratio("L17").display == "1.58x"


@pytest.mark.parametrize("event", ["A3.6-5", "A3.6-1"])
def test_a_missed_payment_or_breach_makes_the_full_loan_count(event):
    evidence = wellchange()
    evidence.facts.append(fact("event", None, case=evidence.case, text_value="It happened", event_rule=event, end=None))
    results = run_rules(evidence)
    assert results.ratio("L17").display == "0.99x" and any("missed or a loan condition was broken" in note for note in results.ratio("L17").notes)
    assert D(results.ratio("L1").value) == Decimal(952407) / Decimal(17383 + 496517)


def test_a_breached_covenant_makes_the_full_loan_count_too():
    evidence = wellchange()
    evidence.facts.append(fact("covenant_max_gross_leverage", "0.1", case=evidence.case, end=date(2030, 1, 1)).model_copy(update={"period_start": date(2023, 1, 1)}))
    assert run_rules(evidence).ratio("L17").display == "0.99x"
    # Also if only the later part of the loan was found, and L1 would otherwise use the schedule.
    evidence = wellchange(debt_repayable_on_demand=None, principal_due_12m="65136")
    evidence.facts.append(fact("event", None, case=evidence.case, text_value="It happened", event_rule="A3.6-5", end=None))
    assert D(run_rules(evidence).ratio("L1").value) == Decimal(952407) / Decimal(17383 + 496517)


def test_the_part_moved_out_is_never_more_than_the_loan():
    evidence = wellchange(debt_repayable_on_demand="100000", on_demand_due_after_12m="431381")
    assert D(run_rules(evidence).ratio("L1").value) == Decimal(952407) / Decimal(17383 + 396517)


# ------------------------------------------------------------------ fix 65: L18
def test_wellchange_l18_is_healthy():
    ratio = run_rules(wellchange()).ratio("L18")
    assert (ratio.display, ratio.level, ratio.family) == ("814,588.00", "healthy", "working_capital")


# US$ thousand, 12 months to September 2024. Its debt is owed to directors, free of interest and with no schedule.
MASONGLORY = {"adjusted_ebitda": "1797", "cash_tax": "58", "depreciation_amortisation": "11", "capital_spending": "0", "interest_expense": "2", "cash_unrestricted": "526", "short_term_debt": "1969", "long_term_debt": "0",
              "floating_rate_debt": "0", "debt_repayable_on_demand": "1969", "operating_cash_flow": "-1691", "interest_paid": "2"}


def masonglory(now=None, before=None):
    before = {"operating_cash_flow": "-1453", "interest_paid": "4", "interest_expense": "4"} if before is None else before
    return run_rules(two_years(sme("Masonglory"), {**MASONGLORY, **(now or {})}, before, date(2024, 9, 30), scale="thousand"))


def test_masonglory_uses_cash_before_it_pays_any_lender():
    results = masonglory()
    ratio = results.ratio("L18")
    assert (ratio.display, ratio.level, ratio.capped) == ("-1,689,000.00", "high", False)  # High by the fifth exception
    assert (results.ratio("L17").display, results.ratio("L17", "downside").display) == ("1.15x", "0.97x")
    assert results.ratio("L5").display == "0.27x"
    # Weakest year 0.84x. It passes only with the cash it already holds, 1.10x, and its debt is repaid once, not every year.
    assert (results.ratio("T3").display, results.ratio("T3").level) == ("0.84x", "warning")
    assert results.allowed.verdict == "lend_with_conditions"
    assert any("cash already held" in condition for condition in results.allowed.conditions)


def test_one_year_of_cash_flow_can_only_be_a_warning_that_does_not_count():
    results = masonglory(before={"operating_profit": "100"})
    ratio = results.ratio("L18")
    assert ratio.level == "warning" and ratio.warnings_count is False and any("Only one year" in note for note in ratio.notes)
    assert next(finding for finding in results.findings if finding.code == "L18").counts is False
    assert masonglory(before={"operating_cash_flow": "50", "interest_paid": "4"}).ratio("L18").level == "warning"


def test_l18_adds_back_interest_paid_and_takes_out_interest_received():
    assert masonglory(now={"operating_cash_flow": "-10", "interest_paid": "12", "interest_received": "1"}).ratio("L18").display == "1,000.00"
    assert masonglory(now={"operating_cash_flow": "10", "interest_paid": "2", "interest_received": "15"}).ratio("L18").display == "-3,000.00"
    assert masonglory(now={"operating_cash_flow": "-2"}).ratio("L18").level == "healthy"  # Exactly zero takes the better level


def test_l18_is_not_high_if_the_missing_interest_could_turn_it_positive():
    figures = {name: value for name, value in MASONGLORY.items() if name != "interest_paid"} | {"operating_cash_flow": "-100", "interest_expense": "150"}
    ratio = run_rules(two_years(sme("Masonglory"), figures, {"operating_cash_flow": "-1449"}, date(2024, 9, 30), scale="thousand")).ratio("L18")
    assert ratio.level == "warning" and any("could change that" in note for note in ratio.notes)
    certain = run_rules(two_years(sme("Masonglory"), figures | {"operating_cash_flow": "-900"}, {"operating_cash_flow": "-1449", "interest_expense": "4"}, date(2024, 9, 30), scale="thousand")).ratio("L18")
    assert certain.level == "high"


def test_a_missing_year_in_between_is_not_the_last_two_years():
    evidence = two_years(sme("Masonglory"), MASONGLORY, {}, date(2024, 9, 30), scale="thousand")
    evidence.facts.append(fact("operating_cash_flow", "-1449", case=evidence.case, scale="thousand", currency="USD", end=date(2022, 9, 30)))
    assert run_rules(evidence).ratio("L18").level == "warning"


def test_l18_is_not_available_from_bank_statements_or_for_a_share():
    case = sme("Kwun Tong Trading")
    figures = {"bank_receipts_6m": "6000000", "bank_payments_6m": "5400000", "interest_expense": "300000", "principal_due_12m": "600000", "cash_unrestricted": "2000000"}
    ratio = run_rules(simple_evidence(case, make_questions("lender"), figures, scale="one", adjusted=False, documents={"page_A": document("A", "bank_statements")})).ratio("L18")
    assert ratio.result == "not_found" and "Not available from bank statements" in ratio.notes
    assert run_rules(gds_evidence(make_case("equity"), make_questions("equity"))).ratio("L18") is None


def test_gds_is_unchanged_by_version_6():
    results = run_rules(gds_evidence(make_case(), make_questions("lender"), interest_paid="1600"))
    assert (results.ratio("L18").level, results.allowed.verdict) == ("healthy", "lend_with_conditions")
    assert results.ratio("L17", variant=ON_DEMAND) is None and config()["rule_version"] == 6


def test_top_win_is_refused_and_the_known_stress_fault_is_named():
    figures = {"adjusted_ebitda": "-55", "cash_tax": "1", "maintenance_capex": "0", "capital_spending": "0", "interest_expense": "311", "cash_unrestricted": "1660", "short_term_debt": "1149", "long_term_debt": "0", "operating_cash_flow": "2806"}
    results = run_rules(two_years(sme("Top Win", staff=7), figures, {}, date(2024, 6, 30), scale="thousand"))
    assert (results.ratio("L16").display, results.ratio("L16", "downside").display, results.ratio("L5").display) == ("-0.18x", "-0.14x", "1.44x")
    assert any("item 68" in note for note in results.ratio("L16", "downside").notes) and not any("item 68" in note for note in results.ratio("L16").notes)
    assert results.allowed.verdict == "no_lend" and any("T3" in reason for reason in results.allowed.reasons)


def test_one_setting_switches_to_the_proposed_stress_rule(monkeypatch):
    monkeypatch.setitem(config()["stress"], "losses_grow", True)
    figures = {"adjusted_ebitda": "-100", "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "100", "short_term_debt": "0", "long_term_debt": "0"}
    results = run_rules(simple_evidence(make_case(), make_questions("lender"), figures))
    assert (results.ratio("L16").display, results.ratio("L16", "downside").display, results.ratio("L16", "severe").display) == ("-1.00x", "-1.20x", "-1.35x")


# ------------------------------------------------------------------ fix 63: K6 and K7
def bank(goal="lender", kind="bank", **intake):
    return make_case(goal, name="Example Bank", company=Company(legal_name="Example Bank", stock_code="2388.HK", listed_on_hkex=True, hong_kong_incorporated=True, confirmed_by_user=True), company_type=kind, intake=Intake(**intake))


NYCB = {"cet1_ratio": "0.0910", "cet1_requirement": "0.07", "bad_loan_ratio": "0.0051", "cost_to_income": "0.575", "deposits_change_quarter": "-0.016", "net_profit": "2374", "one_off_gains_after_tax": "2200", "latest_quarter_profit": "-252",
        "latest_dividend_per_share": "0.05", "dividend_per_share_prior_period": "0.17"}


def bank_run(figures, case=None, review=None, **rest):
    case = case or bank()
    evidence = simple_evidence(case, make_questions(case.goal), figures, currency="USD", end=date(2023, 12, 31), adjusted=False, **rest)
    if review:
        evidence.facts.append(fact("rating_action", None, case=case, page="page_R", text_value="Baa3 placed on review for downgrade", event_rule="rating_review_junk", end=None))
        evidence.documents["page_R"] = document(*review)
    return run_rules(evidence)


def test_new_york_community_bancorp_is_now_no_lend():
    results = bank_run(NYCB, review=("C", "credit_rating"))
    ratio = results.ratio("K7")
    assert (ratio.level, ratio.capped) == ("high", False) and any("cut its dividend by 71%" in note for note in ratio.notes)
    assert results.allowed.verdict == "no_lend" and results.allowed.row == "High findings in two or more families"
    assert "Stability" in results.allowed.reasons[0] and "Recent events" in results.allowed.reasons[0]


@pytest.mark.parametrize("change, level, verdict", [
    ({"latest_dividend_per_share": "0.17"}, "warning", "lend"),  # A quarterly loss alone is a Warning that doesn't count
    ({"latest_dividend_per_share": "0.09"}, "warning", "lend"),  # Down 47%
    ({"latest_dividend_per_share": "0.085"}, "high", "lend_with_conditions"),  # Exactly half
    ({"latest_dividend_per_share": "0"}, "high", "lend_with_conditions"),
    ({"latest_quarter_profit": "10", "latest_quarter_one_off_gains": "30"}, "high", "lend_with_conditions"),  # A loss without its one-off gain
    ({"latest_quarter_profit": "10"}, "healthy", "lend"),
    ({"latest_quarter_profit": "10", "net_profit": "2100"}, "high", "lend_with_conditions"),  # A loss for the year without the gain
    ({"latest_quarter_profit": "10", "deposits_change_quarter": "-0.07"}, "warning", "lend"),
    ({"latest_quarter_profit": "10", "deposits_change_quarter": "-0.12"}, "high", "lend_with_conditions"),
])
def test_k7_levels(change, level, verdict):
    results = bank_run({**NYCB, **change})
    assert (results.ratio("K7").level, results.allowed.verdict) == (level, verdict)


def test_k7_says_what_was_not_found_instead_of_healthy():
    ratio = bank_run({"cet1_ratio": "0.15", "cet1_requirement": "0.07", "net_profit": "100", "deposits_change_quarter": "0.01"}).ratio("K7")
    assert ratio.level is None and any("the latest quarter's profit" in note for note in ratio.notes)
    unknown_dividend = bank_run({name: value for name, value in NYCB.items() if "dividend" not in name}).ratio("K7")
    assert unknown_dividend.level == "warning" and any("dividend wasn't found" in note for note in unknown_dividend.notes)


def test_hsbc_roe_leaves_out_the_gain_on_canada_and_shows_the_reported_figure():
    figures = {"cet1_ratio": "0.149", "cet1_requirement": "0.11", "bad_loan_ratio": "0.024", "cost_to_income": "0.502", "return_on_equity": "0.136", "net_profit": "22917", "one_off_gains_after_tax": "4800", "deposits_change_quarter": "0.01", "latest_quarter_profit": "600"}
    results = bank_run(figures, bank(cost_of_equity="0.10"))
    assert results.ratio("K6").display == "0.8 pts" and results.ratio("K6").estimate  # 10.75% against 10%
    assert results.ratio("K6", variant="as reported, with one-off gains").display == "3.6 pts"
    assert (results.ratio("K6").level, results.ratio("K7").level, results.allowed.verdict) == ("healthy", "healthy", "lend")


def test_one_off_losses_stay_in_and_an_insurer_keeps_its_reported_roe():
    losing = bank_run({**NYCB, "one_off_gains_after_tax": "0", "one_off_losses": "2392", "net_profit": "-10", "latest_quarter_profit": "10"})
    assert losing.ratio("K7").level == "high"
    results = bank_run({"solvency_ratio": "1.6", "return_on_equity": "0.12", "net_profit": "100", "one_off_gains": "90"}, bank("lender", "insurer", cost_of_equity="0.10"))
    assert results.ratio("N3").display == "2.0 pts"  # Item 70 isn't approved


def test_gains_before_tax_are_taxed_at_the_banks_own_rate():
    results = bank_run({"return_on_equity": "0.10", "net_profit": "80", "pre_tax_profit": "100", "income_tax_expense": "20", "one_off_gains": "50"}, bank("equity", cost_of_equity="0.08"))
    assert results.ratio("K6").display == "-3.0 pts"  # 10% x (80 - 40) / 80 = 5%


@pytest.mark.parametrize("capital, given, level, words", [
    ("0.1357", {"cet1_minimum": "0.05", "capital_buffers": "0.04"}, "healthy", "requirement is 9%"),  # ICBC
    ("0.1357", {"cet1_requirement": "0.05", "capital_buffers": "0.04"}, "healthy", "requirement is 9%"),
    ("0.085", {"cet1_minimum": "0.05", "capital_buffers": "0.04"}, "high", "requirement is 9%"),  # Against 5% this bank would look healthy
    ("0.085", {"cet1_requirement": "0.05"}, None, "requirement wasn't found"),  # Never graded against a minimum without buffers
    ("0.0910", {"cet1_requirement": "0.07"}, "healthy", "requirement is 7%"),
])
def test_k1_is_never_read_against_a_minimum_without_buffers(capital, given, level, words):
    case = bank()
    case.company.hong_kong_incorporated = False  # The 7.5% default is only for a bank of Hong Kong
    ratio = bank_run({"cet1_ratio": capital, **given}, case).ratio("K1")
    assert ratio.level == level and any(words in note for note in ratio.notes), ratio.notes


def test_a_rate_of_another_date_says_so():
    case = bank()
    evidence = simple_evidence(case, make_questions("lender"), {"net_profit": "370766"}, end=date(2025, 12, 31), adjusted=False)
    evidence.facts.append(fact("cost_to_income", "0.2514", case=case, end=date(2026, 9, 30)))
    assert any("cost_to_income is dated 2026-09-30" in note for note in run_rules(evidence).ratio("K5").notes)
    evidence.facts.append(fact("cost_to_income", "0.2948", case=case, end=date(2025, 12, 31)))
    ratio = run_rules(evidence).ratio("K5")
    assert ratio.display == "29.5%" and not any("is dated" in note for note in ratio.notes)


def test_a_bad_loan_ratio_is_worked_out_when_the_bank_only_prints_the_loans():
    ratio = bank_run({"bad_loans": "22.6", "total_loans": "940"}).ratio("K4")  # HSBC's report has no ratio, only the two amounts
    assert (ratio.display, ratio.level) == ("2.4%", "warning") and any("Worked out" in note for note in ratio.notes)
    assert bank_run({"bad_loan_ratio": "0.011", "bad_loans": "22.6", "total_loans": "940"}).ratio("K4").display == "1.1%"


def test_deposits_are_compared_by_their_dates():
    case = bank()
    evidence = simple_evidence(case, make_questions("lender"), {"cet1_ratio": "0.087", "cet1_requirement": "0.07", "net_profit": "424", "latest_quarter_profit": "49", "uninsured_deposits": "520", "deposits": "1000"}, currency="USD", end=date(2022, 12, 31), adjusted=False)
    evidence.facts.append(fact("deposits", "950", case=case, currency="USD", end=date(2023, 3, 31)))
    evidence.facts.append(fact("deposits_prior_quarter", "990", case=case, currency="USD", end=date(2022, 9, 30)))
    results = run_rules(evidence)
    assert results.ratio("K7").display == "-5.0%"  # March against December, not December against September
    assert results.ratio("K9").display == "54.7%"
    evidence.facts = [item for item in evidence.facts if item.period_end != date(2023, 3, 31)]
    assert run_rules(evidence).ratio("K7").display == "1.0%"


@pytest.mark.parametrize("name, figures, verdict", [
    # Round 4. PacWest shows a known fault (item 73): K9's Warning doesn't count yet.
    ("PacWest", {"cet1_ratio": "0.087", "cet1_requirement": "0.07", "unrealised_bond_losses": "33", "cet1_capital": "100", "uninsured_deposits_share": "0.52", "cost_to_income": "0.51", "deposits_change_quarter": "-0.008", "net_profit": "424", "latest_quarter_profit": "49"}, "lend"),
    ("Nanyang", {"cet1_ratio": "0.1455", "cet1_requirement": "0.075", "lcr": "2.13", "nsfr": "1.44", "bad_loan_ratio": "0.0282", "cost_to_income": "0.348", "return_on_equity": "0.048", "net_profit": "3000", "latest_quarter_profit": "1800"}, "lend"),
    ("Chong Hing", {"cet1_ratio": "0.1582", "cet1_requirement": "0.075", "bad_loan_ratio": "0.0314", "cost_to_income": "0.332", "return_on_equity": "0.0355", "net_profit": "1000", "latest_quarter_profit": "530"}, "lend"),
])
def test_round_4_banks_match_the_test_log(name, figures, verdict):
    assert bank_run(figures, bank(cost_of_equity="0.09")).allowed.verdict == verdict


@pytest.mark.parametrize("solvency, roe", [("2.65", "0.016"), ("1.36", "0.12")])  # FWD and Manulife
def test_round_3_and_4_insurers_match_the_test_log(solvency, roe):
    assert bank_run({"solvency_ratio": solvency, "return_on_equity": roe}, bank("lender", "insurer", cost_of_equity="0.10")).allowed.verdict == "lend"


# ------------------------------------------------------------------ fix 64: rating reviews
def test_a_rating_agency_confirms_only_its_own_rating_action():
    healthy = {**NYCB, "latest_quarter_profit": "10"}
    assert bank_run(healthy, review=("C", "credit_rating")).allowed.verdict == "lend_with_conditions"
    from_news = bank_run(healthy, review=("C", "news"))
    assert from_news.allowed.verdict == "no_lend_for_now" and "not confirmed" in from_news.allowed.row
    case = make_case()
    evidence = gds_evidence(case, make_questions("lender"))
    evidence.facts.append(fact("event", None, case=case, page="page_R", text_value="An investigation", event_rule="investigation", end=None))
    evidence.documents["page_R"] = document("C", "credit_rating")
    assert run_rules(evidence).allowed.verdict == "no_lend_for_now"  # An agency can't confirm someone else's event


def test_rating_agency_pages_are_recognised():
    for url in ("https://ratings.moodys.com/x", "https://www.fitchratings.com/research/x", "https://disclosure.spglobal.com/ratings/x"):
        assert web_document_type(url) == "credit_rating" and tier_for("credit_rating") == "C"
    assert web_document_type("https://notmoodys.com/x") == "web_page"


def test_a_tax_credit_is_never_counted_as_cash():
    results = run_rules(wellchange(income_tax_expense="-50000"))
    assert D(results.ratio("L16").value) == Decimal(1183437) / Decimal(17383)  # EBITDA less maintenance only
    assert any("tax credit" in note for note in results.ratio("L16").notes)


# ------------------------------------------------------------------ loans: currency, later years and borrower types
def test_a_loan_in_another_currency_is_converted_before_t3():
    own = Decimal("695981") / Decimal("7.8")  # HK$3 million over 5 years at 6%, paid each year, in US$
    results = masonglory()
    assert abs(Decimal(1739000) / (own + 2000 + 1969000) - D(results.ratio("T3").value)) < Decimal("0.0001")
    assert any("converted from HKD to USD at 7.8" in note for note in results.assumptions)
    case = sme("Shenzhen Trading")
    figures = {"adjusted_ebitda": "9", "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "1", "capital_spending": "1"}
    evidence = simple_evidence(case, make_questions("lender"), figures, currency="RMB")
    unknown = run_rules(evidence)
    assert unknown.ratio("T3").result == "not_found" and any("No exchange rate was found" in note for note in unknown.assumptions)
    evidence.facts.append(fact("fx_rate_closing", "0.92", case=case, text_value="HKD/RMB", end=date(2024, 12, 31)))
    assert run_rules(evidence).ratio("T3").result == "ok"


def test_later_years_come_from_the_debt_list_when_it_is_known():
    base = Base(principal=Fig(D(100)), borrowings=Fig(D(1000)))
    assert other_repayments(base, {}, 3) == ([100, 100, 100], True)
    assert other_repayments(base, {2: Fig(D(300)), 3: Fig(D(600))}, 4) == ([100, 300, 600, 0], False)  # Adds up to all 1,000
    # GDS's table of bank loans left out its bonds and leases, so a year below this year's repayment isn't believed.
    assert other_repayments(base, {2: Fig(D(300)), 3: Fig(D(50))}, 3) == ([100, 300, 100], True)
    assert other_repayments(Base(principal=Fig(D(100)), borrowings=Fig(D(150))), {}, 3) == ([100, 50, 0], True)
    case = make_case()
    facts = [fact("revenue", "5000", case=case), fact("debt_due_by_year", "104", case=case, end=date(2027, 12, 31)), fact("debt_due_by_year", "108", case=case, end=date(2028, 12, 31)), fact("debt_due_by_year", "65", case=case, end=date(2026, 12, 31))]
    history = build_history(facts, {item.id: SourceInfo("A") for item in facts}, case.company.legal_name)
    assert {year: due.value for year, due in history.schedule.items()} == {2: 104000000, 3: 108000000}


def test_wellchange_t3_uses_its_own_repayment_schedule():
    """The refinancing exception would leave these repayments out, so it is switched off with a low L17."""
    evidence = wellchange(capital_spending="1500000", cash_unrestricted="100000")
    evidence.facts += [fact("debt_due_by_year", value, case=evidence.case, scale="one", currency="USD", end=date(year, 12, 31)) for year, value in ((2025, "104401"), (2026, "108249"), (2027, "112017"), (2028, "90311"))]
    results = run_rules(evidence)
    own = Decimal("695981") / Decimal("7.8")
    assert results.inputs.exception is None
    assert abs(Decimal(952407) / (own + 17383 + 112017) - D(results.ratio("T3").value)) < Decimal("0.0001")


@pytest.mark.parametrize("answers, listed, stated, expected", [
    ({}, False, None, "sme"), ({}, False, "large", "large"), ({}, False, "startup", "startup"), ({}, False, "new_business", "new_business"), ({"years_trading": "8"}, False, "new_business", "sme"),
    ({"relies_on_investors": False}, False, "startup", "sme"), ({"staff": 63}, False, "sme", "large"), ({"staff": 8, "group_sales_hkd": "2000000000"}, False, "sme", "large"), ({"staff": 8, "group_sales_hkd": "500000000"}, False, None, "sme"),
    ({"years_trading": "0.5"}, True, None, "large"),
])
def test_borrower_types_of_a3_10(answers, listed, stated, expected):
    assert classify(Intake(**answers), listed=listed, stated=stated)[0] == expected


def test_loan_terms_and_size_can_come_from_the_uploaded_application():
    case = make_case(company=Company(legal_name="Kwun Tong Trading Limited", hong_kong_incorporated=True), borrower_type=None, intake=Intake(purpose="A machine", facility_type="general"))
    evidence = simple_evidence(case, make_questions("lender"), {"revenue": "60", "adjusted_ebitda": "9", "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0"})
    evidence.documents["page_L"] = document("D", "loan_application")
    evidence.facts += [fact(item, value, case=case, page="page_L", currency="HKD") for item, value in (("new_loan_amount", "3"), ("new_loan_rate", "0.06"), ("new_loan_years", "5"), ("staff_count", "4"))]
    evidence.facts.append(fact("group_yearly_sales", "2000", case=case, currency="HKD", end=date(2024, 12, 31)))
    results = run_rules(evidence)
    assert results.ratio("T3").result == "ok" and "60 months" in results.ratio("T1").display
    assert case.intake.amount is None and any("The loan amount is taken from" in note for note in results.assumptions)  # The user's answers stay as they were
    assert not any("number of staff" in note for note in results.assumptions)  # An application is a claim, not proof of size
    assert not any("personal guarantee" in condition for condition in results.allowed.conditions)  # HK$2 billion of group sales makes it corporate


# ------------------------------------------------------------------ start-ups
def prenetics(*left_out):
    """US$, from the F-4/A of 30 December 2021, as a live run stored them."""
    case = make_case("startup", name="Prenetics", company=Company(legal_name="Prenetics Group Limited", hong_kong_incorporated=True))
    june, year = date(2021, 6, 30), date(2020, 12, 31)
    rows = [("cash_balance", "14489880", year, None), ("cash_balance", "37581411", june, None), ("customer_prepayments", "8135258", june, None), ("customer_prepayments", "7054586", year, None), ("revenue", "65179515", year, None),
            ("operating_cash_flow", "-2880000", year, None), ("capital_spending", "5975000", year, None), ("operating_cash_flow", "-949000", june, date(2021, 1, 1)), ("capital_spending", "5659000", june, date(2021, 1, 1))]
    facts = [fact(item, value, case=case, scale="one", currency="USD", end=end, **({"start": start} if start else {})) for item, value, end, start in rows if (item, end) not in left_out]
    return run_rules(Evidence(case, facts, {"page_A": document()}, make_questions("startup"))).ratio("S1")


JUNE = date(2021, 6, 30)


def test_runway_uses_cash_prepayments_and_burn_of_one_date():
    ratio = prenetics()
    assert D(ratio.value) == Decimal(37581411 - 8135258) / (Decimal(949000 + 5659000) / 6)
    assert ratio.display == "26.7 months" and any("6 months to 2021-06-30" in note for note in ratio.notes)


def test_runway_says_so_when_the_dates_differ():
    older_burn = prenetics(("operating_cash_flow", JUNE), ("capital_spending", JUNE))
    assert D(older_burn.value) == Decimal(37581411 - 8135258) / (Decimal(2880000 + 5975000) / 12) and any("newer than the burn" in note for note in older_burn.notes)
    older_prepayments = prenetics(("customer_prepayments", JUNE))
    assert D(older_prepayments.value) == Decimal(37581411 - 7054586) / (Decimal(949000 + 5659000) / 6) and any("customer_prepayments is dated 2020-12-31" in note for note in older_prepayments.notes)
    year_end = prenetics(("cash_balance", JUNE))
    assert D(year_end.value) == Decimal(14489880 - 7054586) / (Decimal(2880000 + 5975000) / 12)


# ------------------------------------------------------------------ names, checklists and settings
def test_figure_names_are_the_ones_in_the_technical_specification():
    names = set(figure_names())
    spec = """interest_income interest_capitalised interest_paid interest_received guarantees_given loans_to_outside_parties cash_tax lease_liabilities_due_12m capex_next_12m debt_due_by_year debt_repayable_on_demand new_loan_rate new_loan_years
              group_yearly_sales staff_count one_off_revenue lcr nsfr cost_to_income latest_quarter_profit dividend_per_share_prior_period deposits deposits_prior_quarter uninsured_deposits""".split()
    assert not set(spec) - names
    for goal in ("lender", "equity", "startup"):
        for rule in checklist(goal):
            for kind in ("ordinary", "bank", "insurer"):
                assert not set(figures_for(rule, kind)) - names


def test_key_figures_are_real_and_someone_is_asked_for_them():
    for goal, kinds in config()["key_figures"].items():
        for kind, groups in kinds.items():
            asked = {name for rule in checklist(goal) for name in figures_for(rule, kind)}
            for group in groups:
                assert set(group) <= set(figure_names()) and set(group) & asked, (goal, kind, group)


def test_banks_and_insurers_get_their_own_figures():
    rules = {rule["id"]: rule for rule in checklist("lender")}
    assert "latest_quarter_profit" in figures_for(rules["LEN-2"], "bank") and "adjusted_ebitda" not in figures_for(rules["LEN-2"], "bank")
    assert "solvency_ratio" in figures_for(rules["LEN-3"], "insurer") and "adjusted_ebitda" in figures_for(rules["LEN-2"])


def test_equity_questions_follow_a2_3():
    critical = {rule["id"]: rule["critical_number"] for rule in checklist("equity") if rule["critical"]}
    assert critical == {"COM-1": 1, "EQ-7": 2, "EQ-2": 3, "EQ-8": 4, "EQ-5": 5, "COM-4": 5, "EQ-3": 6}


def test_exactly_the_five_exceptions_can_be_high_without_a_benchmark():
    assert {code for code, rule in config()["levels"].items() if rule.get("high_by_exception")} == {"K4", "K7", "K8", "K9", "S7", "S8", "L18"}


def test_missing_information_is_part_of_the_decision():
    waiting = best_verdict(VerdictInputs(goal="equity", confidence="low"), [])
    assert (waiting.verdict, waiting.missing_information) == ("hold", True) and missing_information("equity", "hold", waiting)
    assert not missing_information("equity", "sell", waiting)
    assert missing_information("lender", "no_lend_for_now", best_verdict(VerdictInputs(goal="lender", interest_cover="pass", cash_cover="pass", confidence="high"), []))
    regulator = best_verdict(VerdictInputs(goal="startup", regulator_action=True), [])
    assert regulator.verdict == "dont_invest_for_now"


def test_last_twelve_months_keeps_interest_paid_on_the_same_period():
    case = make_case()
    evidence = simple_evidence(case, make_questions("lender"), {"operating_cash_flow": "-1666", "interest_paid": "2"}, adjusted=False)
    for year, cash, paid in ((2025, "1698", "3"), (2024, "1723", "1")):
        for item, value in (("operating_cash_flow", cash), ("interest_paid", paid)):
            evidence.facts.append(fact(item, value, case=case, start=date(year, 1, 1), end=date(year, 6, 30), currency="HKD"))
    ratio = run_rules(evidence).ratio("L18")
    assert D(ratio.value) == Decimal(-1691 + 4) * 1000000 and "last 12 months" in ratio.period
    evidence.facts = [item for item in evidence.facts if not (item.item == "interest_paid" and item.period_end.month == 6)]
    assert any("interest_paid is for the last full year" in note for note in run_rules(evidence).ratio("L18").notes)

