"""Rule version 12: the examples of RULES_CODE_CHANGES.md, and the changes 1 to 74 that it lists (their numbers are in brackets)."""
from datetime import date
from decimal import Decimal

import pytest

from app.rules.engine import Evidence, lasting_dividends, legal_cet1, run_rules
from app.rules.equity import standing, starting_cash, value_shares
from app.rules.figures import D, Fig, Figures, History, SourceInfo, build_history
from app.rules.lender import NO_OWNER_LOAN, OUR_LOAN, OWNER_LINE, clean_base, covers
from app.rules.loans import Terms, _lasts, classify, loan_terms, test_cover as cover_test
from app.rules.startup import preference_payout, startup_ratios
from app.rules.verdict import VerdictInputs, best_verdict, count_high, disclosure, headline
from app.schemas import Company, Finding, Intake
from app.settings import checklist, config, event_rules, figure_names, figures_for

from .builders import document, fact, gds_evidence, simple_evidence
from .conftest import make_case, make_questions

END = date(2024, 12, 31)
LOAN = dict(amount="1000", currency="HKD", interest_rate="0.06", tenor_months=60, facility_type="general", purpose="Growth")
SOUND = {"adjusted_ebitda": "900", "cash_tax": "50", "maintenance_capex": "50", "capital_spending": "50", "interest_expense": "50", "cash_unrestricted": "500", "short_term_debt": "100", "long_term_debt": "400", "lease_liabilities_due_12m": "0",
         "total_equity": "5000", "total_assets": "8000", "total_liabilities": "3000", "revenue": "4000"}


def sme(name="Kwun Tong Trading Limited", **intake):
    company = Company(legal_name=name, place_of_registration="Hong Kong", hong_kong_incorporated=True, confirmed_by_user=True)
    answers = dict(staff=20, group_sales_hkd="60000000", owner_guarantee_signed=True, credit_check_consent=True, years_trading="8")
    return make_case(company=company, borrower_type="sme", intake=Intake(**{**answers, **intake}))


def lender(figures, *, case=None, words=None, earlier=(), scale="one", events=(), adjusted=True):
    """figures: the latest year. words: figures in words. earlier: figures of the years before, newest first."""
    case = case or make_case()
    evidence = simple_evidence(case, make_questions("lender"), {name: value for name, value in figures.items() if value is not None}, scale=scale, end=END, adjusted=adjusted)
    evidence.facts += [fact(name, None, case=case, text_value=text, end=END) for name, text in (words or {}).items()]
    for back, year in enumerate(earlier, 1):
        evidence.facts += [fact(name, value, case=case, scale=scale, currency="HKD", end=date(END.year - back, 12, 31)) for name, value in year.items()]
    evidence.facts += events
    return run_rules(evidence)


# ------------------------------------------------------------------ 1. Loans
def test_a_loss_gets_bigger_in_the_downside_case():  # (1)
    base = clean_base(Figures.of({"adjusted_ebitda": "-10", "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0"}))
    from app.rules.lender import strain
    assert strain(base, "downside").ebitda.value == -12


def cover(yearly_cash, terms, **rest):
    base = clean_base(Figures.of({"adjusted_ebitda": yearly_cash, "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "0", **rest.pop("more", {})}))
    from app.rules.lender import strain
    return cover_test(terms, base, strain(base, "base"), excuse_repayments=False, schedule={}, **rest)


def test_t3_of_the_five_million_loan():  # (2)
    loan = lambda months: Terms(D(5000000), D("0.06"), months, 120, 120, None)  # noqa: E731
    assert (cover("1000000", loan(60)).ratio.display, cover("1000000", loan(120)).ratio.display) == ("0.86x", "1.50x")
    changed = cover("1000000", loan(60))
    assert changed.state == "pass" and "120 months" in changed.conditions[0]


def test_a_loan_that_passes_only_at_a_period_that_isnt_allowed_is_refused():  # (2)
    refused = cover("1000000", Terms(D(5000000), D("0.06"), 84, 60, 60, None))
    assert refused.state == "fail" and refused.ratio.display == "0.86x"  # Shown for the 60 months that are allowed
    results = lender({**SOUND, "adjusted_ebitda": "1100000", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "0"}, case=sme(**{**LOAN, "amount": "5000000", "tenor_months": 84}))
    assert results.allowed.verdict == "no_lend" and any("on any schedule" in reason for reason in results.allowed.reasons)


def test_a_shorter_period_is_tried_too():  # (2)
    """A large repayment of other debt in year 5 breaks the longest loans, not a loan of 3 years."""
    schedule = {2: Fig(D(0)), 3: Fig(D(0)), 4: Fig(D(0)), 5: Fig(D(900))}
    base = clean_base(Figures.of({"adjusted_ebitda": "400", "cash_tax": "0", "maintenance_capex": "0", "interest_expense": "0", "principal_due_12m": "0", "short_term_debt": "0", "long_term_debt": "900", "cash_unrestricted": "0"}))
    from app.rules.lender import strain
    found = cover_test(Terms(D(1000), D("0.06"), 60, 60, 60, None), base, strain(base, "base"), excuse_repayments=False, schedule=schedule)
    assert found.state == "pass" and "48 months" in found.conditions[0]


def test_swire_properties_may_refinance_with_a_plan():  # (3)
    figures = {**SOUND, "adjusted_ebitda": "1100", "interest_expense": "300", "short_term_debt": "1500", "long_term_debt": "2000", "cash_unrestricted": "1000", "capital_spending": "600", "total_equity": "16000", "lease_liabilities_due_12m": "10"}
    results = lender(figures, case=sme(**{**LOAN, "amount": "100"}))
    assert results.inputs.cash_cover == "fail" and results.inputs.exception is None and results.ratio("L8").level == "healthy" and D(results.ratio("L16", "downside").value) >= D("1.5")
    assert results.allowed.verdict == "lend_with_conditions" and any("refinancing plan" in text for text in results.allowed.conditions)
    assert any("Repayments to other lenders are left out" in note for note in results.ratio("T3").notes)


TRADER = {**SOUND, "adjusted_ebitda": "300", "cash_tax": "20", "maintenance_capex": "20", "capital_spending": "20", "interest_expense": "60", "short_term_debt": "2000", "long_term_debt": "0", "cash_unrestricted": "100", "inventory": "1500", "receivables": "900", "total_equity": "1000"}


def test_trade_loans_count_with_their_interest_only():  # (4)
    case = sme(**{**LOAN, "amount": "200"})
    named = lender({**TRADER, "trade_loans": "2000", "pledged_stock_and_invoices": "2100"}, case=case)
    assert named.ratio("T3").level == "healthy" and named.allowed.verdict == "lend_with_conditions"  # L17 is still below 1.00x
    beyond = lender({**TRADER, "trade_loans": "2000", "pledged_stock_and_invoices": "1500"}, case=case)
    assert beyond.allowed.verdict == "no_lend"  # HK$500 has nothing behind it, so it is due in year 1


def test_loans_of_an_unknown_type_are_shown_both_ways():  # (5)
    results = lender(TRADER, case=sme(**{**LOAN, "amount": "200"}))
    assert results.ratio("T3").level == "high" and results.ratio("T3", variant="if the short-term loans are trade loans").level == "healthy"
    assert results.allowed.verdict == "lend_with_conditions" and any("loan list" in text for text in results.allowed.conditions)
    homes = lender(TRADER, case=sme(**{**LOAN, "amount": "200"}), words={"sector_evidence": "property developer"})
    assert homes.allowed.verdict == "no_lend"  # Homes for sale are never stock here, and invoices alone aren't goods


def test_lease_payments_count_as_debt_payments():  # (6)
    with_leases = lender({**SOUND, "lease_liabilities_due_12m": "100", "lease_interest": "10"})
    assert D(with_leases.ratio("L1").value) == D(800) / D(50 + 100 + 110)
    assert D(lender(SOUND).ratio("L1").value) == D(800) / D(150)


def test_rent_under_us_rules_is_counted_once():  # (7)
    figures = {**SOUND, "lease_liabilities_due_12m": "100", "lease_liabilities_noncurrent": "300", "operating_lease_cost_in_ebitda": "120"}
    results = lender(figures)
    assert D(results.ratio("L1").value) == D(800) / D(150) and D(results.ratio("L16").value) == D(800) / D(50)
    assert D(results.ratio("L5").value) == D(5)  # Without the leases
    assert D(results.ratio("L4").value) == D(900) / D(1020)  # Debt with the leases, over EBITDA with the rent added back
    assert D(lender(figures | {"operating_lease_cost_in_ebitda": None}, words={"accounting_rules": "US GAAP"}).ratio("L5").value) == D(5)
    assert D(lender(figures | {"operating_lease_cost_in_ebitda": None}, words={"accounting_rules": "HKFRS"}).ratio("L5").value) == D("2.5")


ADVANCE = {**SOUND, "adjusted_ebitda": "200", "cash_tax": "10", "maintenance_capex": "10", "capital_spending": "10", "interest_expense": "20", "short_term_debt": "50", "long_term_debt": "50", "cash_unrestricted": "60", "owner_loans": "400", "total_equity": "300"}


def test_an_owners_loan_is_tested_both_ways():  # (8), like Advance JV: T3 0.55x with it and 1.24x without
    case = sme(**{**LOAN, "amount": "250"})
    results = lender(ADVANCE, case=case, words={"owner_loans_in_debt": "no"})
    assert D(results.ratio("T3").value) < 1 < D(results.ratio("T3", variant=NO_OWNER_LOAN).value)
    assert D(results.ratio("L17").value) < D(results.ratio("L17", variant=NO_OWNER_LOAN).value) and results.ratio("L17", variant=NO_OWNER_LOAN).sets_level is False
    assert results.allowed.verdict == "lend_with_conditions" and any("none of it is repaid until our loan is repaid in full" in text for text in results.allowed.conditions)
    inside = lender({**ADVANCE, "short_term_debt": "450"}, case=case, words={"owner_loans_in_debt": "yes"})
    assert inside.ratio("T3").value == results.ratio("T3").value and inside.ratio("L4").value == results.ratio("L4").value


def test_an_owners_loan_that_changes_nothing_is_only_listed():  # (8)
    results = lender({**SOUND, "owner_loans": "20"}, words={"owner_loans_in_debt": "no"})
    assert results.allowed.verdict == "lend"
    assert [finding.severity for finding in results.findings if finding.code == "L17-owner"] == ["low"]


PLAIN = {name: value for name, value in SOUND.items() if name not in ("adjusted_ebitda",)} | {"operating_profit": "700", "depreciation_amortisation": "200"}


@pytest.mark.parametrize("more, ebitda", [
    ({}, 900), ({"one_off_gains_in_operating_profit": "150"}, 750), ({"one_off_gains": "150"}, 750), ({"one_off_gains": "150", "one_off_gains_in_operating_profit": "0"}, 900),  # (9)
    ({"impairment_losses": "80"}, 980), ({"inventory_write_downs": "80"}, 900), ({"one_off_losses": "80"}, 900), ({"one_off_losses_no_cash": "80"}, 980),  # (10)
])
def test_the_figure_without_one_offs_decides(more, ebitda):
    results = lender({**PLAIN, **more}, adjusted=False)
    assert D(results.ratio("EBITDA").value) == ebitda and D(results.ratio("L16").value) == D(ebitda - 100) / D(50)
    assert (results.ratio("EBITDA", variant="as reported") is not None) == (ebitda != 900)


def test_an_unpaid_tax_charge_adds_a_condition():  # (11)
    figures = {**SOUND, "adjusted_ebitda": "160", "cash_tax": "10", "interest_expense": "50", "capital_spending": "50", "cash_unrestricted": "100", "short_term_debt": "110"}
    results = lender({**figures, "current_tax_charge": "150"})
    assert results.inputs.interest_cover == "pass" and D(results.ratio("L16", variant="with the full tax charge").value) < 1
    assert results.allowed.verdict == "lend_with_conditions" and any("tax still owed" in text for text in results.allowed.conditions)
    assert not any("tax still owed" in text for text in lender({**figures, "current_tax_charge": "10"}).allowed.conditions)


def test_the_rate_rise_applies_to_all_borrowings():  # (12)
    results = lender({**SOUND, "floating_rate_debt": "0"})
    assert D(results.ratio("L16", "downside").value) == (D(900) * D("0.8") - 100) / (D(50) + D(500) * D("0.01"))


def test_no_debt_and_negative_ebitda():  # (13), (14)
    figures = {**SOUND, "adjusted_ebitda": "-100", "operating_profit": "-150", "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "20", "capital_spending": "50"}
    results = lender(figures)
    assert [results.ratio(code).level for code in ("L1", "L16", "L2", "L13")] == ["high"] * 4 and results.inputs.interest_cover == "fail"
    assert any("counts as below 1.00x" in note for note in results.ratio("L16").notes)
    assert results.allowed.verdict == "no_lend"  # L17 is below 1.00x too: 20 of cash against 250 of losses and spending
    assert (results.ratio("L3").level, results.ratio("L4").level) == (None, None)
    richer = lender({**figures, "cash_unrestricted": "5000"})
    assert richer.allowed.verdict == "lend_with_conditions" and next(finding for finding in richer.findings if finding.code == "L16").can_lower is False


def test_no_debt_and_a_profit_is_healthy():  # (13)
    results = lender({**SOUND, "interest_expense": "0", "short_term_debt": "0", "long_term_debt": "0"})
    assert [results.ratio(code).level for code in ("L1", "L16", "L13")] == ["healthy"] * 3 and results.allowed.verdict == "lend"


def test_leverage_with_no_positive_ebitda():  # (14)
    losing = {**SOUND, "adjusted_ebitda": "-10", "cash_unrestricted": "5000"}
    assert (lender(losing).ratio("L3").level, lender(losing).ratio("L4").level) == ("high", "high")  # Also with net cash
    leases = lender({**losing, "short_term_debt": "0", "long_term_debt": "0", "interest_expense": "0", "lease_liabilities_due_12m": "100", "lease_liabilities_noncurrent": "900"})
    assert leases.ratio("L4").level is None and any(finding.code == "L4-risk" and finding.severity == "low" for finding in leases.findings)


def test_hidden_debt_is_high_if_leverage_already_was():  # (15)
    deep = {**SOUND, "adjusted_ebitda": "100", "short_term_debt": "100", "long_term_debt": "900", "cash_unrestricted": "0"}
    assert lender({**deep, "guarantees_given": "700"}).ratio("L15").level == "high"
    assert lender({**SOUND, "guarantees_given": "700"}).ratio("L15").level == "warning"
    assert lender({**SOUND, "guarantees_given": "7000", "total_assets": "20000"}).ratio("L15").level == "high"


@pytest.mark.parametrize("more, cash", [({}, 500), ({"pre_sale_deposits": "200"}, 300), ({"pre_sale_deposits": "900"}, 0), ({"pre_sale_deposits": "900", "pre_sale_cash_included": "150"}, 350), ({"pre_sale_deposits": "900", "pre_sale_cash_included": "0"}, 500)])
def test_buyers_deposits_arent_the_developers_cash(more, cash):  # (16)
    assert clean_base(Figures.of({**SOUND, **more})).cash.value == cash


def test_drawing_on_a_bank_line_costs_interest():  # (17)
    lasts = lambda line, years=None: _lasts(D(100), [D(150), D(100)], D(0), D(line), D("0.10"), years)  # noqa: E731
    # Short by 50 in year 1: 50 / 0.9 = 55.56 is drawn, with its interest. In year 2 another 5.56 / 0.9 = 6.17 is drawn.
    assert lasts(62) and not lasts(61) and not lasts(50)
    assert not lasts(62, 1)  # The line ends after year 1, and 55.56 is due then
    case = sme(**{**LOAN, "amount": "2000"})
    figures = {**SOUND, "adjusted_ebitda": "560", "cash_unrestricted": "0", "interest_expense": "5", "short_term_debt": "60", "long_term_debt": "0", "undrawn_committed_lines": "600"}
    held = lender(figures, case=case)
    assert any("bank lines" in text and "prove the date" in text for text in held.allowed.conditions)


def test_income_that_may_not_last_is_taken_out_once_more():  # (18)
    case = sme(**{**LOAN, "amount": "1500"})
    figures = {**SOUND, "adjusted_ebitda": "700", "cash_unrestricted": "30", "short_term_debt": "10", "long_term_debt": "10", "interest_expense": "5"}
    results = lender({**figures, "income_that_may_not_last": "350"}, case=case)
    assert results.ratio("T3").level == "healthy" and D(results.ratio("T3", variant="without income that may not last").value) < 1
    assert results.allowed.verdict == "lend_with_conditions" and any("replaces the income" in text for text in results.allowed.conditions)
    assert lender(figures, case=case).allowed.verdict == "lend"


@pytest.mark.parametrize("sales, level", [("2000", "healthy"), ("2001", "high")])
def test_sales_to_related_companies(sales, level):  # (19)
    ratio = lender({**SOUND, "related_party_sales": sales}).ratio("L19")
    assert (ratio.level, ratio.capped, ratio.family) == (level, False, "customer_reliance")


def test_the_owner_of_any_unlisted_company_signs_a_guarantee():  # (20)
    large = lambda **words: lender(SOUND, case=sme(staff=400, owner_guarantee_signed=None), words=words).allowed  # noqa: E731
    assert large().verdict == "lend"
    assert any("owner who runs the company" in text for text in large(owner_run="yes").conditions) and any("company that owns it" in text for text in large(owner_run="company").conditions)


def test_a_new_company_is_tested_through_its_parent():  # (21)
    case = sme("New Venture Limited", years_trading="0.5", parent_company="Old Group Limited", parent_guarantee=True, **LOAN)
    evidence = simple_evidence(case, make_questions("lender"), {}, scale="one", end=END, adjusted=False)
    evidence.facts = [fact(name, value, case=case, scale="one", currency="HKD", end=END, company="Old Group Limited") for name, value in SOUND.items()]
    results = run_rules(evidence)
    assert results.ratio("L16").result == "ok" and results.allowed.verdict == "lend_with_conditions" and "Old Group Limited" in results.allowed.conditions[0]
    case.intake.parent_guarantee = None
    assert run_rules(evidence).allowed.verdict == "no_lend"


def test_a_new_holding_company_takes_the_age_of_its_business():  # (22)
    assert classify(Intake(years_trading="0.3", is_new_holding_company=True, business_years_trading="9", staff=10, group_sales_hkd="1000000"), listed=False)[0] == "sme"
    assert classify(Intake(years_trading="0.3"), listed=False)[0] == "new_business"


def test_a_known_figure_over_its_limit_isnt_an_assumption():  # (55)
    assert classify(Intake(staff=63), listed=False) == ("large", [])
    assert classify(Intake(group_sales_hkd="600000000"), listed=False) == ("large", [])
    assert classify(Intake(staff=10), listed=False)[1]


def test_bank_statements_already_include_capital_spending():  # (49)
    case = sme()
    figures = {"bank_receipts_6m": "6000000", "bank_payments_6m": "5400000", "bank_statement_tax_paid": "1", "interest_expense": "300000", "principal_due_12m": "600000", "cash_unrestricted": "2000000"}
    run = lambda more: run_rules(simple_evidence(case, make_questions("lender"), {**figures, **more}, scale="one", adjusted=False, documents={"page_A": document("A", "bank_statements")})).ratio("L17").value  # noqa: E731
    assert run({}) == run({"capital_spending": "9000000"})


def test_money_raised_and_repaid_after_the_year_end():  # (50)
    base = lambda **more: clean_base(Figures.of({**SOUND, **more}))  # noqa: E731
    assert (base(funds_raised_after_year_end="300").cash.value, base(funds_raised_after_year_end="300").borrowings.value) == (800, 800)
    shares = base(funds_raised_after_year_end="300", funds_raised_as_shares="300")
    assert (shares.cash.value, shares.borrowings.value, shares.new_interest) == (800, 500, None)
    assert base(funds_raised_after_year_end="300").new_interest.value == 30  # At the average rate of 10%
    repaid = base(debt_repaid_after_year_end="80")
    assert (repaid.cash.value, repaid.borrowings.value, repaid.principal.value) == (420, 420, 20)


def test_current_trading_is_used_after_a_shutdown():  # (51)
    case = make_case()
    stopped = lambda **more: lender({**SOUND, **more}, case=case, events=[fact("shutdown", None, case=case, text_value="Closed", event_rule="business_stopped", end=END)])  # noqa: E731
    assert D(stopped().ratio("L16").value) < 0
    assert D(stopped(current_trading_ebitda="300").ratio("L16").value) == 4


def test_our_own_loan_is_a_listed_risk():  # (52)
    results = lender({**SOUND, "long_term_debt": "2500", "total_equity": "9000", "cash_unrestricted": "600"}, case=sme(**{**LOAN, "amount": "3500", "tenor_months": 240, "facility_type": "property", "asset_life_months": 600}))
    assert results.ratio("L4", variant=OUR_LOAN).level == "high" and results.ratio("L4").level == "healthy"
    risk = next(finding for finding in results.findings if finding.code == "L4-risk")
    assert risk.severity == "low" and "With our loan added" in risk.summary


# ------------------------------------------------------------------ 2. Banks and insurers
def bank(goal="lender", kind="bank", place="Hong Kong", **intake):
    home = place == "Hong Kong"
    return make_case(goal, name="Example Bank", company=Company(legal_name="Example Bank", stock_code="2388.HK", listed_on_hkex=True, place_of_registration=place, hong_kong_incorporated=home, confirmed_by_user=True), company_type=kind, intake=Intake(**intake))


GOOD_BANK = {"cet1_ratio": "0.15", "cet1_requirement": "0.09", "bad_loan_ratio": "0.01", "cost_to_income": "0.40", "deposits_change_quarter": "0.01", "net_profit": "100", "latest_quarter_profit": "25", "return_on_equity": "0.12", "lcr": "1.5", "nsfr": "1.2"}


def bank_run(change, case=None, earlier=()):
    case = case or bank(cost_of_equity="0.10")
    evidence = simple_evidence(case, make_questions(case.goal), {name: value for name, value in {**GOOD_BANK, **change}.items() if value is not None}, end=END, adjusted=False)
    for back, year in enumerate(earlier, 1):
        evidence.facts += [fact(name, value, case=case, currency="HKD", end=date(END.year - back, 12, 31)) for name, value in year.items()]
    return run_rules(evidence)


def test_a_good_bank_is_lend():
    assert bank_run({}).allowed.verdict == "lend"


@pytest.mark.parametrize("name, figures", [  # (23) Warnings in Capital, Funding and Profitability
    ("PacWest", {"unrealised_bond_losses": "33", "cet1_capital": "100", "uninsured_deposits_share": "0.52", "cost_to_income": "0.51"}),
    ("Western Alliance", {"unrealised_bond_losses": "25", "cet1_capital": "100", "uninsured_deposits_share": "0.55", "cost_to_income": "0.47"}),
])
def test_uninsured_deposits_count_towards_three_warnings(name, figures):
    results = bank_run(figures)
    assert results.allowed.verdict == "lend_with_conditions" and "Warnings in three or more families count as one High" in results.allowed.reasons


def test_an_insurers_one_off_gains_come_out_of_n3():  # (24)
    results = bank_run({"solvency_ratio": "2", "net_profit": "100", "one_off_gains_after_tax": "50"}, bank("equity", "insurer", cost_of_equity="0.10"))
    assert (results.ratio("N3").display, results.ratio("N3").level) == ("-4.0 pts", "high")


@pytest.mark.parametrize("figures, verdict", [({"liquidity_maintenance_ratio": "0.45"}, "lend"), ({"liquidity_maintenance_ratio": "0.24"}, "no_lend"), ({"liquidity_maintenance_ratio": "0.45", "core_funding_ratio": "0.74"}, "no_lend"), ({"liquidity_maintenance_ratio": "0.25", "core_funding_ratio": "0.75"}, "lend")])
def test_smaller_banks_have_their_own_liquidity_minimums(figures, verdict):  # (25)
    results = bank_run({"lcr": None, "nsfr": None, **figures})
    assert results.allowed.verdict == verdict and results.ratio("K2").result == "not_found"


def test_each_bank_has_its_own_legal_minimum():  # (26)
    mainland = bank_run({"cet1_ratio": "0.048"}, bank(place="Beijing, China", cost_of_equity="0.10"))
    assert mainland.allowed.row == "Critical event confirmed" and "5% legal minimum" in mainland.allowed.reasons[0]
    home = bank_run({"cet1_ratio": "0.048"})
    assert home.ratio("K1").level == "high" and home.allowed.verdict == "lend_with_conditions"
    history = History(Figures.of({"cet1_minimum": "0.047"}))
    assert legal_cet1(bank(place="Singapore"), history) == D("0.047") and legal_cet1(bank(), history) == D("0.045")


def test_one_bank_loss_counts_once_for_a_lender():  # (27)
    losing = {"net_profit": "-50", "return_on_equity": "-0.05"}
    results = bank_run(losing)
    assert results.ratio("K7").level == "high" and results.ratio("K6").level == "high" and results.allowed.verdict == "lend_with_conditions"
    assert next(finding for finding in results.findings if finding.code == "K6").severity == "low"
    assert bank_run({**losing, "deposits_change_quarter": "-0.2"}).allowed.verdict == "no_lend"


def test_a_requirement_that_makes_k1_worse_is_listed():  # (58)
    case = bank(cost_of_equity="0.10")
    evidence = simple_evidence(case, make_questions("lender"), {**GOOD_BANK, "cet1_ratio": "0.115"}, end=END, adjusted=False)
    evidence.facts.append(fact("cet1_requirement_next", "0.10", case=case, end=date(2027, 1, 1)))
    results = run_rules(evidence)
    assert results.ratio("K1").level == "healthy" and any(finding.code == "K1-risk" and finding.severity == "low" for finding in results.findings) and results.allowed.verdict == "lend"


# ------------------------------------------------------------------ 3. Shares
def year(end, **values):
    return Figures(f"year to {end}", {name: Fig(D(value), (f"f_{name}_{end}",)) for name, value in values.items()}, "HKD", date(end, 12, 31))


def peers(*ratios, item="peer_pe"):
    return {f"Peer {index}": {item: Fig(D(ratio), (f"p{index}",))} for index, ratio in enumerate(ratios)}


@pytest.mark.parametrize("value, price, expected", [("10.50", "10", "neither"), ("10.52", "10", "neither"), ("10.53", "10", "above"), ("9.9", "10", "below"), ("10.02", "10", "below"), ("10.03", "10", "neither")])
def test_a_value_must_beat_the_price_by_more_than_five_percent(value, price, expected):  # (69)
    assert standing(D(value), D(price)) == expected


def test_a_small_gap_is_a_hold_and_a_larger_one_a_buy():  # (69)
    inputs = lambda agree: VerdictInputs(goal="equity", expected_return="0.10", required_return="0.09", valuation_methods=2, methods_agree=agree, confidence="high")  # noqa: E731
    assert best_verdict(inputs(standing(D("10.50"), D(10)) == "above"), []).verdict == "hold" and best_verdict(inputs(standing(D("10.53"), D(10)) == "above"), []).verdict == "buy"


BANK_SHARE = {"return_on_equity": "0.11", "book_value_per_share": "10", "net_profit": "100"}


def bank_share(price="10", cost="0.06", current=None, **more):
    now = year(2024, **{**BANK_SHARE, **more, **(current or {})})
    return value_shares(History(now, [year(2023, **BANK_SHARE), year(2022, **BANK_SHARE)]), Intake(share_price=price, share_price_currency="HKD", cost_of_equity=cost), financial=True)


def test_fair_price_to_book_never_uses_less_than_eight_percent():  # (28)
    value = bank_share()
    assert value.methods[0].value == D(16) and value.required_return == D("0.08")  # (11% - 3%) / (8% - 3%) x 10
    assert value.methods[0].cases["bear"] == D(10) and value.bear_return is not None  # ROE of 8%
    assert value.methods[0].cases["bull"] == D(22)


def test_one_off_gains_come_out_of_the_share_value():  # (28)
    value = bank_share(one_off_gains_after_tax="50")  # ROE of 5.5% this year, and 11% in the two before: 9.17% on average
    assert value.methods[0].value.quantize(D("0.01")) == D("12.33")
    shown = next(ratio for ratio in value.ratios if ratio.variant == "on reported ROE, with one-off gains")
    assert shown.display == "16.00"


def test_a_bear_roe_of_three_percent_or_less_fails():  # (28)
    low = {"return_on_equity": "0.055", "book_value_per_share": "10", "net_profit": "100"}
    value = value_shares(History(year(2024, **low), [year(2023, **low), year(2022, **low)]), Intake(share_price="4", share_price_currency="HKD", cost_of_equity="0.08"), financial=True)
    assert value.bear_failed and value.bear_return is None and "bear" not in value.methods[0].cases


def test_the_lower_peer_value_is_used():  # (29)
    now = year(2024, earnings_per_share="1", adjusted_ebitda="100", short_term_debt="0", long_term_debt="0", cash_unrestricted="0", shares_diluted="100", operating_cash_flow="1", capital_spending="0")
    both = {f"Peer {index}": {"peer_pe": Fig(D(14)), "peer_ev_ebitda": Fig(D(12))} for index in range(4)}
    value = value_shares(History(now, peers=both), Intake(share_price="10", share_price_currency="HKD", cost_of_equity="0.09"))
    assert value.methods[0].value == 12 and not value.caps_confidence
    apart = {f"Peer {index}": {"peer_pe": Fig(D(14)), "peer_ev_ebitda": Fig(D(5))} for index in range(4)}
    assert "opposite directions" in value_shares(History(now, peers=apart), Intake(share_price="10", share_price_currency="HKD", cost_of_equity="0.09")).caps_confidence[0]


def test_peers_alone_never_fail_the_core_test():  # (71)
    case = make_case("equity", intake=Intake(share_price="30", share_price_currency="HKD", cost_of_equity="0.09"))
    evidence = simple_evidence(case, make_questions("equity"), {"revenue": "100", "earnings_per_share": "1", "net_profit": "10", "operating_cash_flow": "20"}, end=END, adjusted=False)
    evidence.facts += [fact("peer_pe", "10", case=case, company=f"Peer {index}", end=END, id=f"peer{index}") for index in range(4)]
    results = run_rules(evidence)
    assert (results.allowed.verdict, results.allowed.row, results.allowed.missing_information) == ("hold", "Fewer than two valuation methods, or the methods disagree", False)


def test_only_full_years_are_averaged():  # (31)
    full = [year(2024, operating_cash_flow="100", capital_spending="0"), year(2023, operating_cash_flow="40", capital_spending="0"), year(2022, operating_cash_flow="70", capital_spending="0")]
    last_twelve = Figures("last 12 months", {"operating_cash_flow": Fig(D(400)), "capital_spending": Fig(D(0))}, "HKD", date(2024, 12, 31), date(2025, 6, 30))
    cash, averaged = starting_cash(History(last_twelve, full[1:], full_year=full[0]))
    assert averaged and cash.value == 70 and any("last 12 months gave 400" in note for note in cash.notes)


def casino(price="25", closed=True):
    """A business closed by the authorities in the oldest of the three years."""
    common = dict(capital_spending="0", lease_payments="0", working_capital_change="0", short_term_debt="0", long_term_debt="0", cash_unrestricted="0", shares_diluted="100")
    years = [year(2024, operating_cash_flow="260", revenue="1000", **common), year(2023, operating_cash_flow="100", revenue="950", **common), year(2022, operating_cash_flow="-250", revenue="300", **common)]
    return value_shares(History(years[0], years[1:], closed_years={date(2022, 12, 31)} if closed else set()), Intake(share_price=price, share_price_currency="HKD", cost_of_equity="0.09"))


def test_galaxy_is_a_hold_because_of_the_closed_year():  # (32)
    value = casino()
    assert value.expected_return < 0 and value.hold_because and "2022" in value.hold_because
    assert casino(closed=False).hold_because is None
    case = make_case("equity")
    inputs = VerdictInputs(goal="equity", expected_return=str(value.expected_return), required_return="0.09", valuation_methods=1, second_look=value.hold_because, confidence="high")
    assert best_verdict(inputs, []).verdict == "hold" and best_verdict(inputs.model_copy(update={"second_look": None}), []).verdict == "sell" and case


def builder(profit="60", price="9"):
    common = dict(operating_cash_flow="100", capital_spending="90", depreciation_amortisation="50", lease_payments="0", working_capital_change="0", net_profit=profit)
    now = year(2024, revenue="1100", short_term_debt="0", long_term_debt="0", cash_unrestricted="0", shares_diluted="100", **common)
    return value_shares(History(now, [year(2023, revenue="1000", **common), year(2022, revenue="900", **common)]), Intake(share_price=price, share_price_currency="HKD", cost_of_equity="0.08"))


def test_the_second_look_for_a_company_that_is_still_building():  # (72)
    value, percent = builder(), lambda rate: (rate * 100).quantize(D("0.1"))
    assert (value.methods[0].value.quantize(D("0.01")), percent(value.expected_return)) == (D("2.80"), D("-26.9"))
    assert (value.dcf["second_look_value"].quantize(D("0.01")), percent(value.dcf["second_look_return"])) == (D("10.30"), D("12.9"))
    assert value.second_look and value.methods[0].value.quantize(D("0.01")) == D("2.80") and len(value.methods) == 1  # Never a second method
    inputs = VerdictInputs(goal="equity", expected_return=str(value.expected_return), required_return="0.08", valuation_methods=1, second_look=value.second_look, confidence="high")
    assert best_verdict(inputs, []).verdict == "hold"
    assert builder(profit="-5").second_look is None  # A net loss in the latest year: Sell


def life_insurer(price, life=True, operating=True):
    rows = lambda: {"return_on_equity": "0.06", "book_value_per_share": "50", "net_profit": "60", "total_equity": "1000", **({"insurer_operating_profit_after_tax": "140"} if operating else {})}  # noqa: E731
    return value_shares(History(year(2024, **rows()), [year(2023, **rows()), year(2022, **rows())], words={"life_insurer": ("yes", "x")} if life else {}), Intake(share_price=price, share_price_currency="HKD", cost_of_equity="0.08"), financial=True)


def test_aia_gets_a_second_look_before_a_sell():  # (63), (68)
    value = life_insurer("60")
    assert value.methods[0].value == 30 and value.expected_return < 0 and "life insurer" in value.second_look  # 14% instead of 6%
    assert any("second look" in text for text in value.caps_confidence)
    assert life_insurer("60", life=False).second_look is None and life_insurer("60", operating=False).second_look is None and life_insurer("900").second_look is None


def test_the_target_price_of_the_example():  # (46)
    now = year(2024, dividend_per_share="0.40", earnings_per_share="1", book_value_per_share="10", return_on_equity="0.1056", net_profit="1")
    history = History(now, [year(2023, return_on_equity="0.1056", net_profit="1"), year(2022, return_on_equity="0.1056", net_profit="1")], peers=peers("1.3", "1.3", "1.3", "1.3", item="peer_price_to_book"))
    target = value_shares(history, Intake(share_price="10", share_price_currency="HKD", cost_of_equity="0.09"), financial=True).target
    assert (target["kind"], target["price"], target["method"]) == ("single", "11.36", "Fair price-to-book") and target["difference"] == ["0.1364"]  # From the lower value, HK$12.60
    assert set(target["cases"]) == {"bear", "base", "bull"} and target["cases"]["base"] == "11.36"


def test_a_target_says_why_there_is_none_or_a_range():  # (46)
    unpriced = value_shares(History(year(2024, earnings_per_share="1")), Intake())
    assert unpriced.target == {"kind": "none", "reason": "No usable share price was found"} and not unpriced.agree
    assert builder().target == {"kind": "none", "reason": "Fewer than two valuation methods could be used"}
    split = value_shares(History(year(2024, return_on_equity="0.12", book_value_per_share="10", net_profit="1"), peers=peers("0.5", "0.5", "0.5", "0.5", item="peer_price_to_book")), Intake(share_price="10", share_price_currency="HKD", cost_of_equity="0.09"), financial=True)
    assert split.target["kind"] == "range" and D(split.target["low"]) < 10 < D(split.target["high"])
    assert "suspended" in value_shares(History(year(2024, return_on_equity="0.12", book_value_per_share="10")), Intake(share_price="10", cost_of_equity="0.09"), financial=True, suspended=True).target["reason"]


# ------------------------------------------------------------------ 4. Start-ups
def startup(values, before=None, **intake):
    return {ratio.code: ratio for ratio in startup_ratios(History(Figures.of(values), [Figures.of(before)] if before else []), Intake(**intake))}


def test_the_latest_quarters_sales():  # (34)
    fall = startup({"quarter_revenue": "93", "quarter_revenue_prior_year": "100"})["S9"]
    assert (fall.display, fall.level, fall.family) == ("-7.0%", "warning", "growth") and fall.warnings_count is False
    assert startup({"quarter_revenue": "100", "quarter_revenue_prior_year": "100"})["S9"].level == "healthy" and startup({"quarter_revenue": "93", "quarter_revenue_prior_year": "0"})["S9"].result == "not_meaningful"


def test_two_quarters_are_matched_by_their_dates():  # (34)
    case, september = make_case("startup"), date(2026, 9, 30)
    quarter = lambda item, value, end: fact(item, value, case=case, start=date(end.year, end.month - 2, 1), end=end)  # noqa: E731
    facts = [fact("revenue", "400", case=case), quarter("quarter_revenue", "93", september), quarter("quarter_revenue_prior_year", "100", date(2025, 9, 30)), quarter("quarter_revenue_prior_year", "50", date(2025, 6, 30))]
    history = build_history(facts, {item.id: SourceInfo("A") for item in facts}, case.company.legal_name)
    assert (history.current.get("quarter_revenue").value, history.current.get("quarter_revenue_prior_year").value) == (93000000, 100000000)


def test_startup_ratios_with_nothing_to_divide_by():  # (56)
    found = startup({"gross_margin": "-0.1", "sales_marketing_spend": "10", "new_customers": "5", "monthly_revenue_per_customer": "3", "monthly_churn": "0.05"})
    assert (found["S3"].level, found["S4"].result, found["S4"].level) == ("high", "not_meaningful", None)
    empty = startup({"cash_balance": "100", "customer_prepayments": "150", "monthly_net_burn": "10", "fixed_commitments": "500"})
    assert (empty["S6"].level, empty["S6"].capped, empty["S6"].result) == ("warning", True, "not_meaningful")


def test_a_preference_is_never_more_than_what_is_left():  # (57)
    assert (preference_payout(D(100), D("0.2"), D(300)), preference_payout(D(100), D("0.2"), D(300), D(60)), preference_payout(D(100), D("0.2"), D(300), D(-5))) == (100, 60, 0)


def test_high_findings_alone_stop_a_public_offer():  # (33)
    case = make_case("startup", name="Example Labs", company=Company(legal_name="Example Labs", hong_kong_incorporated=True), intake=Intake(public_offer=True))
    figures = {"net_profit": "-10", "operating_profit": "-8", "revenue": "100", "earnings_per_share": "-1", "dividend_per_share": "0.5", "shares_outstanding": "200", "short_term_debt": "100", "long_term_debt": "50", "cash_unrestricted": "10", "interest_expense": "20", "depreciation_amortisation": "1"}
    evidence = simple_evidence(case, make_questions("startup"), figures, end=END, adjusted=False)
    evidence.facts.append(fact("shares_outstanding", "100", case=case, end=date(2023, 12, 31)))
    results = run_rules(evidence)
    assert results.inputs.public_offer_limit == "dont_invest" and results.allowed.verdict == "dont_invest"
    assert not [finding for finding in results.findings if finding.code in ("L2", "E6")]  # They count only in the listed share test


def test_preferred_shares_that_convert_arent_dilution():  # (35)
    from app.rules.equity import equity_ratios
    history = History(year(2024, shares_outstanding="300", convertible_preferred_share_count="0"), [year(2023, shares_outstanding="100", convertible_preferred_share_count="190")])
    dilution = lambda offer: next(ratio for ratio in equity_ratios(history, Intake(public_offer=offer)) if ratio.code == "E6").level  # noqa: E731
    assert (dilution(True), dilution(None)) == ("healthy", "high")


def test_the_industry_beta_is_adjusted_for_debt_at_a_public_offer():  # (36)
    from app.rules.equity import cost_of_equity
    figures = dict(risk_free_rate="0.04", equity_risk_premium="0.05", industry_unlevered_beta="1.2", beta="0.3", tax_rate="0.25", short_term_debt="0", long_term_debt="200", shares_outstanding="100")
    offer = cost_of_equity(History(year(2024, **figures)), Intake(public_offer=True, share_price="10", share_price_currency="HKD"))
    assert offer.value == D("0.04") + D("1.2") * (1 + D("0.75") * D("0.2")) * D("0.05") and offer.estimate
    assert cost_of_equity(History(year(2024, **figures)), Intake(share_price="10")).value == D("0.055")


# ------------------------------------------------------------------ 5. Events and sector levels
def news(code, *, figures=None, tier="A", kind="regulator_record", goal="lender", text="It happened", end=None, earlier=(), more=(), words=None):
    case = make_case(goal)
    evidence = simple_evidence(case, make_questions(goal), {**SOUND, **(figures or {})}, scale="one", end=END)
    for back, before in enumerate(earlier, 1):
        evidence.facts += [fact(name, value, case=case, scale="one", currency="HKD", end=date(END.year - back, 12, 31)) for name, value in before.items()]
    evidence.facts += [fact("event", None, case=case, page="page_N", text_value=text, event_rule=code, end=end), *[make(case) for make in more], *[fact(name, None, case=case, text_value=value, end=END) for name, value in (words or {}).items()]]
    evidence.documents["page_N"] = document(tier, kind)
    results = run_rules(evidence)
    return next(finding for finding in results.findings if finding.code == code), results


@pytest.mark.parametrize("code, severity", [("investigation", "high"), ("inspection", "medium"), ("former_manager_investigation", "medium"), ("fine", "high"), ("fine_serious", "high"), ("fine_closed", "medium"), ("rating_cut", "medium"), ("founder_deal", "high")])
def test_the_levels_of_events(code, severity):  # (37), (38), (40), (41), (65)
    finding, results = news(code)
    assert finding.severity == severity and results.allowed.verdict == ("lend_with_conditions" if severity == "high" else "lend")


PROFITS = dict(figures={"pre_tax_profit": "1000"}, earlier=({"pre_tax_profit": "1100", "revenue": "1"}, {"pre_tax_profit": "900", "revenue": "1"}))


@pytest.mark.parametrize("amount, text, severity", [("50", "Fined for late filing", "medium"), ("51", "Fined for late filing", "high"), (None, "Fined for late filing", "high"), ("10", "Fined for weak anti-money laundering checks", "high"), ("10", "Fined, and its licence was suspended", "high")])
def test_the_size_test_for_an_open_fine(amount, text, severity):  # (67)
    figures = {**PROFITS["figures"], **({"fines_last_12_months_and_open": amount} if amount else {})}
    assert news("fine", figures=figures, earlier=PROFITS["earlier"], text=text)[0].severity == severity


def test_a_small_reported_fine_doesnt_hold_the_case_up():  # (67)
    figures = {**PROFITS["figures"], "fines_last_12_months_and_open": "50"}
    assert news("fine", figures=figures, earlier=PROFITS["earlier"], tier="C", kind="news")[1].allowed.verdict == "lend"
    assert news("fine", tier="C", kind="news")[1].allowed.verdict == "no_lend_for_now"
    assert news("fine", figures={"pre_tax_profit": "-10", "fines_last_12_months_and_open": "1"})[0].severity == "high"


def test_a_fine_that_isnt_provided_for_is_a_use_of_cash():  # (38)
    assert D(lender({**SOUND, "fines_unpaid": "100"}).ratio("L17").value) < D(lender(SOUND).ratio("L17").value)


WAIVED = [lambda case: fact("waived_limit_before", "4.0", case=case, text_value="at most: net debt / EBITDA", end=None, id="old"), lambda case: fact("waived_limit_latest_figure", "3.1", case=case, text_value="at most: net debt / EBITDA", end=None, id="new")]


@pytest.mark.parametrize("more, words, figures, severity", [
    (WAIVED, {"covenants_met_after_waiver": "yes"}, {}, "medium"),  # Las Vegas Sands
    (WAIVED, {}, {}, "high"), (WAIVED[1:], {"covenants_met_after_waiver": "yes"}, {}, "high"),  # An old limit isn't known
    ([WAIVED[0], lambda case: fact("waived_limit_latest_figure", "4.2", case=case, text_value="at most: net debt / EBITDA", end=None, id="new")], {"covenants_met_after_waiver": "yes"}, {}, "high"),
    (WAIVED, {"covenants_met_after_waiver": "yes"}, {"adjusted_ebitda": "120"}, "high"),  # L16 is below 1.00x
    ([*WAIVED, lambda case: fact("again", None, case=case, text_value="Asked for a new waiver", event_rule="waiver_request", end=None)], {"covenants_met_after_waiver": "yes"}, {}, "high"),
])
def test_an_ended_waiver(more, words, figures, severity):  # (39), (73)
    assert news("waiver_ended", more=more, words=words, figures=figures, end=date(2026, 6, 30))[0].severity == severity


def test_a_waiver_stops_counting_after_twelve_months():  # (39)
    assert news("waiver_ended", end=date(2025, 6, 30))[0].severity == "low"  # The case is of December 2026


def test_a_routine_renewal_is_only_listed():  # (39), (74)
    tight = {"short_term_debt": "2500", "long_term_debt": "0"}
    assert news("loan_renewed")[0].severity == "low"
    finding, results = news("loan_renewed", figures={**tight, "renewed_loan_amount": "2400"})
    assert finding.severity == "low" and results.ratio("L17").level == "high"  # The L17 that sets a level doesn't change
    assert news("loan_renewed", figures=tight)[0].severity == "high"
    assert news("loan_renewed", more=[lambda case: fact("ask", None, case=case, text_value="Asked for a waiver", event_rule="waiver_request", end=None)])[0].severity == "high"


def test_a_document_decides_the_sector_level():  # (43)
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.case.intake.sector = "Data centres with long contracts"
    assert run_rules(evidence).ratio("L3").level == "high"  # What the user typed isn't proof
    evidence.facts.append(fact("sector_evidence", None, case=evidence.case, text_value="Data centres, with customer contracts of 6 to 10 years"))
    results = run_rules(evidence)
    assert (results.ratio("L3").level, results.ratio("L3").level_source, results.ratio("L4").level) == ("warning", "sector", "high") and any("By the general limits it would be High" in note for note in results.ratio("L3").notes)


# ------------------------------------------------------------------ 6. What the report must show
def test_how_a_decision_is_written():  # (44), (45)
    assert headline("equity", "buy", loan_request=False) == "Analysis result: Buy"
    assert headline("lender", "lend", loan_request=False) == "Analysis result: Lend (covers the borrower only, not a specific loan)"
    loan, share = disclosure("lender", "ICBC"), disclosure("equity", "ICBC", target=True)
    assert "on ICBC with our own AI agent" in loan and "not an offer or approval of a loan" in loan and "target range" not in loan
    assert "buy or sell any security" in share and share.endswith("should be treated as an illustration.") and "target" not in disclosure("equity", "ICBC")


def test_with_conditions_always_names_one_that_can_be_checked():  # (47)
    results = lender({**SOUND, "total_liabilities": "7000"})
    assert results.allowed.verdict == "lend_with_conditions"
    text = next(text for text in results.allowed.conditions if "liabilities to assets" in text)
    assert "70.0% or less" in text and str(results.inputs.check_by) in text and "our own choice" in text
    event = news("executive_exit")[1].allowed
    assert any("official document" in text and "our own choice" in text for text in event.conditions)


def test_nothing_waits_for_a_reviewer_any_more():  # (48)
    assert config()["awaiting_confirmation"] == {} and config()["rule_version"] == 13


# ------------------------------------------------------------------ 8. Associates, L9
CKI = {**SOUND, "adjusted_ebitda": "200", "cash_tax": "10", "maintenance_capex": "50", "capital_spending": "50", "interest_expense": "190", "cash_unrestricted": "800", "short_term_debt": "1100", "long_term_debt": "3000", "total_equity": "20000", "total_assets": "26000", "total_liabilities": "6000"}


def group(now, before, oldest, paid=("0", "0", "0"), **more):
    rows = [{"associate_dividends_received": dividend, "paid_into_associates": money} for dividend, money in zip((now, before, oldest), paid)]
    return lender({**CKI, **rows[0], **more.pop("figures", {})}, earlier=[{**row, "revenue": "1"} for row in rows[1:]], **more)


def test_ck_infrastructure_gets_a_second_run_with_its_dividends():  # (62)
    results = group("1100", "1100", "1100")
    assert (results.inputs.interest_cover, results.inputs.cash_cover) == ("fail", "fail")
    assert D(results.ratio("L16", variant="with cash dividends from associates and joint ventures").value) > 6
    assert results.allowed.verdict == "lend_with_conditions" and any("list of the dividends" in text for text in results.allowed.conditions)
    assert lender(CKI).allowed.verdict == "no_lend"


def test_road_king_still_fails_with_its_dividends():  # (62)
    assert group("30", "30", "30").allowed.verdict == "no_lend"


@pytest.mark.parametrize("change", [dict(oldest="0"), dict(paid=("4000", "0", "0")), dict(words={"associate_dividends_at_risk": "yes, one has stopped its dividend"})])
def test_the_limits_on_which_dividends_count(change):  # (62)
    results = group("1100", "1100", change.pop("oldest", "1100"), **change)
    assert results.allowed.verdict == "no_lend" and any("can't rescue the core test" in note for note in results.inputs.notes)


def test_the_lower_of_the_latest_year_and_the_average_counts():  # (62)
    rows = [year(end, associate_dividends_received=amount, paid_into_associates="0") for end, amount in ((2024, "300"), (2023, "90"), (2022, "60"))]
    assert lasting_dividends(History(rows[0], rows[1:]), []).value == 150


def test_customers_advances_are_left_out_of_l9():  # (64)
    results = lender({**SOUND, "total_assets": "8000", "total_liabilities": "5800", "customer_advances": "2000"})
    assert (results.ratio("L9").display, results.ratio("L9").level, results.ratio("L9", variant="plain, with customers' advances").display) == ("63.3%", "warning", "72.5%")
    assert lender({**SOUND, "customer_advances": "8000"}).ratio("L9").level == "high"


# ------------------------------------------------------------------ 9. One loss counts once, owners' lines
def loss(now, before, **figures):
    """A listed company with an operating loss: now and before are its margins in the last two years."""
    case = make_case("equity")
    common = {"revenue": "1000", "cash_unrestricted": "400", "short_term_debt": "0", "long_term_debt": "0", "interest_expense": "10", "depreciation_amortisation": "10", "maintenance_capex": "5", "cash_tax": "0", "capital_spending": "10", "total_equity": "900", "tax_rate": "0.2", "wacc": "0.09"}
    evidence = simple_evidence(case, make_questions("equity"), {**common, "operating_profit": str(int(D(now) * 1000)), **figures}, scale="one", end=END, adjusted=False)
    evidence.facts += [fact(name, value, case=case, scale="one", currency="HKD", end=date(2023, 12, 31)) for name, value in {**common, "operating_profit": str(int(D(before) * 1000))}.items()]
    return run_rules(evidence)


def test_one_operating_loss_counts_once():  # (66)
    smaller = loss("-0.10", "-0.20")
    assert smaller.ratio("L16").level == smaller.ratio("E9").level == "high"  # Each keeps its own level
    assert count_high(smaller.findings, smaller.inputs.one_loss)[1] == 1 and smaller.allowed.verdict == "hold"
    grown = loss("-0.25", "-0.20")
    assert grown.inputs.one_loss == [] and grown.allowed.verdict == "sell"
    assert loss("-0.10", "-0.20", short_term_debt="50").inputs.one_loss == []  # It has loans


def test_a_newer_part_year_must_show_a_smaller_loss_too():  # (66)
    case = make_case("equity")

    def run(now, before):
        evidence = simple_evidence(case, make_questions("equity"), {}, end=END, adjusted=False)
        evidence.facts = []
        for end, start, profit in ((END, date(2024, 1, 1), "-100"), (date(2023, 12, 31), date(2023, 1, 1), "-200"), (date(2025, 6, 30), date(2025, 1, 1), now), (date(2024, 6, 30), date(2024, 1, 1), before)):
            for item, value in (("operating_profit", profit), ("revenue", "1000")):
                if value is not None:
                    evidence.facts.append(fact(item, value, case=case, scale="one", currency="HKD", start=start, end=end))
        from app.rules.engine import _loss_got_smaller
        return _loss_got_smaller(run_rules(evidence).history)
    assert run("-40", "-60") and not run("-70", "-60") and not run("-40", None)


def test_one_net_loss_counts_once_for_a_share():  # (66)
    losing = {"net_profit": "-50", "return_on_equity": "-0.05", "solvency_ratio": "2", "earnings_per_share": "-1", "dividend_per_share": "0.2"}
    run = lambda before: bank_run(losing, bank("equity", "insurer", cost_of_equity="0.10"), earlier=[{"net_profit": before}])  # noqa: E731
    assert run("80").inputs.one_loss == [["dividends", "insurer_profitability"]] and count_high(run("80").findings, run("80").inputs.one_loss)[1] == 1
    assert run("-80").inputs.one_loss == [] and count_high(run("-80").findings)[1] == 2


def test_a_family_with_another_cause_counts_by_itself():  # (66)
    make = lambda code, family: Finding(id=code, source_type="ratio", source_id=code, code=code, family=family, severity="high", severity_after="high", summary=code)  # noqa: E731
    both = [make("E4", "dividends"), make("N3", "insurer_profitability")]
    assert count_high(both, [["dividends", "insurer_profitability"]])[1] == 1 and count_high([*both, make("L3", "debt_load")], [["dividends", "insurer_profitability"]])[1] == 2


def test_an_owners_promise_isnt_a_bank_line():  # (70)
    results = lender({**SOUND, "undrawn_owner_loan": "900"})
    assert results.ratio("L17").value == lender(SOUND).ratio("L17").value and D(results.ratio("L17", variant=OWNER_LINE).value) > D(results.ratio("L17").value)
    assert results.ratio("L5", variant=OWNER_LINE).sets_level is False


# ------------------------------------------------------------------ names and lists
def test_every_new_name_is_known_and_asked_for():
    known = figure_names()
    asked = {name for goal in ("lender", "equity", "startup") for rule in checklist(goal) for kind in ("ordinary", "bank", "insurer") for name in figures_for(rule, kind)}
    assert asked <= set(known) and {name for name, rule in known.items() if rule.get("rare")} <= asked
    assert all(len(rule["text"]) > 5 for rule in event_rules().values())


def test_loan_terms_use_the_average_rate_and_the_shorter_limit():
    base = clean_base(Figures.of(SOUND))
    terms = loan_terms(Intake(facility_type="equipment", asset_life_months=48), "sme", base, Fig(D(100)))
    assert terms.rate == D("0.1") and terms.limit() == 47 and terms.limit(guarantee=True) == 47
    assert covers(base)["L16"] == 16 and Evidence
