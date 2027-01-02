"""What Hans and Dixon decided on 2 January 2027: impairment of intangibles stays a cost in EBITDA and is shown apart, and a missing cost of equity also shows the value at the unchecked rate."""
import re
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from app.rules.equity import describe_valuation, value_shares
from app.rules.figures import SourceInfo, build_history
from app.rules.lender import INTANGIBLES_ADDED_BACK, clean_base, lender_ratios
from app.tools.statements import INTANGIBLES_ROW, statement_figures

from .builders import fact
from .conftest import make_case

YEAR = {"start": date(2025, 1, 1), "end": date(2025, 12, 31)}


@pytest.mark.parametrize(("row", "counts"), [
    ("Impairment and write-off of intangible assets", True), ("Write-off of intangible assets", True), ("Impairment loss on software", True), ("Impairment of capitalised development costs", True), ("Intangible assets written off", True),
    ("Amortisation/write-off of intangible assets", False), ("Impairment of goodwill and intangible assets", False), ("Impairment of property, plant and equipment", False), ("Reversal of impairment of intangible assets", False),
    ("Amortisation of intangible assets", False), ("Impairment of trade receivables", False), ("Purchase of intangible assets", False)])
def test_only_a_row_about_intangibles_alone_is_read(row, counts):
    assert bool(re.fullmatch(INTANGIBLES_ROW, row, re.I)) is counts


NOTE = """31 Note to the consolidated cash flow statement
(a) Reconciliation of profit before taxation to net cash generated from operations
For the year ended December 31, 2025
2025 2024
US$’000 US$’000
Profit before taxation 2,000 1,500
Finance costs 300 250
Depreciation of property, plant and equipment 500 450
Amortization of intangible assets 80 70
Impairment and write-off of intangible assets 234 123
Impairment of property, plant and equipment 30 20
Increase in inventories (400) (200)
Net cash generated from operations 2,744 2,213"""


def test_code_reads_the_row_from_the_note_and_keeps_it_out_of_depreciation():
    from app.tools.statements import depreciation_in_notes

    found = {(line.item, line.end.year): line for line in depreciation_in_notes([("page_N", NOTE)], [SimpleNamespace(start=date(2025, 1, 1), end=date(2025, 12, 31), currency="USD", scale="thousand"), SimpleNamespace(start=date(2024, 1, 1), end=date(2024, 12, 31), currency="USD", scale="thousand")])}
    assert found["impairment_of_intangibles", 2025].amount == 234 and found["impairment_of_intangibles", 2024].amount == 123
    assert found["depreciation_amortisation", 2025].amount == 580 and found["impairment_of_intangibles", 2025].check


def base_of(**figures):
    """figures: item = (value, quote)."""
    case = make_case()
    facts = [fact(item, value, case=case, **YEAR).model_copy(update={"quote": quote}) for item, (value, quote) in {
        "operating_profit": ("700", "Operating profit 700"), "depreciation_amortisation": ("200", "Depreciation and amortisation 200"), "interest_expense": ("100", "Finance costs 100"), **figures}.items()]
    history = build_history(facts, {each.id: SourceInfo("A") for each in facts}, case.company.legal_name)
    return history, clean_base(history.current, history)


INTANGIBLES = ("50", "Write-off of intangible assets 50")


@pytest.mark.parametrize(("figures", "ebitda", "apart"), [
    ({}, 900, False), ({"impairment_of_intangibles": INTANGIBLES}, 900, True),
    ({"impairment_of_intangibles": INTANGIBLES, "impairment_losses": ("80", "Impairment of property, plant and equipment 80")}, 980, True),
    ({"impairment_of_intangibles": INTANGIBLES, "impairment_losses": ("130", "Impairment of goodwill and intangible assets 130")}, 1030, False),  # Already in the other figure
    ({"impairment_of_intangibles": INTANGIBLES, "impairment_losses": ("130", "Impairment losses 130")}, 1030, False),  # The row doesn't say of what
    ({"impairment_of_intangibles": INTANGIBLES, "impairment_losses": ("0", "Impairment losses – 12")}, 900, True),
    ({"impairment_of_intangibles": INTANGIBLES, "depreciation_amortisation": ("250", "Amortisation/write-off of intangible assets 250")}, 950, False)])
def test_impairment_of_intangibles_stays_a_cost_and_is_never_counted_twice(figures, ebitda, apart):
    history, base = base_of(**figures)
    assert base.ebitda.value == ebitda * 10**6 and (base.intangibles is not None) == apart
    assert any("isn't shown apart" in note for note in history.notes) == ("impairment_of_intangibles" in figures and not apart)


def test_the_usual_ebitda_decides_and_the_adjusted_one_stands_beside_it():
    without, held = ({(ratio.code, ratio.case_name, ratio.variant): ratio for ratio in lender_ratios(base_of(**more)[0])[0]} for more in ({}, {"impairment_of_intangibles": INTANGIBLES}))
    same = lambda ratio: (ratio.value, ratio.level, ratio.sets_level)  # noqa: E731
    assert {key: same(ratio) for key, ratio in held.items() if key in without} == {key: same(ratio) for key, ratio in without.items()}  # No ratio that decides has moved
    extra = {key: ratio for key, ratio in held.items() if key not in without}
    assert extra and not any(ratio.sets_level for ratio in extra.values()) and {variant for _, _, variant in extra} == {INTANGIBLES_ADDED_BACK, "main", "before impairment"}
    assert D(held["EBITDA", "base", "main"].value) == 900 * 10**6 and D(held["EBITDA", "base", INTANGIBLES_ADDED_BACK].value) == 950 * 10**6
    assert D(held["L13", "base", "main"].value) == 9 and D(held["L13", "base", INTANGIBLES_ADDED_BACK].value) == D("9.5")
    own = held["INTANGIBLES_IMPAIRED", "base", "main"]
    assert D(own.value) == 50 * 10**6 and own.level is None and "an investment failed" in " ".join(own.notes)


def test_the_companys_own_adjusted_figure_isnt_changed():
    case = make_case()
    facts = [fact(item, value, case=case, **YEAR) for item, value in (("operating_profit", "700"), ("depreciation_amortisation", "200"), ("adjusted_ebitda", "990"), ("impairment_of_intangibles", "50"))]
    facts.append(fact("ebitda_adjustments_published", None, case=case, text_value="yes"))
    history = build_history(facts, {each.id: SourceInfo("A") for each in facts}, case.company.legal_name)
    base = clean_base(history.current, history)
    assert base.ebitda.value == 990 * 10**6 and base.intangibles is None


@pytest.mark.parametrize(("item", "quote", "told"), [
    ("impairment_losses", "Write-off of intangible assets 201,428 116,218", "impairment_of_intangibles"), ("one_off_losses", "Write-off of intangible assets 201,428 116,218", "impairment_of_intangibles"),
    ("impairment_of_intangibles", "Amortisation/write-off of intangible assets 201,428 116,218", "depreciation_amortisation"), ("impairment_of_intangibles", "Write-off of intangible assets 201,428 116,218", None),
    ("impairment_losses", "Impairment of goodwill and intangible assets 201,428 116,218", None), ("impairment_losses", "Impairment of property, plant and equipment 201,428 116,218", None)])
def test_each_write_off_is_saved_under_its_own_name(item, quote, told):
    from app.tools.base import ToolProblem
    from app.tools.records import _check_write_off

    args = SimpleNamespace(item=item, quote=quote, parts=[])
    if told is None:
        return _check_write_off(args, "201428")
    with pytest.raises(ToolProblem, match=told):
        _check_write_off(args, "201428")


def shares(rate, given=None):
    from .test_m1_rules_more import Intake

    case = make_case(goal="equity")
    figures = {"operating_cash_flow": "300", "capital_spending": "100", "revenue": "1000", "short_term_debt": "200", "long_term_debt": "300", "cash_unrestricted": "100", "operating_profit": "250", "interest_expense": "20", "income_tax_expense": "40", "pre_tax_profit": "230", "net_profit": "190"}
    facts = [fact(item, value, case=case, currency="HKD", **(YEAR if item in ("operating_cash_flow", "capital_spending", "revenue", "operating_profit", "interest_expense", "income_tax_expense", "pre_tax_profit", "net_profit") else {})) for item, value in figures.items()]
    facts += [fact("revenue", "950", case=case, currency="HKD", end=date(2024, 12, 31)), fact("shares_outstanding", "100000000", case=case, unit="count")]
    history = build_history(facts, {each.id: SourceInfo("A") for each in facts}, case.company.legal_name)
    return value_shares(history, Intake(share_price="30", share_price_currency="HKD", cost_of_equity=given), unchecked_rate=rate)


def test_a_missing_cost_of_equity_also_shows_the_value_at_the_unchecked_rate():
    plain, told = shares(None), shares(D("0.123"))
    assert plain.unchecked is None and told.unchecked["method"] == "Discounted cash flow" and told.unchecked["cost_of_equity"] == "0.123"
    assert D(told.unchecked["value"]) < told.methods[0].value  # The floor makes the share look worth more
    same = lambda valuation: {name: value for name, value in describe_valuation(valuation).items() if name != "unchecked"}  # noqa: E731
    assert same(plain) == same(told) and told.required_is_estimate  # Nothing that decides has changed
    shown = next(ratio for ratio in told.ratios if ratio.variant == "at an unchecked cost of equity")
    assert shown.level is None and not shown.sets_level and shown.estimate and shown.display.startswith("HKD")


def test_a_cost_of_equity_from_the_user_needs_no_second_value():
    assert shares(D("0.123"), given="0.10").unchecked is None


def test_an_old_saved_valuation_still_opens():
    from app.api.reports import valuation_view

    saved = {name: value for name, value in describe_valuation(shares(None)).items() if name != "unchecked"}
    assert valuation_view(saved).unchecked is None and valuation_view(describe_valuation(shares(D("0.123")))).unchecked.cost_of_equity == "0.123"


def test_the_report_names_the_impairment_and_ebitda_without_it():
    from app.export.record import Builder

    history, _ = base_of(impairment_of_intangibles=INTANGIBLES)
    builder = Builder.__new__(Builder)
    builder.data = SimpleNamespace(ratios=lender_ratios(history)[0], left_out=[], levels={}, facts=[])
    builder.goal, builder.kind, builder.case = "lender", "ordinary", SimpleNamespace(company=SimpleNamespace(legal_name="Example Limited"))
    builder.verdict, builder.words, builder._currency = SimpleNamespace(review_status="Not reviewed"), lambda sentence: "", lambda ratio: "RMB"
    builder._meaning = builder._as_at = lambda ratio: ""
    text = " ".join(str(item) for item in builder._table_checks(None, []))
    assert "Impairment of intangibles: RMB 50.0m" in text and "our EBITDA of RMB 900.0m" in text and "EBITDA would be RMB 950.0m" in text and "sets no level" in text
    builder.data.ratios = lender_ratios(base_of()[0])[0]
    assert "Impairment of intangibles" not in " ".join(str(item) for item in builder._table_checks(None, []))


@pytest.mark.parametrize("methods", [True, False])
def test_the_report_shows_the_value_at_the_unchecked_rate(methods):
    from app.api.reports import valuation_view
    from app.export.record import Builder

    builder = Builder.__new__(Builder)
    view = valuation_view(describe_valuation(shares(D("0.123"))))
    builder.data = SimpleNamespace(valuation=view if methods else view.model_copy(update={"methods": []}))
    text = str(builder._unchecked_value()[0])
    assert "12.3%" in text and "never counts in the decision" in text and ("our minimum of 8.0% is used" in text) == methods and ("instead of HKD" in text) == methods
    builder.data.valuation = valuation_view(describe_valuation(shares(None)))
    assert builder._unchecked_value() == []
