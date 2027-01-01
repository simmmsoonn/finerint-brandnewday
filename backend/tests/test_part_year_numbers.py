"""Figures that the app missed or misread in the Lenovo report of 2 January 2027."""
from datetime import date
from decimal import Decimal as D

import pytest

from app.export.record import LOSS_ADDED_BACK
from app.rules.engine import Evidence, run_rules
from app.tools.base import ToolProblem
from app.tools.statements import statement_figures

from .builders import document, fact
from .conftest import make_case, make_questions

YEAR, HALF, BEFORE = (date(2025, 4, 1), date(2026, 3, 31)), (date(2026, 4, 1), date(2026, 9, 30)), (date(2025, 4, 1), date(2025, 9, 30))
FLOWS = {"operating_profit": (3262, -98, 1428), "depreciation_amortisation": (1045, 553, 517), "interest_expense": (688, 440, 357), "cash_tax": (695, 364, 278), "revenue": (83075, 57180, 39282), "capital_spending": (1859, 784, 865)}
BALANCES = {"cash_unrestricted": (4887, 6131), "short_term_debt": (878, 345), "long_term_debt": (3863, 5418), "total_assets": (57129, 76480), "total_equity": (8444, 7266), "total_liabilities": (48685, 69214)}


def lenovo(**more):
    """more: a figure for the full year, the newest half and the same half of the year before."""
    case = make_case(as_of=date(2027, 1, 2))
    facts = [fact(item, str(value), case=case, start=start, end=end, currency="USD") for item, values in {**FLOWS, **more}.items() for value, (start, end) in zip(values, (YEAR, HALF, BEFORE)) if value is not None]
    facts += [fact(item, str(value), case=case, end=end, currency="USD") for item, values in BALANCES.items() for value, end in zip(values, (YEAR[1], HALF[1]))]
    return run_rules(Evidence(case, facts, {"page_A": document()}, make_questions("lender")))


def test_a_half_year_loss_without_cash_is_shown_beside_the_main_ratios():
    plain, results = lenovo(), lenovo(one_off_losses_no_cash=(None, 3596, None))
    beside = results.ratio("L16", variant=LOSS_ADDED_BACK)
    assert D(beside.value) > 5 and D(results.ratio("L16", "downside", LOSS_ADDED_BACK).value) > 3
    assert D(results.ratio("EBITDA", variant=LOSS_ADDED_BACK).value) - D(results.ratio("EBITDA").value) == 3596 * 10**6
    assert any("3,596.0 million that used no cash" in note for note in results.assumptions)
    # The rules take a loss out only if a source shows that it won't repeat, so the deciding figures stay as they were
    assert not any(ratio.sets_level for ratio in results.ratios if ratio.variant == LOSS_ADDED_BACK)
    assert [(ratio.code, ratio.case_name, ratio.value, ratio.level) for ratio in results.ratios if ratio.variant != LOSS_ADDED_BACK] == [(ratio.code, ratio.case_name, ratio.value, ratio.level) for ratio in plain.ratios]
    assert results.allowed == plain.allowed and not any("used no cash" in note for note in plain.assumptions)


def test_dividends_follow_the_last_12_months():
    assert lenovo(dividends_and_distributions=(682, 547, 497)).history.current.get("dividends_and_distributions").value == (682 + 547 - 497) * 10**6
    alone = lenovo(dividends_and_distributions=(682, None, None)).history.current.get("dividends_and_distributions")
    assert alone.value == 682 * 10**6 and any("last full year" in note for note in alone.notes)


CASH_FLOW = """Consolidated cash flow statement
{period}
2026 2025
Note US$’000 US$’000
Cash flows from investing activities
Purchase of property, plant and equipment (653,978) (352,979)
Payment for construction-in-progress (608,017) (313,499)
Payment for intangible assets (596,979) (484,674)
Net cash used in investing activities (1,909,137) (1,056,275)
Cash flows from financing activities 31(b)
Dividends paid (612,512) (608,351)
Dividends paid to other non-controlling interests (66,218) (59,286)
Proceeds from loans 13,193,602 17,014,380"""


@pytest.mark.parametrize("period, start", [("For the year ended March 31, 2026", date(2025, 4, 1)), ("6 months ended 6 months ended\nMarch 31, March 31,", date(2025, 10, 1))])
def test_hyphens_note_numbers_and_months_in_digits_are_read(period, start):
    found = {(line.item, line.start, line.end): line.amount for line in statement_figures([("p1", CASH_FLOW.format(period=period))])}
    assert found["capital_spending", start, date(2026, 3, 31)] == 653978 + 608017 + 596979
    assert found["dividends_and_distributions", start, date(2026, 3, 31)] == 612512 + 66218


@pytest.mark.parametrize("row, saved", [("– EBITDA 840,118 2,292,999", False), ("Adjusted EBITDA 840,118 2,292,999", True), ("經調整EBITDA 840,118 2,292,999", True)])
def test_plain_ebitda_is_not_saved_as_adjusted(store, row, saved):
    from app.tools.records import SaveFact, save_fact

    from .fakes import make_context
    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender", status="open"))
    kept = store.add_document(case.id, title="Interim report", kind="filing", document_type="interim_results", tier="B", content=b"x", pages=[{"text": f"US$’000\n{row}"}])
    page = store.pages(case.id, kept.id)[0]
    args = SaveFact(question_id="LEN-2", item="adjusted_ebitda", value="840,118", currency="USD", scale="thousand", period_start=HALF[0], period_end=HALF[1], page_id=page.id, quote=row)
    if saved:
        assert "fact_id" in save_fact(make_context(store, case), "financial", args)
    else:
        with pytest.raises(ToolProblem, match="not adjusted EBITDA"):
            save_fact(make_context(store, case), "financial", args)
