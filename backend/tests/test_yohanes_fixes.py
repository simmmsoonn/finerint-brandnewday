"""One test or more for each fix of Hans's list of 2 January 2027 (Y1 to Y15 and Y18). The figures of the two Tencent notes are the real ones."""
import re
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.agents.checking import ask_for_key_figures, missing_history, note_missing_cash
from app.agents.research import fill_statements
from app.rules.figures import Fig, Figures, History, SourceInfo, build_history, forward_multiple
from app.rules.lacking import lacking, words_for
from app.rules.lender import clean_base, rent_is_taken_off, uses_us_rules
from app.rules.results import history_lines, latest_lines
from app.tools import call_tool
from app.tools.statements import cash_notes, current_totals, expense_notes, quarter_results, share_counts, statement_figures, summary_years

from .builders import fact
from .conftest import make_case, make_questions
from .fakes import make_context
from .test_fix_list import listed_case

D = Decimal
NOTE = """Notes to the Consolidated Financial Statements
For the year ended 31 December 2025
43 NOTE TO CONSOLIDATED STATEMENT OF CASH FLOWS
(a) Reconciliation of net profit to cash generated from operations:
2025 2024
RMB’Million RMB’Million
Profit for the year 229,801 196,467
Adjustments for:
Income tax expense 47,448 45,018
Net gains on disposals and deemed disposals of investee companies (4,942) (12,810)
Dividend income (1,797) (715)
Depreciation of property, plant and equipment, investment properties and
right-of-use assets 32,799 27,332
Amortisation of intangible assets and land use rights 33,229 28,881
Net gains on disposals of intangible assets, land use rights, property,
plant and equipment, construction in progress and right-of-use assets (211) (194)
Interest income (16,909) (16,004)
Interest and related expenses 13,456 12,447
Equity-settled share-based compensation expenses 25,660 20,702
Share of (profit)/loss of associates and joint ventures, net (23,740) (25,176)
Impairment (reversals)/provisions for investments in associates, investments in
joint ventures and others (4,902) 8,420
Net fair value gains on FVPL and other financial instruments (2,735) (2,641)
Net impairment of intangible assets, land use rights, right-of-use assets,
investment properties and property, plant and equipment 2,436 1,563
Exchange losses/(gains), net 1,674 (466)
Changes in working capital:
Accounts receivable (1,242) (1,048)
Inventories (89) 20
Prepayments, deposits and other assets 17,007 2,632
Accounts payable 13,741 10,872
Other payables and accruals (18,745) (6,765)
Other tax liabilities (331) (363)
Deferred revenue 6,143 16,533
Cash generated from operations 347,751 304,705
262 Tencent Holdings Limited"""
HALF = """Notes to the Interim Financial Information
7 EXPENSES BY NATURE
Unaudited Unaudited
Three months ended 30 June Six months ended 30 June
2026 2025 2026 2025
RMB’Million RMB’Million RMB’Million RMB’Million
Transaction costs (Note (a)) 34,090 33,057 69,743 67,080
Content costs (excluding amortisation
of intangible assets) 19,045 16,803 36,067 32,939
Depreciation of property, plant and equipment,
investment properties and right-of-use assets 11,161 7,651 21,062 14,441
Promotion and advertising expenses 9,191 6,693 17,907 11,783
Amortisation of intangible assets
(Note (c) and Note 14) 6,826 8,092 14,964 16,120
Note:"""
INCOME = """CONSOLIDATED INCOME STATEMENT
For the year ended 31 December 2025
2025 2024
RMB’Million RMB’Million
Operating profit 241,562 208,099
Profit before income tax 277,249 241,485
Income tax expense (47,448) (45,018)
Profit for the year 229,801 196,467"""
CASH = """CONSOLIDATED STATEMENT OF CASH FLOWS
For the year ended 31 December 2025
2025 2024
RMB’Million RMB’Million
Net cash flows generated from operating activities 303,052 258,521
Income tax paid (41,000) (39,000)
Dividends paid (37,000) (29,000)"""
SUMMARY = """Financial Summary
CONDENSED CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME
Year ended 31 December
2021 2022 2023 2024 2025
RMB’Million RMB’Million RMB’Million RMB’Million RMB’Million
Revenues 560,118 554,552 609,015 660,257 751,766
Operating profit 124,656 110,827 160,074 208,099 241,562
Profit before income tax 248,062 210,225 161,324 241,485 277,249
Profit for the year 227,810 188,709 118,048 196,467 229,801
CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION
As at 31 December
2021 2022 2023 2024 2025
RMB’Million RMB’Million RMB’Million RMB’Million RMB’Million
Current assets 484,812 565,989 518,446 496,180 595,460
Current liabilities 403,098 434,204 352,157 396,909 412,751"""
QUARTER = """CONDENSED CONSOLIDATED INCOME STATEMENT
RMB in millions, unless specified
Unaudited
3Q2026 3Q2025 2Q2026
Revenues 207,336 192,869 204,785
Gross margin 56% 56% 58%
Operating profit 59,147 63,554 67,276
Profit before income tax 74,191 74,728 69,690
Income tax expense (9,052) (9,785) (11,713)
Profit for the period 65,139 64,943 57,977"""
AS_OF = date(2027, 1, 1)


def found(lines):
    return {(line.item, line.end): line for line in lines}


# ------------------------------------------------------------------ Y1
@pytest.mark.parametrize("said, american", [
    ("IFRS. The page does not state that they are not prepared under US GAAP.", False), ("The accounts are not prepared under US GAAP", None), ("IFRS, which differs from US GAAP", False), ("Prepared in accordance with HKFRS, and not with US GAAP", False),
    ("The accounts are prepared under US GAAP", True), ("US GAAP", True), ("accounting principles generally accepted in the United States of America (U.S. GAAP)", True), ("US GAAP, not IFRS", True), ("IFRS", False), ("The company is listed in the United States", False),
    ("IFRS, with a reconciliation to US GAAP", False)])
def test_y1_only_accounts_that_follow_us_rules_get_the_us_lease_rule(said, american):
    assert uses_us_rules(said) is american
    figures = Figures("2025", {name: Fig(D(value)) for name, value in {"adjusted_ebitda": 100, "short_term_debt": 50, "long_term_debt": 50, "lease_liabilities_due_12m": 10, "lease_liabilities_noncurrent": 20, "cash_unrestricted": 30}.items()})
    history = History(figures, words={"accounting_rules": (said, "f1")})
    assert rent_is_taken_off(figures, history) is bool(american)
    due = clean_base(figures, history).debt_due
    assert due.value == (50 if american else 60)
    assert any("isn't clear which accounting rules" in note for note in due.notes) is (american is None)


# ------------------------------------------------------------------ Y3 and Y18
def test_y3_y18_the_note_is_added_up_by_code():
    lines = found(cash_notes([("p263", NOTE)]))
    wanted = {("working_capital_change", 2025): 16484, ("working_capital_change", 2024): 21881, ("depreciation_amortisation", 2025): 66028, ("depreciation_amortisation", 2024): 56213}
    assert {(item, end.year): int(line.amount) for (item, end), line in lines.items()} == wanted
    change = lines["working_capital_change", date(2025, 12, 31)]
    assert (change.currency, change.scale, change.start) == ("RMB", "million", date(2025, 1, 1)) and change.row.startswith("Accounts receivable (1,242)") and change.row.endswith("Deferred revenue 6,143 16,533")
    worn = lines["depreciation_amortisation", date(2025, 12, 31)]
    assert worn.row.startswith("Depreciation of property") and "32,799" in worn.sum and "33,229" in worn.sum  # The label of two lines is whole


@pytest.mark.parametrize("old, new", [("Deferred revenue 6,143 16,533\n", ""), ("right-of-use assets 32,799 27,332\n", ""), ("Inventories (89) 20", "Inventories 89 20"), ("Cash generated from operations 347,751", "Cash generated from operations 340,000")])
def test_y3_a_row_that_was_missed_stops_the_save(old, new):
    """Every row has to add up to the printed cash. Half the depreciation would be worse than none."""
    lines = cash_notes([("p", NOTE.replace(old, new))])
    assert not any(line.end.year == 2025 for line in lines)


def test_y3_a_subtotal_and_a_cash_outflow():
    page = """CONSOLIDATED STATEMENT OF CASH FLOWS
For the year ended December 31, 2025
2025 2024
HK$’000 HK$’000
OPERATING ACTIVITIES
Profit before tax 5,141,237 4,663,532
Adjustments for:
Depreciation and amortization 2,135,977 1,854,178
Interest income (53,636) (75,204)
Operating cash flows before movements in working capital 7,223,578 6,442,506
Increase in inventories (23,536) (28,541)
Increase in trade receivables (774,204) (281,513)
Cash generated from operations 6,425,838 6,132,452"""
    lines = found(cash_notes([("p", page)]))
    assert lines["working_capital_change", date(2025, 12, 31)].amount == -797740 and lines["depreciation_amortisation", date(2025, 12, 31)].amount == 2135977  # The sign stays: it used cash


def test_y18_the_half_year_says_what_its_amortisation_covers():
    lines = found(expense_notes([("p48", HALF)]))
    assert {(str(end), int(line.amount)) for (_, end), line in lines.items()} == {("2026-06-30", 36026), ("2025-06-30", 30561)}
    assert "covers intangible assets only, without land use rights" in lines["depreciation_amortisation", date(2026, 6, 30)].sum
    assert expense_notes([("p", HALF.replace("Amortisation of intangible assets\n(Note (c) and Note 14) 6,826 8,092 14,964 16,120\n", ""))]) == []  # One of the two alone is never the total


def tencent(store, *pages, **intake):
    case = listed_case(store, as_of=AS_OF)
    store.set_questions(case.id, make_questions("equity", status="open"))
    store.add_document(case.id, title="2025 annual report", kind="upload", document_type="annual_report", tier="A", content="".join(pages).encode(), pages=[{"text": text} for text in pages], published_on=date(2026, 4, 1))
    return make_context(store, case), case


def test_y3_y18_a_run_saves_the_totals_with_their_rows(store):
    ctx, case = tencent(store, INCOME, CASH, NOTE)
    page = next(page for page in store.pages(case.id) if "Amortisation of intangible" in page.text)
    asked = {"question_id": "EQ-3", "item": "depreciation_amortisation", "currency": "RMB", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "page_id": page.id}
    assert "isn't in the quote" in call_tool(ctx, "financial", "save_fact", {**asked, "value": "66,028", "quote": "Amortisation of intangible assets and land use rights 33,229 28,881"})["error"]  # An agent still can't save a sum
    call_tool(ctx, "financial", "save_fact", {**asked, "value": "33,229", "quote": "Amortisation of intangible assets and land use rights 33,229 28,881"})  # One row under the name of the total
    assert fill_statements(ctx) > 6
    saved = {(fact.item, fact.period_end.year): fact for fact in store.facts(case.id) if fact.period_end}
    assert saved["working_capital_change", 2025].value == "16484" and saved["working_capital_change", 2024].value == "21881"
    whole = [fact for fact in store.facts(case.id) if fact.item == "depreciation_amortisation" and fact.period_end.year == 2025]
    assert [fact.value for fact in whole] == ["66028"] and "32,799" in whole[0].text_value and "Accounts receivable" in saved["working_capital_change", 2025].quote
    note_missing_cash(ctx)
    assert not any("working capital" in gap.item for gap in store.gaps(case.id))
    assert fill_statements(ctx) == 0


def test_y3_without_the_note_it_is_a_gap_and_never_an_estimate(store):
    ctx, case = tencent(store, INCOME, CASH)
    fill_statements(ctx)
    note_missing_cash(ctx)
    assert not any(fact.item == "working_capital_change" for fact in store.facts(case.id))
    assert [gap.item for gap in store.gaps(case.id) if "working capital" in gap.item] == ["Change in working capital for the year to 31 December 2025", "Change in working capital for the year to 31 December 2024"]


def test_y18_the_note_names_the_figure_that_is_really_missing():
    base = lambda **values: clean_base(Figures("2025", {name: Fig(D(value)) for name, value in values.items()})).ebitda  # noqa: E731
    assert any("because depreciation and amortisation weren't found" in note for note in base(adjusted_ebitda=300, operating_profit=200).notes)
    assert any("because operating profit wasn't found" in note for note in base(adjusted_ebitda=300, depreciation_amortisation=60).notes)
    assert base(adjusted_ebitda=300, operating_profit=200, depreciation_amortisation=60).value == 260  # The unadjusted EBITDA is used (A3.2)


# ------------------------------------------------------------------ Y4
def test_y4_three_years_from_the_companys_own_summary(store):
    lines = found(summary_years([("p4", SUMMARY)]))
    assert lines["revenue", date(2023, 12, 31)].value == "609,015" and lines["net_profit", date(2023, 12, 31)].value == "118,048" and lines["current_assets", date(2025, 12, 31)].value == "595,460"
    ctx, case = tencent(store, SUMMARY, INCOME, CASH, NOTE)
    fill_statements(ctx)
    documents = {page.id: store.documents(case.id)[0] for page in store.pages(case.id)}
    table = history_lines(store.facts(case.id), documents, case)
    assert [period.end.year for period in table.periods] == [2023, 2024, 2025]
    brief, names = missing_history(ctx)  # Cash flow of the third year isn't in the summary
    assert "31 December 2023" in brief and "operating_cash_flow" in names and "revenue" not in names


def test_y4_a_summary_that_disagrees_with_the_statements_is_not_used(store):
    ctx, case = tencent(store, SUMMARY.replace("208,099 241,562", "208,099 999,999"), INCOME)
    fill_statements(ctx)
    assert not any(fact.period_end.year == 2023 for fact in store.facts(case.id) if fact.period_end)


def test_y4_the_newest_quarter_beside_the_same_one_a_year_earlier(store):
    lines = quarter_results([("p5", QUARTER)])
    assert {(line.item, str(line.start), str(line.end), line.value) for line in lines if line.item == "revenue"} == {("revenue", "2026-07-01", "2026-09-30", "207,336"), ("revenue", "2025-07-01", "2025-09-30", "192,869")}
    ctx, case = tencent(store, INCOME, QUARTER)
    fill_statements(ctx)
    documents = {page.id: store.documents(case.id)[0] for page in store.pages(case.id)}
    table = latest_lines(store.facts(case.id), documents, case)
    assert [str(period.end) for period in table.periods] == ["2025-09-30", "2026-09-30"] and {line.name for line in table.lines if None not in line.values} >= {"Revenue", "Operating profit", "Net profit"}


def test_y4_a_row_of_free_cash_flow_never_mixes_two_definitions():
    """Tencent's own figure for a quarter also takes off content and leases. Beside a year that code worked out, it looked far weaker than it was."""
    from app.rules.results import Period, _Facts, _line
    rule = {"name": "Free cash flow", "items": ["free_cash_flow"], "less_from": ["operating_cash_flow", "capital_spending"]}
    case = make_case("equity", as_of=AS_OF)
    year = lambda item, value, last: fact(item, value, case=case, page="p", end=date(last, 12, 31))  # noqa: E731
    facts = [year("operating_cash_flow", "300", 2024), year("capital_spending", "100", 2024), year("operating_cash_flow", "330", 2025), year("capital_spending", "110", 2025), year("free_cash_flow", "150", 2025)]
    held = _Facts(facts, {"p": SimpleNamespace(tier="A", published_on=None)}, case)
    line = _line(rule, [Period(date(2024, 12, 31)), Period(date(2025, 12, 31))], held)
    assert [int(value) for value in line.values] == [200000000, 220000000] and line.name == "Free cash flow"
    stated = _line(rule, [Period(date(2025, 12, 31))], _Facts(facts[-1:], {"p": SimpleNamespace(tier="A", published_on=None)}, case))
    assert [int(value) for value in stated.values] == [150000000] and stated.name == "Free cash flow, as the company states it"


# ------------------------------------------------------------------ Y5
@pytest.mark.parametrize("words, forward", [("UBS 2026E forward P/E of 15.1x for NetEase", True), ("2027F PE(x) 12.0", True), ("consensus P/E 14", True), ("P/E (TTM) 16.4", False), ("trailing P/E of 16.4, forward P/E of 13.0", True), ("P/E of 16.4 on last year's earnings", False), ("预测市盈率 12", True), ("Trailing 12 months P/E 18, analyst estimates aside", False)])
def test_y5_forward_multiples_are_known(words, forward):
    assert forward_multiple(words) is forward


@pytest.mark.parametrize("words, value, forward", [
    ("P/E\n11.3×\nFwd P/E FY27e\n10.7×", "11.3", False), ("P/E\n11.3×\nFwd P/E FY27e\n10.7×", "10.7", True),  # A data site, as in a live run
    ("Market cap\n$70.3B\nP/E\n14.6×\nFwd P/E FY26e\n14.0×", "14.6", False), ("PE ratio (TTM) 15.15, forward PE 13.2", "15.15", False), ("PE ratio (TTM) 15.15, forward PE 13.2", "13.2", True),
    ("NetEase trades at a P/E of 15.1x forward earnings", "15.1", True), ("trades at 15.1x 2026E earnings", "15.1", True), ("a forward P/E of 12.2x against a P/E of 15.1x", "15.1", False)])
def test_y5_only_the_label_of_the_number_itself_counts(words, value, forward):
    assert forward_multiple(None, words, value=value) is forward


def test_y5_what_the_researcher_says_about_it_still_counts():
    assert forward_multiple("Forward P/E of NetEase", "P/E\n14.6×", value="14.6") and not forward_multiple("Trailing P/E", "P/E 14.6× / Fwd P/E 14.0×", value="14.6")


def test_y5_a_forward_multiple_is_not_saved_as_a_peer(store):
    ctx, case = tencent(store, "Peers on 1 December 2026\nCompany 2026F PE(x)\nNetEase 15.1\nBaidu P/E (TTM) 11.9")
    page = store.pages(case.id)[0].id
    asked = {"question_id": "EQ-3", "item": "peer_pe", "unit": "ratio", "page_id": page, "period_end": "2026-12-01"}
    assert "forecast earnings" in call_tool(ctx, "goal", "save_fact", {**asked, "company": "NetEase", "value": "15.1", "quote": "NetEase 15.1"})["error"]  # Only the heading says so
    assert "fact_id" in call_tool(ctx, "goal", "save_fact", {**asked, "company": "Baidu", "value": "11.9", "quote": "Baidu P/E (TTM) 11.9"})
    assert "period_end" in call_tool(ctx, "goal", "save_fact", {**asked, "company": "Baidu", "value": "11.9", "quote": "Baidu P/E (TTM) 11.9", "period_end": None})["error"]
    made = [SimpleNamespace(id=f"f{number}", item="peer_pe", company=name, value="15", scale="one", unit="ratio", currency=None, scope="group", text_value=words, quote="15", period_end=None, period_start=None) for number, (name, words) in enumerate([("NetEase", "forecast 2026 P/E"), ("Baidu", "trailing P/E")])]
    assert list(build_history(made, {fact.id: SourceInfo("C") for fact in made}, case.company.legal_name).peers) == ["Baidu"]  # Also for facts that were saved before


# ------------------------------------------------------------------ Y11
def test_y11_the_exact_figure_is_named():
    case = make_case("equity", as_of=AS_OF)
    year = at = lambda item, value, last: fact(item, value, case=case, end=date(last, 12, 31))  # noqa: E731
    facts = [year("revenue", "100", 2025), year("revenue", "90", 2024), at("receivables", "10", 2025), at("shares_outstanding", "5", 2025), at("current_assets", "50", 2025)]
    missing = lacking("equity", "ordinary", facts[0].company, facts)
    assert [words_for(*pair) for pair in missing["E2"]] == ["trade receivables at 31 December 2024"]
    assert [words_for(*pair) for pair in missing["E6"]] == ["shares outstanding at 31 December 2024"] and [item for item, _ in missing["L6"]] == ["current_liabilities"]
    assert lacking("equity", "bank", facts[0].company, facts) == {}


def test_y11_totals_without_a_label_and_share_counts():
    page = """CONSOLIDATED STATEMENT OF FINANCIAL POSITION
As at 31 December 2025
2025 2024
RMB’Million RMB’Million
Current assets
Inventories 530 440
Accounts receivable 31 49,930 48,203
Cash and cash equivalents 141,041 132,519
191,501 181,162
Total assets 2,038,986 1,780,995"""
    lines = found(current_totals([("p", page)]))
    assert lines["current_assets", date(2025, 12, 31)].value == "191,501"
    assert current_totals([("p", page.replace("191,501 181,162", "191,901 181,562"))]) == []  # Not the sum of its rows
    assert found(statement_figures([("p", page)])).get(("receivables", date(2024, 12, 31))) is not None or "receivables" in {line.item for line in statement_figures([("p", page + "\nTotal equity 1,241,065 1,053,896\nTotal liabilities 797,921 727,099")])}
    shares = """33 SHARE CAPITAL
As at 31 December 2025 and 2024, the authorised share capital of the Company comprised 50,000,000,000 ordinary
Number of issued shares
At 1 January 2025 9,224,914,953 – 43,079
At 31 December 2025 9,120,235,999 – 63,796"""
    assert {str(line.end): line.value for line in share_counts([("p", shares)])} == {"2024-12-31": "9,224,914,953", "2025-12-31": "9,120,235,999"}  # Never the 50 billion that are allowed


# ------------------------------------------------------------------ Y6
def gap_models(**answer):
    from app.agents.models import Models

    class Checker(Models):
        asked = []

        def structured(self, ctx, agent, role, messages, kind):
            self.asked.append(messages[-1]["content"])
            return kind(**answer)
    return Checker()


def test_y6_a_gap_is_compared_with_every_saved_fact(store):
    """A live report said that Tencent's chief executive wasn't found. The name stood in a fact about the shareholders, of another question."""
    from app.agents.gaps import close_answered, possible_answers
    ctx, case = tencent(store, "Ma Huateng, Chairman and CEO, held 804,859,700 shares (8.82%)\nRevenue 751,766 660,257")
    page = store.pages(case.id)[0].id
    chief = store.add_fact(case.id, question_id="COM-1", company=case.company.legal_name, scope="group", item="shareholder_ma", text_value="Ma Huateng, Chairman and CEO, held 8.82% of the shares", page_id=page, quote="Ma Huateng, Chairman and CEO, held 804,859,700 shares (8.82%)", saved_by="test")
    gap = store.add_gap(case.id, question_id="COM-2", item="Name of the chief executive officer", reason="not_found", tried=["x"], request="Ask the company")
    assert possible_answers(gap, store.facts(case.id), 8) == [chief]
    ctx.services.models = gap_models(answered=False, fact_id=chief.id)
    assert close_answered(ctx) == 0 and len(store.gaps(case.id)) == 1  # It only touches the subject
    ctx.services.models = gap_models(answered=True, fact_id="fact_invented")
    assert close_answered(ctx) == 0  # An answer has to name one of the facts
    ctx.services.models = gap_models(answered=True, fact_id=chief.id)
    assert close_answered(ctx) == 1 and store.gaps(case.id) == []


def test_y6_a_figure_of_another_year_never_answers(store):
    from app.agents.gaps import possible_answers
    ctx, case = tencent(store, INCOME, CASH, NOTE)
    fill_statements(ctx)
    gap = store.add_gap(case.id, question_id="EQ-3", item="Change in working capital for the months to 30 June 2026", reason="not_disclosed", tried=["x"], request="y")
    assert not [found for found in possible_answers(gap, store.facts(case.id), 8) if found.item == "working_capital_change"]


# ------------------------------------------------------------------ Y7
def test_y7_verified_isnt_said_beside_something_unconfirmed(store):
    from app.agents.gaps import partly_open
    ctx, case = tencent(store, INCOME)
    store.set_question_status(case.id, "COM-4", "verified", "x" * 10)
    store.set_question_status(case.id, "COM-3", "verified", "x" * 10)
    store.add_gap(case.id, question_id="COM-4", item="Outcome of the music antitrust case", reason="not_found", tried=["x"], request="y")
    store.add_gap(case.id, question_id="COM-3", item="Largest customer", reason="not_disclosed", tried=["x"], request="y")
    assert partly_open(store.questions(case.id), store.gaps(case.id)) == {"COM-4"}  # What the company never publishes doesn't count


# ------------------------------------------------------------------ Y8
def test_y8_the_one_line_reason_names_what_was_missing():
    from app.export.record import one_line
    from app.rules.verdict import missing_reason, without_decision
    missing = ["The cost of equity wasn't found, so the return can't be shown to be high enough"]
    assert one_line("The shares look worth more than the price, but the proof is missing.", "equity", missing) == missing[0]
    assert one_line("Hold: no cost of equity was found, so the return can't be judged", "equity", missing).startswith("No cost of equity was found")
    assert one_line("Cash covers every payment", "lender", []) == "Cash covers every payment"
    assert missing_reason(["Share price at the cut-off date"]) == "Share price at the cut-off date wasn't found"
    assert without_decision("Hold. The proof is thin", "equity") == "The proof is thin" and without_decision("Lend with conditions - the debt is covered", "lender") == "The debt is covered" and without_decision("Holdings grew", "equity") == "Holdings grew"


def test_y8_two_values_of_the_same_peers_are_both_shown_and_explained():
    from app.rules.equity import value_shares
    from app.schemas import Intake
    figures = Figures("2025", {name: Fig(D(value)) for name, value in {"earnings_per_share": 10, "shares_outstanding": 100, "adjusted_ebitda": 2000, "short_term_debt": 300, "long_term_debt": 700, "cash_unrestricted": 200, "revenue": 5000, "operating_cash_flow": 1500, "capital_spending": 300,
                                                                            "net_cash_stated": 900, "lease_liabilities_due_12m": 1, "lease_liabilities_noncurrent": 1}.items()}, "HKD")
    before = Figures("2024", {"revenue": Fig(D(4800))}, "HKD")
    history = History(figures, earlier=[before], peers={f"Peer {number}": {"peer_pe": Fig(D(15)), "peer_ev_ebitda": Fig(D(10))} for number in range(4)}, price_currencies={"earnings_per_share": "HKD"})
    out = value_shares(history, Intake(share_price="100", share_price_currency="HKD", share_price_date=date(2026, 12, 31)))
    said = " ".join(out.explained)
    assert "P/E of the peers gives HKD 150.00" in said and "EV / EBITDA gives HKD" in said and "lower value is used" in said
    assert "states net cash of" in said and "takes off net debt of" in said


# ------------------------------------------------------------------ Y9
def test_y9_a_source_keeps_its_real_address(store):
    import httpx

    from app.data.net import sends_on
    from app.tools.services import SearchHit
    from .fakes import web
    link, real, lost = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc", "https://www.example.com/news/1", "https://vertexaisearch.cloud.google.com/grounding-api-redirect/lost"
    assert sends_on(link) and sends_on("https://www.google.com/url?q=x") and not sends_on(real) and not sends_on("https://www.google.com/finance")
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    ctx = make_context(store, case, web=web({link: httpx.Response(302, headers={"location": real}), real: httpx.Response(403), lost: httpx.Response(500)}))
    for address in (link, lost):
        ctx.search_hits[address] = SearchHit("A story", address, "Good Company Limited opened a new plant in December.", date(2026, 12, 1))
    assert "document_id" in call_tool(ctx, "business", "fetch_page", {"url": link})
    assert [document.url for document in store.documents(case.id)] == [real]
    assert "temporary link" in call_tool(ctx, "business", "fetch_page", {"url": lost})["error"] and len(store.documents(case.id)) == 1


# ------------------------------------------------------------------ Y10 and Y12 to Y15
SALES = """CONSOLIDATED INCOME STATEMENT
For the year ended 31 December 2025
2025 2024
RMB’Million RMB’Million
Revenues
Value-added Services 369,281 319,168
Marketing Services 144,973 121,374
FinTech and Business Services 229,435 211,956
Others 8,077 7,759
6 751,766 660,257
Operating profit 241,562 208,099
Profit before income tax 277,249 241,485
Income tax expense (47,448) (45,018)
Profit for the year 229,801 196,467"""


def view_fact(number, item, value=None, *, company="Good Company Limited", text=None, end=date(2025, 12, 31), start=None, scope="group", tier="A", document="d1", currency="RMB", unit="currency", quote="q", question="EQ-3"):
    fact = SimpleNamespace(id=f"f{number}", item=item, value=value, text_value=text, company=company, period_end=end, period_start=start, scope=scope, tier=tier, currency=currency, scale="million" if unit == "currency" else "one", unit=unit, quote=quote, question_id=question, document_id=document, page_number=number, page_id=f"p{number}")
    fact.citation = SimpleNamespace(pages=[SimpleNamespace(text=f"p. {number}")])
    return fact


def builder(facts, **more):
    from app.export.record import Builder, Sources
    made = object.__new__(Builder)
    case = SimpleNamespace(company=SimpleNamespace(legal_name="Good Company Limited", stock_code="0999.HK"), as_of_date=AS_OF, goal="equity")
    made.data, made.case, made.goal, made.kind = SimpleNamespace(facts=facts, ratios=[], market_value=None, **more), case, "equity", "ordinary"
    made.goes_on, made.by_id, made.ratios, made.cite = {}, {fact.id: fact for fact in facts}, {}, Sources(SimpleNamespace(facts=facts, ratios=[]))
    return made


def test_y10_revenue_by_segment_is_read_and_shown_by_code(store):
    from app.tools.statements import revenue_parts
    totals = {date(2025, 12, 31): D(751766), date(2024, 12, 31): D(660257)}
    parts = revenue_parts([("p", SALES)], totals, "million")
    assert [(name, int(line.amount)) for name, line in parts if line.end.year == 2025] == [("Value-added Services", 369281), ("Marketing Services", 144973), ("FinTech and Business Services", 229435), ("Others", 8077)]
    assert revenue_parts([("p", SALES.replace("8,077 7,759", "9,077 7,759"))], totals, "million") == []  # They don't add up
    assert revenue_parts([("p", SALES.replace("Marketing Services", "Hong Kong").replace("Value-added Services", "Mainland China"))], totals, "million") == []  # Places aren't segments
    ctx, case = tencent(store, SUMMARY, SALES)
    fill_statements(ctx)
    facts = [view_fact(number, fact.item, fact.value, text=fact.text_value, end=fact.period_end, start=fact.period_start, scope=fact.scope) for number, fact in enumerate(store.facts(case.id)) if fact.item == "segment_revenue"]
    table, _ = builder(facts)._table_segments({}, [])
    assert table.rows[0] == ["Value-added Services", "369.3", "49%", "+16%"] and len(table.rows) == 4 and "31 December 2025" in table.caption
    [said] = builder([])._table_segments({}, [])
    assert said.text.startswith("Not found: revenue by segment")


def test_y10_every_peer_needs_a_reason():
    from app.export.record import NO_REASON, _gaps_in_tables, Part
    facts = [view_fact(1, "peer_pe", "15.1", company="NetEase", unit="ratio", currency=None), view_fact(2, "peer_pe", "11.3", company="Kuaishou", unit="ratio", currency=None), view_fact(3, "peer_pe", "19.7", company="Meituan", unit="ratio", currency=None, text="forecast 2026 P/E"),
             view_fact(4, "peer_reason", text="Runs short videos and live streams in the same market", company="Kuaishou")]
    row = SimpleNamespace(id="s1", cells={"Company": "NetEase"}, text="Sells online games to the same players", fact_ids=["f1"], ratio_ids=[], kind="judgement", citation_result=None)
    table = builder(facts)._table_peers({}, [row])[0]
    said = {cells[0]: cells[1] for cells in table.rows}
    assert said["NetEase"].startswith("Sells online games") and said["Kuaishou"].startswith("Runs short videos") and said["Meituan"] == NO_REASON
    assert any("forecast" in cells[2] for cells in table.rows if cells[0] == "Meituan")  # Of a report from before: never passed off as past earnings
    assert _gaps_in_tables({"peers": Part(key="peers", title="Peers", items=[table])}) == ["No reason is given for comparing with Meituan"]


def test_y10_coming_events_stand_first():
    made = builder([])
    dates = ["3 November 2026", "No date known", "March 2027", "2026-12-31", "15 January 2027", "2027"]
    assert sorted(dates, key=made._coming) == ["15 January 2027", "March 2027", "2027", "No date known", "2026-12-31", "3 November 2026"]


def test_y13_the_shareholders_are_never_cut():
    long = "MIH Internet Holdings B.V., controlled by Naspers Limited through its majority-owned subsidiary Prosus N.V., held 2,079,512,000 shares at 31 December 2025, which is 22.80% of all the shares in issue at that date"
    table = builder([view_fact(1, "substantial_shareholder", text=long, question="COM-1")])
    table._price, table._newest = (lambda: ("", None, "", None)), (lambda names: None)
    row = next(cells for cells in table._table_key_facts({}, [])[0].rows if cells[0] == "Main shareholders")
    assert "22.80% of all the shares in issue at that date" in row[1] and "…" not in row[1]


def test_y14_each_fact_stands_once_with_all_its_sources():
    facts = [view_fact(1, "shares_outstanding", "9120235999", unit="shares", currency=None, document="d1"), view_fact(2, "shares_outstanding", "9120235999", unit="shares", currency=None, document="d2"), view_fact(3, "shares_outstanding", "9120000000", unit="shares", currency=None, document="d3"),
             view_fact(4, "peer_pe", "15.1", company="NetEase", unit="ratio", currency=None), view_fact(5, "peer_pe", "15.1", company="NetEase Inc", unit="ratio", currency=None, document="d2"), view_fact(6, "shares_outstanding", "9120235999", unit="shares", currency=None, end=date(2024, 12, 31)),
             view_fact(7, "segment_revenue", "100", text="Games", scope="segment"), view_fact(8, "segment_revenue", "100", text="Cloud", scope="segment")]
    groups = [[fact.id for fact in same] for same in builder(facts)._once(facts)]
    assert groups == [["f1", "f2"], ["f3"], ["f4", "f5"], ["f6"], ["f7"], ["f8"]]  # A source with another figure stays a row of its own


def test_y15_the_final_check_looks_inside_the_tables():
    from app.export.record import _gaps_in_tables, Part, _table
    years = Part(key="results-over-time", title="Results over time", items=[_table("Full years", [("RMB million", 30), ("2024", 20), ("2025", 20), ("Change, 2025", 30)], [["Revenue", "1", "2", "+100%"], ["Operating cash flow", "Not found", "Not found", "–"]])])
    found = _gaps_in_tables({"results-over-time": years})
    assert found == ["“Results over time” has 2 full years and not three", "“Operating cash flow” in “Results over time” has no figure for any year"]


def test_y12_no_section_makes_more_points_than_it_may(store):
    """A live report had four main risks in "Our view", because a rewrite had split one sentence."""
    from app.agents.writing import keep_limits
    from app.data.store import new_id
    from app.schemas import Section, Sentence
    ctx, case = tencent(store, INCOME)
    report = store.start_report(case.id)
    say = lambda text, **cells: Sentence(id=new_id("sent"), text=text, kind="judgement", cells=cells)  # noqa: E731
    parts = [("One line", "The cash is there"), ("Reason", "Sales grew fast"), ("Reason", "Debt is low"), ("Reason", "Margins are wide"), ("Reason", "Users are loyal"), ("Main risk", "Spending rose sharply"), ("Main risk", "A court may fine it"), ("What would change it", "A new audited report")]
    store.save_section(case.id, report.id, Section(key="decision_summary", sentences=[say("Analysis result: Hold."), *(say(text, Part=part) for part, text in parts)]))
    store.save_section(case.id, report.id, Section(key="business", sentences=[say(text) for text in ("It sells games.", "It runs a chat app.", "It rents out computers.", "It lends small sums.", "It owns a studio.", "It publishes books.")]))
    assert keep_limits(ctx) == 4
    held = {section.key: section for section in store.report(case.id).sections}
    assert [sentence.cells.get("Part") for sentence in held["decision_summary"].sentences] == [None, "One line", "Reason", "Reason", "Reason", "Main risk", "What would change it"]
    assert len(held["business"].sentences) == 4 and keep_limits(ctx) == 0


def test_y12_what_we_couldnt_confirm_has_five_rows():
    from app.settings import report_formats
    assert report_formats()["shared"]["unconfirmed"]["most"] == 5


# ------------------------------------------------------------------ speed, with the same answers
def test_lookups_asked_for_together_run_together_and_keep_their_order(monkeypatch):
    import threading
    import time
    from app.agents import models
    from app.agents.models import ToolCall
    running, most, lock, log = 0, 0, threading.Lock(), []

    def slow(ctx, agent, name, arguments):
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        time.sleep(0.05)
        with lock:
            running -= 1
            log.append(arguments)
        return {"said": arguments}
    monkeypatch.setattr(models, "call_tool", slow)
    calls = [ToolCall(str(number), name, str(number)) for number, name in enumerate(["web_search", "read_page", "fetch_page", "save_fact", "save_fact", "read_page"])]
    assert [result["said"] for result in models._run_calls(None, "goal", calls)] == ["0", "1", "2", "3", "4", "5"]
    assert most == 3 and log[3:] == ["3", "4", "5"]  # Saving waits for what it needs, and never runs beside another save


def test_a_page_that_still_stands_in_the_conversation_isnt_sent_twice():
    from app.agents.models import _already_shown
    message = {"role": "tool", "content": "the whole page"}
    shown = {"page_1": (message, len(message["content"]))}
    assert _already_shown({"page_id": "page_1", "text": "the whole page"}, shown) and not _already_shown({"page_id": "page_2", "text": "x"}, shown) and not _already_shown({"error": "x"}, {})
    message["content"] = "the … [shortened]"  # An old page is cut when a conversation gets long
    assert not _already_shown({"page_id": "page_1", "text": "the whole page"}, shown)


def test_a_trace_says_which_thinking_level_was_really_used():
    from app.observe.trace import thinking_of
    assert [thinking_of(options) for options in ({}, {"reasoning_effort": "high"}, {"enable_thinking": False, "reasoning_effort": "low"})] == ["model default", "high", "off"]


def test_a_long_pdf_reads_the_same_on_several_cores(monkeypatch):
    import io
    from reportlab.pdfgen.canvas import Canvas
    from app.data import reader
    held = io.BytesIO()
    canvas = Canvas(held)
    for number in range(45):
        canvas.drawString(72, 700, f"Page {number + 1} says that revenue was RMB {number * 1000 + 7:,} million")
        canvas.showPage()
    canvas.save()
    together = reader._read_together(held.getvalue(), 45)
    shared = [page.text for page in reader.read_file(held.getvalue()).pages]
    monkeypatch.setattr(reader, "_read_together", lambda content, count: None)
    alone = [page.text for page in reader.read_file(held.getvalue()).pages]
    assert shared == alone and len(alone) == 45 and alone[44].startswith("Page 45 says")
    assert together is None or [index for index, _, _ in together] == list(range(45))  # None on a computer with one or two cores


def test_rows_of_one_table_never_contradict_each_other(store):
    """The new segment figures looked like one figure with four values, and a live run logged three contradictions that don't exist."""
    from app.agents.checking import possible_differences
    ctx, case = tencent(store, SUMMARY, SALES, SALES.replace("369,281", "371,000"))
    pages = store.pages(case.id)
    save = lambda page, name, value: store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="segment", item="segment_revenue", value=value, text_value=name, unit="currency", currency="RMB", scale="million", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), page_id=page.id, quote="Value-added Services", saved_by="code")  # noqa: E731
    save(pages[1], "Value-added Services", "369281")
    save(pages[1], "Marketing Services", "144973")
    assert possible_differences(ctx) == []
    save(pages[2], "Value-added services", "371000")  # Another page gives another figure for the same segment: that is a real difference
    assert [one["item"] for one in possible_differences(ctx)] == ["segment_revenue"]


# ------------------------------------------------------------------ thinking levels
def test_each_agent_gets_its_own_thinking_level():
    from app.agents.models import options_for
    level = lambda role, agent: options_for(role, agent).get("reasoning_effort")  # noqa: E731
    assert [level("research", agent) for agent in ("researcher_financial", "researcher_goal", "updater", "researcher_legal", "researcher_business", "intake")] == ["high", "high", "high", "low", "low", "low"]
    assert [level("check", agent) for agent in ("cross_checker", "passage_checker", "citation_checker", "gap_checker", "supervisor")] == ["high", "high", "high", "high", "low"]
    assert level("decide", "decision_run_1") == level("write", "writer_peers") == "high" and level("chat", "chat") == level("vision", "reader") == "low"
    assert all(options_for(role, "x")["max_tokens"] == 32000 for role in ("check", "decide", "write"))
    assert all(options_for("check", agent)["timeout"] == 60 for agent in ("passage_checker", "citation_checker", "gap_checker", "event_checker")) and options_for("check", "cross_checker")["timeout"] == 200  # A small check that hangs is asked again


def test_operating_profit_is_never_saved_as_ebitda(store):
    from app.tools import call_tool
    ctx, case = tencent(store, "Adjusted EBITDA reconciliation of the company\nFor the year ended 31 December 2025, RMB’Million\nNon-IFRS operating profit 280,656 237,811\nAdjusted EBITDA 336,427 277,012")
    page = store.pages(case.id)[0]
    save = lambda value, quote: call_tool(ctx, "financial", "save_fact", {"question_id": "EQ-7", "item": "adjusted_ebitda", "value": value, "unit": "currency", "currency": "RMB", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "page_id": page.id, "quote": quote})  # noqa: E731
    assert "doesn't name this figure" in save("280,656", "Non-IFRS operating profit 280,656 237,811")["error"]
    assert "fact_id" in save("336,427", "Adjusted EBITDA 336,427 277,012")


def test_y10_an_event_still_to_come_can_be_saved_with_its_day(store):
    """Nobody was told to look for them, so a report only had events from the past."""
    from app.agents.common import prompt
    from app.tools import call_tool
    ctx, case = tencent(store, "NOTICE OF BOARD MEETING\nA meeting of the board will be held on 18 March 2027 to approve the final results for the year ended 31 December 2026 and a final dividend, if any.")
    ctx.working_on = ["COM-3", "COM-5", "EQ-6"]
    saved = call_tool(ctx, "business", "save_fact", {"item": "coming_event", "text_value": "The board meets on 18 March 2027 to approve the results of 2026 and a final dividend", "period_end": "2027-03-18", "page_id": store.pages(case.id)[0].id, "quote": "A meeting of the board will be held on 18 March 2027 to approve the final results"})
    assert "fact_id" in saved and [fact.question_id for fact in store.facts(case.id) if fact.item == "coming_event"] == ["EQ-6"]
    assert "coming_event" in prompt("researcher_business")


def test_a_long_assignment_is_shared_out_in_round_one_only(store):
    from app.agents.context import Assignment
    from app.agents.research import shared_out
    ctx, case = tencent(store, INCOME)
    asked = Assignment("goal", ["EQ-1", "EQ-3", "EQ-4"], "Look at the peers")
    parts = shared_out(ctx, asked)
    assert [part.question_ids for part in parts] == [["EQ-3"], ["EQ-1", "EQ-4"]] and all(part.focus == asked.focus and part.researcher == "goal" and part.shared for part in parts)  # EQ-3 needs the most figures
    assert shared_out(ctx, Assignment("goal", ["EQ-1", "EQ-3"])) == [Assignment("goal", ["EQ-1", "EQ-3"])]
    ctx.round = 2
    assert shared_out(ctx, asked) == [asked]


def test_facts_are_checked_while_others_still_work_but_news_and_events_wait(store):
    from app.agents.checking import confirm_early
    ctx, case = tencent(store, "The company publishes games and runs a chat service for users in many countries.")
    page = store.pages(case.id)[0]
    save = lambda text, **more: store.add_fact(case.id, question_id="COM-3", company=case.company.legal_name, scope="group", item="products", text_value=text, page_id=page.id, quote="publishes games", **{"saved_by": "researcher_business", **more})  # noqa: E731
    mine, event, other = save("It publishes games for many users"), save("It publishes games and was fined", event_rule="A3.6-1"), save("It publishes games in many countries", saved_by="researcher_legal")
    confirm_early(ctx, "business")
    assert ctx.checked_facts == {mine.id}


# ------------------------------------------------------------------ what a whole new report still lacked
def test_earnings_per_share_are_read_for_each_period():
    from app.tools.statements import Line, share_earnings
    line = lambda item, start, end: Line(item, "1", D(1), "RMB", "million", start, end, "p", "row")  # noqa: E731
    half, old = (date(2026, 1, 1), date(2026, 6, 30)), (date(2025, 1, 1), date(2025, 6, 30))
    quarter, before = (date(2026, 4, 1), date(2026, 6, 30)), (date(2025, 4, 1), date(2025, 6, 30))
    page = "Earnings per share for profit attributable to equity\nholders of the Company (RMB per share)\n– basic 12(a) 6.207 6.115 12.639 11.367\n– diluted 12(b) 6.104 5.996 12.417 11.126"
    read = {line.start: line.value for line in share_earnings([("p", page)], [line("net_profit", *period) for period in (half, old, quarter, before)])}
    assert read == {quarter[0]: "6.104", before[0]: "5.996", half[0]: "12.417", old[0]: "11.126"} or read == {date(2026, 4, 1): "6.104", date(2025, 4, 1): "5.996", date(2026, 1, 1): "12.417", date(2025, 1, 1): "11.126"}
    release = "Earnings per share (in RMB per share)\n- basic 7.059 6.952 6.207\n- diluted 6.947 6.779 6.104\nNon-IFRS earnings per share (in RMB per share)\n- basic 7.382 7.769 7.581\n- diluted 7.227 7.575 7.433"
    assert [(line.value, line.currency, line.scale) for line in share_earnings([("p", release)], [line("net_profit", *quarter), line("net_profit", *before)])] == [("6.947", "RMB", "one"), ("6.779", "RMB", "one")]
    assert share_earnings([("p", release.replace("RMB", "HK cents"))], [line("net_profit", *quarter), line("net_profit", *before)]) == []  # Cents aren't dollars
    assert share_earnings([("p", release)], []) == []  # Nothing says which period a column is


def test_y11_every_missing_ratio_names_its_figure():
    made = builder([view_fact(1, "current_assets", "10"), view_fact(2, "current_liabilities", "5"), view_fact(3, "controlling_holder_shares", "5", unit="shares", currency=None)], left_out=[])
    made.data.ratios = [SimpleNamespace(case_name="base", variant="main", code=code, name=name, result="not_found", sets_level=True, level=None) for code, name in (("L7", "Quick ratio"), ("L15", "Hidden debt"), ("E8", "Pledged shares"), ("E9", "ROIC gap"))]
    text = " ".join(item.text for item in made._table_checks({}, []))
    assert "Quick ratio (needs inventory)" in text and "Hidden debt (needs guarantees given" in text and "Pledged shares (needs controlling holder" in text and "ROIC gap (needs cost of equity" in text
    assert "A figure that they need" not in text


def test_a_sentence_that_goes_on_from_a_row_stays_beside_it():
    """A live report began "Financial check" with "So the profit reported for that year was backed by cash". The sentence before it stood in the table."""
    made = builder([])
    say = lambda number, text, **more: SimpleNamespace(**{"id": f"s{number}", "text": text, "cells": {}, "ratio_ids": [], "fact_ids": [], "conflict_ids": [], "kind": "judgement", "citation_result": None, **more})  # noqa: E731
    made.ratios = {"r1": object()}
    row, next_one, alone = say(1, "Cash quality was 1.32x.", ratio_ids=["r1"]), say(2, "So the profit was backed by cash."), say(3, "Debt is low for its size.")
    made.goes_on, made.said = {}, lambda *keys: [row, next_one, alone]
    rows, rest = made._agent_rows({"key": "financial_check", "table": "checks"})
    assert rows == [row] and rest == [alone] and made.words(row).endswith("So the profit was backed by cash.")


def test_a_decimal_comma_is_a_decimal_point():
    from app.data.quotes import number_in_quote, with_points
    from app.tools.records import clean_number
    row = "| Tencent Holdings Ltd | SEHK:700 | 0,75 |"
    assert number_in_quote("0.75", row) and not number_in_quote("075", row) and not number_in_quote("75", row)
    assert clean_number("0,75") == "0.75" and clean_number("15,1") == "15.1" and clean_number("369,281") == "369281" and clean_number("1,234,567.8") == "1234567.8"
    assert with_points("751,766 660,257") == "751,766 660,257" and number_in_quote("751766", "Revenues 751,766 660,257") and with_points("13,1 x") == "13.1 x"


def test_the_cross_checker_gets_every_fact_and_each_source_once(store):
    from app.agents.checking import evidence_for, possible_differences
    ctx, case = tencent(store, INCOME, SALES, SALES.replace("751,766 660,257", "760,000 660,257"))
    pages = store.pages(case.id)
    save = lambda page, item, value, **more: store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="group", item=item, **{"value": value, "unit": "currency", "currency": "RMB", "scale": "million", "period_start": date(2025, 1, 1), "period_end": date(2025, 12, 31), "quote": "Revenues", "saved_by": "researcher_goal", **more}, page_id=page.id)  # noqa: E731
    one, two, fine = save(pages[1], "revenue", "751766"), save(pages[2], "revenue", "760000"), save(pages[1], "operating_profit", "241562")
    said = save(pages[1], "growth_story", None, text_value="Adverts grew fastest", unit=None, currency=None, scale="one", period_start=None)
    given = evidence_for(ctx, possible_differences(ctx))
    assert {fact["fact_id"] for fact in given["facts"]} == {one.id, two.id, said.id} and "facts_not_shown" not in given  # What is in doubt, or in words, comes whole
    assert fine.id in given["figures_that_agree"]["EQ-1"]["operating_profit, RMB million"] and "241562" in given["figures_that_agree"]["EQ-1"]["operating_profit, RMB million"]
    assert len(given["sources"]) == 1 and given["sources"]["S1"]["document_id"] and all(fact["source"].startswith("S1, page") and fact["quote"] for fact in given["facts"])


# ------------------------------------------------------------------ capital spending (A4.7): "all cash paid … take the figures from the cash flow statement"
INVESTING = """CONSOLIDATED STATEMENT OF CASH FLOWS
For the year ended 31 December 2025
2025 2024
RMB’Million RMB’Million
Cash flows from operating activities
Cash generated from operations 347,751 304,705
Income tax paid (44,699) (46,184)
Net cash flows generated from operating activities 303,052 258,521
Cash flows from investing activities
Payments for business combinations, net of cash acquired (11,541) (7,847)
Purchase of/prepayments for property, plant and equipment,
construction in progress and investment properties (87,482) (62,927)
Proceeds from disposal of property, plant and equipment 152 203
Purchase of/prepayments for intangible assets (25,399) (26,394)
Refund from/(payments for) land use rights 6 (6,727)
Payments for acquisition of investments in associates (24,637) (1,967)
Payments for acquisition of financial assets at fair value through
other comprehensive income (73,517) (14,022)
Interest received 14,534 14,913
Dividends received 6,500 3,521
Net cash flows used in investing activities (205,732) (122,187)"""


def test_capital_spending_is_every_payment_in_the_cash_flow_statement(store):
    """Two runs on Tencent gave HKD 796 and HKD 756 a share, because one used the company's own measure and the other only what it paid for property."""
    from app.tools import call_tool
    found = {line.end.year: (int(line.amount), line.sum) for line in statement_figures([("p", INVESTING)]) if line.item == "capital_spending"}
    assert found == {2025: (112875, "87,482 + 25,399 - 6"), 2024: (96048, "62,927 + 26,394 + 6,727")}
    ctx, case = tencent(store, SALES, INVESTING + "\n\f", "Capital expenditures (d) 79,198 76,760\nRMB million")
    pages = store.pages(case.id)
    fill_statements(ctx)
    own = call_tool(ctx, "financial", "save_fact", {"question_id": "EQ-2", "item": "capital_spending", "value": "79,198", "unit": "currency", "currency": "RMB", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "page_id": pages[-1].id, "quote": "Capital expenditures (d) 79,198 76,760"})
    assert "already added up all cash paid" in own["hint"]
    held = [(fact.item, fact.value) for fact in store.facts(case.id) if fact.item.startswith("capital_spending") and fact.period_end.year == 2025]
    assert sorted(held) == [("capital_spending", "112875"), ("capital_spending_stated", "79198")]


def test_what_code_added_up_comes_before_the_companys_own_measure():
    from app.rules.figures import _measure
    row = lambda quote, by: SimpleNamespace(item="capital_spending", quote=quote, saved_by=by)  # noqa: E731
    assert [_measure(row("Purchase of property (87,482)", "code")), _measure(row("Purchase of property, plant and equipment (87,482)", "researcher_goal")), _measure(row("Capital expenditures (d) 79,198", "researcher_goal"))] == [0, 1, 2]


# ------------------------------------------------------------------ found with a struggling company
NWD_SHEET = """Consolidated Statement of Financial Position
As at 30 June 2026
2026 2025
Note HK$m HK$m
Equity
Share capital 33 78,382.1 78,382.1
Total equity 184,816.4 206,736.9
Liabilities
Non-current liabilities
Long-term borrowings 36 124,078.4 143,942.1
Lease liabilities 37 1,565.1 3,415.1
131,333.9 155,882.0
Current liabilities
Creditors, accrued charges and contract liabilities 39 37,401.8 40,173.9
Current portion of long-term borrowings 36 23,856.0 6,520.0
Short-term borrowings 36 652.8 474.0
Lease liabilities 37 555.2 655.8
Total liabilities 206,880.6 213,528.1
Total equity and liabilities 391,697.0 420,265.0"""


def test_accounts_in_millions_with_a_decimal_are_read():
    """Code read nothing at all from New World's accounts, because "19,992.2" wasn't a number to it."""
    found = {line.item: (line.value, line.scale, line.sum) for line in statement_figures([("p", NWD_SHEET)]) if line.end.year == 2026}
    assert found["total_equity"][:2] == ("184,816.4", "million") and found["long_term_borrowings"][0] == "124,078.4" and found["total_liabilities"][0] == "206,880.6"
    assert found["short_term_debt"][0] == "24508.8" and "23,856.0" in found["short_term_debt"][2] and "652.8" in found["short_term_debt"][2]
    from app.tools.statements import _LINES
    import re as regex
    paid = next(pattern for where, _, pattern, name in _LINES if name == "dividends_paid")
    assert regex.fullmatch(paid, "dividends paid to the company’s shareholders") and not regex.fullmatch(paid, "dividends paid to non-controlling shareholders")


def test_one_page_has_one_unit(store):
    """A live run saved total assets in thousands beside equity in millions, and liabilities came to -47,083% of assets, "Healthy"."""
    from app.tools import call_tool
    ctx, case = tencent(store, "Financial Highlights\nFY2026 HK$m | FY2025 HK$m\nTotal assets | 391,697.0 | 420,265.0\nRevenues | 19,992.2 | 27,680.5\nCapital expenditure amounted to HK$11.8 billion in the year.")
    page = store.pages(case.id)[0]
    save = lambda item, value, scale, quote, start=None: call_tool(ctx, "goal", "save_fact", {"question_id": "EQ-1", "item": item, "value": value, "unit": "currency", "currency": "HKD", "scale": scale, "period_start": start, "period_end": "2026-06-30", "page_id": page.id, "quote": quote})  # noqa: E731
    assert "in millions, not in thousands" in save("total_assets", "391,697.0", "thousand", "Total assets | 391,697.0 | 420,265.0")["error"]
    assert "fact_id" in save("total_assets", "391,697.0", "million", "Total assets | 391,697.0 | 420,265.0")
    assert "fact_id" in save("capital_spending", "11.8", "billion", "Capital expenditure amounted to HK$11.8 billion", "2025-07-01")


def test_a_short_trading_halt_isnt_a_suspension(store):
    """A one-day halt before a rights issue was counted as a suspension, which is critical, and that alone made the decision "Sell"."""
    from app.agents.checking import confirm_events
    from app.tools import call_tool
    ctx, case = tencent(store, "13 Nov 2026 Trading Halt\nTrading in the shares has been suspended since 2 March 2026 and remains suspended.", share_price="2.5", share_price_currency="HKD", share_price_date=date(2026, 12, 31))
    page = store.pages(case.id)[0]
    save = lambda quote, day: call_tool(ctx, "legal", "save_fact", {"question_id": "COM-4", "item": "trading_suspended", "text_value": "Trading in the shares was suspended", "event_rule": "13.24A", "period_end": day, "page_id": page.id, "quote": quote})  # noqa: E731
    assert "doesn't say that this happened" in save("13 Nov 2026 Trading Halt", "2026-11-13")["error"]
    store.update_case(case.id, intake=case.intake.model_copy(update={"share_price": "2.5", "share_price_currency": "HKD", "share_price_date": date(2026, 12, 31)}))
    assert "fact_id" in save("Trading in the shares has been suspended since 2 March 2026", "2026-03-02")
    confirm_events(ctx)
    assert not any(fact.event_rule for fact in store.facts(case.id))  # There is a price of 31 December, so they trade again


def test_a_search_engines_page_is_no_source(store):
    from app.tools import call_tool
    ctx, case = tencent(store, INCOME)
    answer = call_tool(ctx, "business", "fetch_page", {"url": "https://html.duckduckgo.com/html/?q=Good+Company+news"})
    assert "isn't a source" in answer["error"] and len(store.documents(case.id)) == 1


def test_y10_the_newest_report_gives_the_segments(store):
    """Read in any order, the older report came first once. The table then had no change for a segment that was written with a star."""
    ctx, case = tencent(store, "Nothing to read here.")
    old = SALES.replace("31 December 2025\n2025 2024", "31 December 2024\n2024 2023").replace("369,281 319,168", "319,168 298,375").replace("Marketing Services 144,973 121,374", "Marketing Services* 121,374 101,482").replace("229,435 211,956", "211,956 203,763").replace("8,077 7,759", "7,759 5,395").replace("751,766 660,257", "660,257 609,015").replace("Operating profit 241,562 208,099", "Operating profit 208,099 160,074").replace("277,249 241,485", "241,485 161,324").replace("(47,448) (45,018)", "(45,018) (43,276)").replace("229,801 196,467", "196,467 118,048")
    for title, text, day in (("2024 report", old, date(2025, 4, 8)), ("2025 report", SALES, date(2026, 4, 9))):
        store.add_document(case.id, title=title, kind="upload", document_type="annual_report", tier="A", content=title.encode(), pages=[{"text": SUMMARY}, {"text": text}], published_on=day, origin=title)
    fill_statements(ctx)
    found = {(fact.text_value, fact.period_end.year): fact.value for fact in store.facts(case.id) if fact.item == "segment_revenue"}
    assert found["Marketing Services", 2025] == "144973" and found["Marketing Services", 2024] == "121374" and len(found) == 8


def test_the_report_never_talks_about_our_own_records(store):
    """A loan report explained a contradiction with an "extraction unit error", and listed "fetch_page failed" as missing information."""
    from app.tools.base import _record_gap
    from app.tools.records import _RECORD_KEEPING
    assert all(_RECORD_KEEPING.search(text) for text in ("Extraction unit error plus different scope", "the gap comes from a recording-unit error", "the stored figure itself is unusable"))
    assert not any(_RECORD_KEEPING.search(text) for text in ("The bank counts pledged deposits, and the company doesn't", "The unit holders approved it", "A restated figure replaces the old one"))
    ctx, case = tencent(store, INCOME)
    _record_gap(ctx, "goal", "fetch_page", {"url": "https://www.example.com/news/1"}, "The page didn't answer")
    assert [gap.item for gap in store.gaps(case.id)] == ["A page of www.example.com"]


def test_what_matters_most_stands_first_in_what_we_couldnt_confirm():
    gap = lambda item, question, reason="not_found": SimpleNamespace(item=item, question_id=question, reason=reason, request="Ask for it", tried=[])  # noqa: E731
    made = builder([], gaps=[gap("A page of www.example.com", "EQ-3", "error"), gap("Market shares", "COM-3"), gap("The cost of equity", "EQ-3")], coverage=[SimpleNamespace(id="EQ-3", critical=True), SimpleNamespace(id="COM-3", critical=False)])
    made.said = lambda *keys: []
    assert [row[0] for row in made.unconfirmed()[0].rows] == ["The cost of equity", "Market shares", "A page of www.example.com"]


# ------------------------------------------------------------------ without search credits
def test_reports_are_looked_for_again_when_the_person_gives_the_website(store):
    """Without search credits nobody finds the company's website. The person then gives it on the approval screen, and the bank's reports were never looked for."""
    from app.agents.crucial import company_key, tried_before
    ctx, case = tencent(store, INCOME)
    case = store.update_case(case.id, company=case.company.model_copy(update={"website": None}))
    run = store.start_run(case.id, {}, {}, {"own_reports": {"company": company_key(case), "website": None, "stored": [], "unread": []}})
    assert tried_before(store, case)
    case = store.update_case(case.id, company=case.company.model_copy(update={"website": "www.goodcompany.com"}))
    assert tried_before(store, case) is None
    store.save_run(run, state={"own_reports": {"company": company_key(case), "website": "https://goodcompany.com/ir", "stored": [], "unread": []}})
    assert tried_before(store, case)  # The same site was already looked at


def test_an_annual_report_with_a_calendar_behind_its_cover_is_one():
    from app.tools.research import is_annual_report
    audit = "Independent Auditor's Report to the Members of Good Bank"
    assert is_annual_report(["Celebrating 105 years\nAnnual Report\nGood Bank", "Financial calendar. 2024 interim results announced 22 August 2024", audit])
    assert not is_annual_report(["Announcement of annual results for the year. " * 20 + "The annual report will be sent to the shareholders", "x", audit])


def test_an_agent_cant_guess_addresses_for_ever(store):
    from app.data.net import Blocked
    from app.tools import call_tool
    ctx, case = tencent(store, INCOME)

    def missing(url):
        raise Blocked("This page doesn't exist")
    ctx.services.web = SimpleNamespace(fetch=missing)
    errors = [call_tool(ctx, "business", "fetch_page", {"url": f"https://www.example.com/report{number}.pdf"})["error"] for number in range(7)]
    assert [error.startswith("This page doesn't exist") for error in errors] == [True] * 5 + [False] * 2 and "don't guess any more" in errors[-1]
    ctx.known_links.add("https://www.example.com/real.pdf")
    assert "doesn't exist" in call_tool(ctx, "business", "fetch_page", {"url": "https://www.example.com/real.pdf"})["error"]  # A link from a page is still tried


def test_y8_the_first_line_names_what_the_valuation_needs():
    """A bank's report began with "Hold. Bull, base and bear target prices with probabilities, or the figures for the default DCF recipe wasn't found"."""
    from app.rules.equity import value_shares
    from app.rules.verdict import missing_reason
    from app.schemas import Intake
    price = Intake(share_price="15.44", share_price_currency="HKD")
    bank = value_shares(History(Figures("FY2025", {"return_on_equity": Fig(D("0.031"))}, "HKD", date(2025, 12, 31))), price, financial=True)
    assert missing_reason(bank.missing) == "The shares can't be valued, because its book value per share and the cost of equity weren't found"
    company = value_shares(History(Figures("FY2025", {"operating_cash_flow": Fig(D(100)), "capital_spending": Fig(D(300)), "shares_diluted": Fig(D(10)), "short_term_debt": Fig(D(1)), "long_term_debt": Fig(D(1)), "cash_unrestricted": Fig(D(1)), "revenue": Fig(D(100))}, "HKD", date(2025, 12, 31)),
                                   [Figures("FY2024", {"revenue": Fig(D(90))}, "HKD", date(2024, 12, 31))]), price)
    assert missing_reason(company.missing) == "The shares can't be valued with our method, because its cash flow is negative"


def test_y10_a_peer_without_a_reason_gets_one_and_never_its_own_ratio(store):
    """Without a stored reason, the writer repeated each peer's P/E, and two peers had nothing left after the source check."""
    from app.agents.writing import explain_peers
    from app.data.store import new_id
    from app.schemas import Section, Sentence
    from .scripted import ScriptedModels
    ctx, case = tencent(store, "P/E ratio (TTM) 14.6\nP/E ratio (TTM) 15.9\nP/E ratio (TTM) 11.3")
    ctx.services.models, page, report = ScriptedModels(), store.pages(case.id)[0], store.start_report(case.id)
    for name, value in (("NetEase", "14.6"), ("JD.com", "15.9"), ("Kuaishou", "11.3")):
        store.add_fact(case.id, question_id="EQ-3", company=name, scope="group", item="peer_pe", value=value, unit="ratio", period_end=date(2026, 12, 31), page_id=page.id, quote=f"P/E ratio (TTM) {value}", saved_by="researcher_goal")
    row = lambda name, text: Sentence(id=new_id("sent"), text=text, kind="judgement", cells={"Company": name})  # noqa: E731
    store.save_section(case.id, report.id, Section(key="peers", sentences=[row("NetEase", "Its trailing price-to-earnings ratio was 14.6"), row("Kuaishou", "It competes for the same advertisers")]))
    assert explain_peers(ctx) == 2
    told = {sentence.cells["Company"]: (sentence.text, sentence.kind) for section in store.report(case.id).sections if section.key == "peers" for sentence in section.sentences}
    assert told["NetEase"] == told["JD.com"] == ("Both sell online games to players in China", "judgement") and told["Kuaishou"][0] == "It competes for the same advertisers" and len(told) == 3
    assert explain_peers(ctx) == 0


def test_y10_the_segment_table_only_shows_full_years(store):
    from app.tools import call_tool
    full = lambda number, name, value, end: view_fact(number, "segment_revenue", value, text=name, scope="segment", end=date(end, 12, 31), start=date(end, 1, 1))  # noqa: E731
    facts = [full(1, "Games", "60", 2025), full(2, "Games", "50", 2024), full(3, "Cloud", "40", 2025), full(4, "Cloud", "40", 2024), full(5, "Gaming (VAS)", "60", 2025),
             view_fact(6, "segment_revenue", "35", text="Games", scope="segment", end=date(2026, 6, 30), start=date(2026, 1, 1))]
    table = builder(facts)._table_segments({}, [])[0]
    assert "31 December 2025" in table.caption and [cells[0] for cells in table.rows] == ["Games", "Cloud"] and [cells[3] for cells in table.rows] == ["+20%", "+0%"]
    ctx, case = tencent(store, SALES)
    refused = call_tool(ctx, "goal", "save_fact", {"question_id": "EQ-1", "item": "segment_revenue", "value": "369,281", "unit": "currency", "currency": "RMB", "scale": "million", "scope": "segment", "text_value": "Value-added Services segment revenue RMB369,281 million for the year", "period_start": "2025-01-01", "period_end": "2025-12-31", "page_id": store.pages(case.id)[0].id, "quote": "Value-added Services 369,281 319,168"})
    assert "only the segment's name" in refused["error"]


def test_dividend_cover_never_mixes_two_years():
    from app.rules.equity import equity_ratios
    from app.schemas import Intake
    def cover(paid_on):
        history = History(Figures("FY2026", {"earnings_per_share": Fig(D("-7.72")), "dividend_per_share": Fig(D("0.20"))}, "HKD", date(2026, 6, 30)), dates={"earnings_per_share": date(2026, 6, 30), "dividend_per_share": paid_on})
        return next(ratio for ratio in equity_ratios(history, Intake()) if ratio.code == "E4")
    assert cover(date(2024, 6, 30)).result == "not_found" and "aren't compared" in cover(date(2024, 6, 30)).notes[0]
    assert cover(date(2026, 9, 30)).value == "-38.6"


def test_the_first_line_is_a_reason_and_never_the_next_step():
    """An older loan report read "Lend with conditions" and under it "Send with conditions", which is the name of the next step."""
    made = builder([], decisions=[], started_without=[], valuation=None)
    made.summary, made.old, made.good, made.decision, made.said, made.section = [], False, True, None, lambda *keys: [], {}
    made.verdict = SimpleNamespace(verdict="lend_with_conditions", label="Lend with conditions", step="Send with conditions", rule_used="Any High finding", rule_reasons=["High findings in: Debt load"], missing_information=False, conditions=[], confidence="medium", confidence_reason="One question is open", settled_because=None, headline="Analysis result: Lend with conditions", review_status="Draft")
    made.goal = made.case.goal = "lender"
    made._sides = lambda: ([], "", [])
    assert made.view()[1] == "High findings in: Debt load."


def test_one_contract_that_ends_isnt_a_shutdown_and_minority_dividends_arent_the_companys(store):
    """New World's agreement for one mall ended. That was taken for a shutdown of the business, and its EBITDA was set to zero."""
    from app.tools import call_tool
    ctx, case = tencent(store, "An agreement was reached for the early termination of the 11 SKIES Agreement.\nAll casinos were closed by order of the government on 5 February 2026.\nDividends paid to non-controlling shareholders (180.6) (177.7)\nDividends paid to the Company’s shareholders (37,535) (28,859)\nHK$ million")
    page = store.pages(case.id)[0]
    event = lambda quote: call_tool(ctx, "business", "save_fact", {"question_id": "COM-5", "item": "business_stopped", "text_value": "The main business was shut down", "event_rule": "business_stopped", "period_end": "2026-09-30", "page_id": page.id, "quote": quote})  # noqa: E731
    assert "doesn't say that this happened" in event("An agreement was reached for the early termination of the 11 SKIES Agreement")["error"]
    assert "fact_id" in event("All casinos were closed by order of the government on 5 February 2026")
    paid = lambda value, quote: call_tool(ctx, "goal", "save_fact", {"question_id": "EQ-4", "item": "dividends_paid", "value": value, "unit": "currency", "currency": "HKD", "scale": "million", "period_start": "2025-07-01", "period_end": "2026-06-30", "page_id": page.id, "quote": quote})  # noqa: E731
    assert "minority shareholders" in paid("180.6", "Dividends paid to non-controlling shareholders (180.6) (177.7)")["error"]
    assert "fact_id" in paid("37,535", "Dividends paid to the Company’s shareholders (37,535) (28,859)")


def test_a_share_is_never_worth_less_than_nothing():
    """New World's report said "Estimated value HKD -60.20". Its debt is larger than the value of the business. The return stays a total loss, so the decision is the same."""
    from app.rules.equity import value_shares
    from app.schemas import Intake
    def year(end, sales, **more):
        return Figures(f"FY{end}", {name: Fig(D(value)) for name, value in {"operating_cash_flow": "100", "capital_spending": "0", "lease_payments": "0", "working_capital_change": "0", "revenue": sales, **more}.items()}, "HKD", date(end, 12, 31))
    history = History(year(2025, "105", cash_unrestricted="10", short_term_debt="1000", long_term_debt="90000", shares_diluted="10"), [year(2024, "100"), year(2023, "95")])
    value = value_shares(history, Intake(share_price="2.5", share_price_currency="HKD", cost_of_equity="0.10"))
    assert value.methods[0].value == 0 and set(value.methods[0].cases.values()) == {0} and value.expected_return == -1
    assert value.explained == ["The debt is larger than our value of the business, so nothing is left for the shares"]
    assert all(amount >= 0 for name, amount in value.dcf.items() if name.startswith("value_")) and not any(ratio.code == "DCF" and D(ratio.value) < 0 for ratio in value.ratios)
    assert all("-" not in ratio.display for ratio in value.ratios if ratio.code in ("DCF", "VALUE"))
