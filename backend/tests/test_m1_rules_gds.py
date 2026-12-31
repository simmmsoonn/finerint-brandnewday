"""Gate 1(a) and (b): GDS 2025 against Finance Reference A13.1, and the real loan covenants of A13.4."""
from datetime import date
from decimal import Decimal

import pytest

from app.rules.engine import run_rules
from app.rules.figures import D, Fig
from app.rules.lender import Covenant, test_covenant as covenant_test
from app.rules.verdict import count_high, label, step

from .builders import document, fact, gds_evidence
from .conftest import make_case, make_questions


@pytest.fixture(scope="module")
def gds():
    return run_rules(gds_evidence(make_case(), make_questions("lender")))


@pytest.mark.parametrize("code, variant, shown, level", [
    ("L1", "main", "0.28x", "high"),
    ("L1", "without the maintenance capex estimate", "0.93x", "high"),
    ("L2", "main", "-0.03x", "high"),
    ("L2", "before impairment", "0.92x", "high"),
    ("L3", "main", "6.15x", "high"),
    ("L3", "unadjusted", "9.76x", "high"),
    ("L4", "main", "8.80x", "high"),
    ("L5", "main", "3.92x", "healthy"),  # 3.81x with operating leases, which A13.1 still shows. Rent is already off EBITDA, so A3.3 leaves them out,
    ("L6", "main", "2.60x", "healthy"),
    ("L8", "main", "124.5%", "high"),
    ("L9", "main", "65.3%", "warning"),
    ("L13", "main", "3.31x", "healthy"),
    ("L16", "main", "0.90x", "high"),
    ("L17", "main", "2.13x", "healthy"),
])
def test_a13_1_lender_ratios(gds, code, variant, shown, level):
    ratio = gds.ratio(code, variant=variant)
    assert (ratio.display, ratio.level) == (shown, level)


def test_a13_1_base_amounts(gds):
    # Total debt 46,210.5; net debt 31,904.5 before leases and 33,218.1 with them.
    assert D(gds.ratio("L3").value) == Decimal("33218100000") / Decimal("5403500000")
    assert D(gds.ratio("L4").value) == Decimal("47524100000") / Decimal("5403500000")


def test_l1_estimates_are_labelled_and_cite_their_inputs(gds):
    ratio = gds.ratio("L1")
    assert ratio.estimate
    text = " ".join(ratio.notes)
    assert "Maintenance capex estimated as depreciation" in text and "Total short-term debt used as principal due" in text and "Tax expense used" in text
    assert len(ratio.input_fact_ids) >= 5


def test_maintenance_capex_never_exceeds_total_capex():
    case = make_case()
    lower = run_rules(gds_evidence(case, make_questions("lender"), capital_spending="1000"))
    assert D(lower.ratio("L16").value) == (Decimal("5403.5") - Decimal("469.7") - 1000) / Decimal("1634.9")


def test_maintenance_capex_is_not_guessed_from_total_capex():
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.facts = [item for item in evidence.facts if item.item != "depreciation_amortisation"]
    results = run_rules(evidence)
    assert results.ratio("L16").result == "not_found" and results.allowed.verdict == "no_lend_for_now"


def test_sector_level_is_shown_beside_the_general_level():
    case = make_case()
    case.intake.sector = "Data centres with long contracts"
    results = run_rules(gds_evidence(case, make_questions("lender")))
    assert (results.ratio("L3").level, results.ratio("L3").sector_level) == ("high", "warning")
    assert (results.ratio("L4").level, results.ratio("L4").sector_level) == ("high", "high")
    assert results.ratio("L13").sector_level == "healthy"


def test_stress_cases_match_a13_7(gds):
    assert (gds.ratio("L16", "downside").display, gds.ratio("L17", "downside").display) == ("0.19x", "1.94x")
    assert D(gds.ratio("L16", "severe").value) < D(gds.ratio("L16", "downside").value)


def test_three_high_families_still_give_lend_with_conditions(gds):
    families, count = count_high(gds.findings)
    assert families == ["debt_load", "interest_cover", "repayment"] and count == 3
    assert gds.allowed.verdict == "lend_with_conditions"
    assert gds.allowed.row == "Core test is borderline"
    assert label("lender", gds.allowed.verdict) == "Lend with conditions"
    assert step("lender", gds.allowed.verdict) == "Send with conditions"


def test_a_failed_core_test_can_never_be_lowered(gds):
    """PRD 1.11, 7.3: L16 is a core test and fails at 0.90x. L1 isn't one any more."""
    lowered = {finding.code: finding.can_lower for finding in gds.findings if finding.source_type == "ratio"}
    assert lowered["L16"] is False and lowered["L1"] is True and lowered["L3"] is True


def test_a13_1_equity_ratios():
    results = run_rules(gds_evidence(make_case("equity"), make_questions("equity")))
    assert (results.ratio("E1").display, results.ratio("E1").level) == ("3.51x", "healthy")
    assert (results.ratio("E3").display, results.ratio("E3").level, results.ratio("E3").capped) == ("165.4%", "warning", True)
    assert results.ratio("E1", variant="without one-offs").display == "21.50x"
    assert results.ratio("FCF").display == "-1,245,300,000.00"
    assert results.ratio("GROWTH").display == "10.8%"
    assert results.ratio("MARGIN").display == "47.3%"


def test_pre_tax_profit_includes_associates_like_the_reference():
    """Seen live: the 20-F's own line is "before income taxes and share of results of equity method investees", RMB 713 million."""
    results = run_rules(gds_evidence(make_case("equity"), make_questions("equity"), pre_tax_profit="713.151"))
    assert results.ratio("E3").display == "165.4%" and any("net profit + tax" in note for note in results.ratio("E3").notes)
    same = run_rules(gds_evidence(make_case("equity"), make_questions("equity"), pre_tax_profit="1429.1"))
    assert same.ratio("E3").display == "165.4%" and not any("net profit + tax" in note for note in same.ratio("E3").notes)


PARTS = {"short_term_borrowings": "2951.734", "long_term_borrowings": "23363.213", "finance_leases_current": "697.142", "finance_leases_noncurrent": "7053.979", "convertible_bonds_noncurrent": "12144.371"}


@pytest.mark.parametrize("change, note", [
    ({**PARTS, "short_term_debt": None, "long_term_debt": None}, "added up from its balance sheet lines"),
    ({**PARTS, "short_term_debt": "2951.734", "long_term_debt": "23363.213"}, "leaves out leases or bonds"),  # What a live run really saved
    ({"short_term_debt": "2951.734", "long_term_debt": "23363.213", "total_debt_reported": "46210.4"}, "own total debt is used"),
    ({**PARTS, "total_debt_reported": "46210.4"}, None),
])
def test_debt_is_never_understated_by_missing_leases_or_bonds(change, note):
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.facts = [item for item in evidence.facts if item.item not in change] + [fact(item, value, case=evidence.case) for item, value in change.items() if value]
    ratio = run_rules(evidence).ratio("L4")
    assert ratio.display == "8.80x"
    assert note is None or any(note in text for text in ratio.notes), ratio.notes


def test_net_investing_cash_is_never_capital_spending():
    """Seen live: RMB 3,040 million of net investing cash lowered maintenance capex, and L16 looked like a pass at 1.07x."""
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.documents["page_B"] = document("B", "results_announcement")
    evidence.facts = [item for item in evidence.facts if item.item != "capital_spending"]
    for value, page, quote in (("3039.999", "page_A", "Net cash used in investing activities from continuing operations | (3,039,999)"), ("4610.594", "page_B", "Purchase of property and equipment and land use rights | (4,610,594)")):
        evidence.facts.append(fact("capital_spending", value, case=evidence.case, page=page, id=f"fact_{value}").model_copy(update={"quote": quote}))
    assert run_rules(evidence).ratio("L16").display == "0.90x"


NOTE_11 = [  # What one live run stored: the results announcement, and a note of the annual report that splits borrowings in another way
    ("short_term_borrowings", "2951.7", "B", "comprised of short-term borrowings and the current portion of long-term borrowings of RMB2,951.7 million"),
    ("short_term_borrowings", "411.402", "A", "Short-term borrowings | 1,798,531 | 411,402"),
    ("long_term_borrowings", "23363.2", "B", "comprised of long-term borrowings (excluding current portion) of RMB23,363.2 million"),
    ("long_term_borrowings", "25903.545", "A", "Secured long-term borrowings | 24,418,360 | 25,648,559 24,449,103 | 25,903,545"),
    ("finance_leases_current", "697.1", "B", "x" * 9), ("finance_leases_noncurrent", "7054.0", "B", "x" * 9), ("convertible_bonds_noncurrent", "12144.4", "B", "x" * 9)]


@pytest.mark.parametrize("left_out, totals", [
    ((), {"short_term_debt": "3648.9", "long_term_debt": "42561.6", "total_debt_reported": "46210.4"}),  # As it was: L4 came out at 9.27x
    ((), {"total_debt_reported": "46210.4"}), ((), {}),  # The right rows are enough
    (("23363.2", "2951.7"), {"short_term_debt": "3648.9", "long_term_debt": "42561.6", "total_debt_reported": "46210.4"}),  # Only the wrong rows, but the totals agree
])
def test_the_part_due_this_year_is_never_counted_twice(left_out, totals):
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.facts = [item for item in evidence.facts if item.item not in ("short_term_debt", "long_term_debt")] + [fact(item, value, case=evidence.case) for item, value in totals.items()]
    evidence.documents["page_B"] = document("B", "results_announcement")
    evidence.facts += [fact(item, value, case=evidence.case, page=f"page_{tier}", id=f"fact_{item}_{value}").model_copy(update={"quote": quote}) for item, value, tier, quote in NOTE_11 if value not in left_out]
    results = run_rules(evidence)
    assert (results.ratio("L4").display, results.ratio("L3").display, results.ratio("L5").display) == ("8.80x", "6.15x", "3.92x")


def test_totals_that_agree_but_leave_out_the_bonds_are_not_believed():
    """Bank loans alone can add up to "total borrowings" too. Leases and bonds would then be hidden."""
    change = {**PARTS, "short_term_debt": "2951.734", "long_term_debt": "23363.213", "total_debt_reported": "26314.947"}
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.facts = [item for item in evidence.facts if item.item not in change] + [fact(item, value, case=evidence.case) for item, value in change.items()]
    ratio = run_rules(evidence).ratio("L4")
    assert ratio.display == "8.80x" and any("more than the company's own total" in note for note in ratio.notes)


# ------------------------------------------------------------------ (b) covenants
LEVERAGE = Covenant("L4", "Gross leverage", "max", tuple((day, Fig(D(limit))) for day, limit in ((date(2017, 6, 30), "5.0"), (date(2017, 12, 31), "3.5"), (date(2018, 12, 31), "2.5"))))
INTEREST = Covenant("L2", "Interest cover", "min", tuple((day, Fig(D(limit))) for day, limit in ((date(2016, 12, 31), "1.75"), (date(2017, 3, 31), "2.25"), (date(2017, 9, 30), "3.0"), (date(2018, 3, 31), "4.0"))))
SERVICE = Covenant("L1", "Debt service cover", "min", ((date(2017, 3, 31), Fig(D("1.10"))),))


@pytest.mark.parametrize("covenant, value, day, expected", [
    (LEVERAGE, "4.4", date(2017, 6, 30), "healthy"),
    (LEVERAGE, "4.6", date(2017, 6, 30), "warning"),
    (LEVERAGE, "5.0", date(2017, 6, 30), "warning"),  # Exactly on the limit still meets it
    (LEVERAGE, "4.6", date(2017, 12, 31), "breached"),
    (LEVERAGE, "2.6", date(2018, 12, 31), "breached"),
    (INTEREST, "2.0", date(2016, 12, 31), "healthy"),
    (INTEREST, "2.0", date(2017, 3, 31), "breached"),
    (INTEREST, "4.2", date(2018, 6, 30), "warning"),
    (SERVICE, "1.09", date(2017, 3, 31), "breached"),
    (SERVICE, "1.15", date(2017, 3, 31), "warning"),
])
def test_a13_4_limits_step_over_time(covenant, value, day, expected):
    assert covenant_test(covenant, Fig(D(value)), day).level == expected


def test_a_covenant_is_not_tested_before_it_starts():
    assert covenant_test(LEVERAGE, Fig(D("9")), date(2016, 12, 31)) is None


def covenant_run(limit: str, waiver: bool = False, debt="4600", ebitda="1000"):
    case = make_case(as_of=date(2018, 6, 30))
    evidence = gds_evidence(case, make_questions("lender"))
    end = date(2017, 12, 31)
    evidence.facts = [fact(item, value, case=case, end=end) for item, value in {
        "short_term_debt": "100", "long_term_debt": str(int(debt) - 100), "cash_unrestricted": "2000", "adjusted_ebitda": ebitda, "income_tax_expense": "50", "depreciation_amortisation": "200",
        "capital_spending": "200", "interest_expense": "200", "operating_profit": "800", "total_equity": "9000", "total_assets": "20000", "total_liabilities": "9000", "revenue": "3000"}.items()]
    evidence.facts.append(fact("ebitda_adjustments_published", None, case=case, text_value="yes", end=end))
    evidence.facts.append(fact("covenant_max_gross_leverage", limit, case=case, end=end).model_copy(update={"period_start": date(2017, 12, 31)}))
    if waiver:
        evidence.facts.append(fact("covenant_waiver", None, case=case, text_value="yes", end=end))
    evidence.documents["page_A"].published_on = date(2018, 4, 1)
    return run_rules(evidence)


def test_a_real_covenant_replaces_the_default_level():
    results = covenant_run("5.5")
    default, covenant = results.ratio("L4"), results.ratio("L4", variant="loan covenant")
    # 4.6x is a Warning by our default (4.0 to 6.0), but Healthy against the loan's own 5.5x.
    assert (default.level, default.sets_level) == ("warning", False)
    assert (covenant.level, covenant.sets_level, covenant.level_source) == ("healthy", True, "covenant")
    assert not [finding for finding in results.findings if finding.code == "L4"]


def test_covenants_of_a_repaid_loan_are_never_applied():
    """A live run found GDS's 2015 loan agreement. Its 2.5x limit ended with the loan in 2020."""
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.facts.append(fact("covenant_max_gross_leverage", "2.5", case=evidence.case, end=date(2020, 9, 18)).model_copy(update={"period_start": date(2018, 12, 31)}))
    results = run_rules(evidence)
    assert results.allowed.verdict == "lend_with_conditions" and results.ratio("L4", variant="loan covenant") is None
    assert any("isn't shown to be in force" in note for note in results.assumptions)


def test_a_calculated_breach_that_the_accounts_deny_is_a_question_not_a_fact():
    case = make_case()
    evidence = gds_evidence(case, make_questions("lender"))
    evidence.facts += [fact("covenant_max_gross_leverage", "2.5", case=case, end=date(2030, 1, 1)).model_copy(update={"period_start": date(2024, 1, 1)}), fact("covenant_compliance_stated", None, case=case, text_value="yes")]
    assert run_rules(evidence).allowed.verdict == "no_lend_for_now"


def test_one_figure_about_next_year_never_replaces_the_accounts():
    case = make_case()
    evidence = gds_evidence(case, make_questions("lender"))
    evidence.facts += [fact("capex_next_12m", "4000", case=case, end=date(2026, 12, 31)), fact("principal_due_12m", "3648.9", case=case, end=date(2026, 12, 31)), fact("principal_due_12m", "9999", case=case, end=date(2027, 9, 30)),
                       fact("revenue", "12600", case=case, end=date(2026, 12, 31))]
    results = run_rules(evidence)
    assert results.history.current.label == "year to 2025-12-31"
    assert (results.ratio("L1").display, results.ratio("L3").display) == ("0.28x", "6.15x")
    assert results.ratio("L17").display == "2.30x"  # 17,604.9 / (3,648.9 + 4,000), with the guidance


def test_two_balance_sheet_dates_are_never_mixed():
    """Seen in a live run: bonds that became current in 2026 were added to the debt of December 2025."""
    evidence = gds_evidence(make_case(), make_questions("lender"), **{name: value for name, value in PARTS.items() if value})
    evidence.facts.append(fact("convertible_bonds_current", "4188.0", case=evidence.case, end=date(2026, 9, 30)))
    assert run_rules(evidence).ratio("L4").display == "8.80x" and run_rules(evidence).ratio("L5").display == "3.92x"


def test_a_row_with_the_figures_own_name_wins():
    evidence = gds_evidence(make_case(), make_questions("lender"))
    evidence.facts = [item for item in evidence.facts if item.item != "total_equity"]
    for value, quote in (("21874.0", "Total GDS Holdings Limited shareholders' equity | 21,874.0"), ("26680.4", "Total equity | 26,680.4")):
        evidence.facts.append(fact("total_equity", value, case=evidence.case, id=f"fact_{value}").model_copy(update={"quote": quote}))
    assert run_rules(evidence).ratio("L8").display == "124.5%"


def test_a_breached_covenant_without_a_waiver_is_critical():
    breached = covenant_run("3.5")
    assert breached.allowed.verdict == "no_lend" and breached.allowed.row == "Critical event confirmed"
    waived = covenant_run("3.5", waiver=True)
    assert waived.allowed.verdict != "no_lend"
    assert waived.ratio("L4", variant="loan covenant").level == "warning"
