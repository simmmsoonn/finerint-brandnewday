"""Part 1 of the overnight plan: the accounts are read and checked by code before any agent works with them. Harbour Mills is invented."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.agents import research
from app.data.structure import structured
from app.rules.checks import judge
from app.rules.figures import SourceInfo, build_history, same_company
from app.schemas import Company, Fact
from app.tools import call_tool
from app.tools.statements import statement_figures

from .conftest import make_case, make_questions
from .test_m2_tools import add_page, make_context

NAME = "Harbour Mills Holdings Limited"
NOTE = """31 Note to the consolidated cash flow statement
(a) Reconciliation of profit before taxation to net cash generated from operations
For the year ended March 31, 2026
2026 2025
US$’000 US$’000
Profit before taxation 2,000 1,500
Finance costs 300 250
Depreciation of property, plant and equipment 500 450
Depreciation of right-of-use assets 120 110
Amortization of intangible assets 80 70
Amortisation of bank charges on loans 9 8
Increase in inventories (400) (200)
Net cash generated from operations 2,609 2,188"""
CASH = """Consolidated cash flow statement
For the {length} March 31, 2026
2026 2025
Note US$’000 US$’000
Cash flows from operating activities
Net cash generated from operations 31(a) 2,609 2,188
Tax paid (300) (250)
Net cash generated from operating activities 2,309 1,938
Cash flows from investing activities
Purchase of property, plant and equipment (600) (500)
Payment for intangible assets (200) (150)
Net cash used in investing activities (800) (650)
Cash flows from financing activities {note}
Dividends paid (400) (380)
Dividends paid to non-controlling interests (100) (90)
Total dividends paid (500) (470)
Net cash used in financing activities (1,000) (940)"""
SHEET = """Consolidated balance sheet
At March 31, 2026
2026 2025
Note US$’000 US$’000
Current assets
Inventories 9 4,000 3,600
Cash and cash equivalents 2,000 1,800
6,000 5,400
Total assets 6,000 5,400
Equity
Total equity 2,000 1,900
Non-current liabilities
Borrowings 24 1,000 1,200
Deferred revenue 300 250
1,300 1,450
Current liabilities
Trade payables 21 2,200 1,650
Deferred revenue 500 400
2,700 2,050
Total liabilities 4,000 3,500"""


def found(*pages: str) -> dict[tuple[str, str], str]:
    return {(line.item, str(line.end)): str(line.amount) for line in statement_figures([(f"page_{number}", text) for number, text in enumerate(pages)])}


def case_with(store, *pages: str, goal="lender", tier="A", **rest):
    case = store.add_case(make_case(goal=goal, as_of=date(2026, 12, 30), company=Company(legal_name=NAME, stock_code="9999.HK", listed_on_hkex=True, confirmed_by_user=True), **rest))
    store.set_questions(case.id, make_questions(goal, status="open"))
    return case, make_context(store, case), [add_page(store, case, page, **({"tier": tier} if tier != "A" else {})) for page in pages]


def save(ctx, page_id, **rest):
    return call_tool(ctx, "financial", "save_fact", {"question_id": "LEN-2", "item": "revenue", "currency": "USD", "scale": "thousand", "period_start": "2025-04-01", "period_end": "2026-03-31", "page_id": page_id, **rest})


# ------------------------------------------------------------------ the reader
def test_depreciation_is_added_up_from_the_note_and_checks_itself():
    line = next(line for line in statement_figures([("p", CASH.format(length="year ended", note="")), ("n", NOTE)]) if line.item == "depreciation_amortisation" and line.end == date(2026, 3, 31))
    assert line.amount == 700 and [piece.value for piece in line.pieces] == ["500", "120", "80"]  # Without the charges on loans, which are a finance cost
    assert line.check and "together" in line.check


def test_a_note_whose_rows_dont_come_to_its_last_row_isnt_called_checked():
    line = next(line for line in statement_figures([("n", NOTE.replace("2,609", "3,000"))]) if line.item == "depreciation_amortisation" and line.end == date(2026, 3, 31))
    assert line.amount == 700 and line.check is None


@pytest.mark.parametrize("length", ["year ended", "12 months ended", "twelve months ended"])
def test_a_full_year_can_be_called_twelve_months(length):  # C12
    assert found(CASH.format(length=length, note=""))[("operating_cash_flow", "2026-03-31")] == "2309"


@pytest.mark.parametrize("note", ["", "31(b)", "31"])
def test_a_total_isnt_added_to_its_own_rows_whatever_the_note_number(note):  # C8 and C9
    figures = found(CASH.format(length="year ended", note=note))
    assert figures[("dividends_and_distributions", "2026-03-31")] == "500" and figures[("capital_spending", "2026-03-31")] == "800"


def test_money_from_customers_is_the_current_and_the_later_part_together():
    assert found(SHEET)[("customer_advances", "2026-03-31")] == "800"


def test_the_balance_sheet_confirms_itself():
    checks = {line.item: line.check for line in statement_figures([("p", SHEET)]) if line.end == date(2026, 3, 31)}
    assert all(checks[item] for item in ("total_assets", "total_liabilities", "total_equity", "current_liabilities"))
    assert statement_figures([("p", SHEET.replace("Total liabilities 4,000", "Total liabilities 4,900"))]) == []  # One that doesn't balance was read wrong, so nothing of it is used


def test_a_page_in_two_languages_is_read_like_any_other():
    page = """Consolidated Statement of Profit or Loss
綜合損益表
For the year ended 31st March 2026 截至二零二六年三月三十一日止年度
(Expressed in Hong Kong dollars) (以港幣計算)
2026 2025
Note 二零二六年 二零二五年
附註 $’000 千元 $’000 千元
Revenue
3 6,061 6,273
收入
Cost of sales 銷售成本 (2,967) (3,056)
Profit before taxation 除稅前溢利 404 316
Income tax 所得稅 (122) (76)
Profit for the year 本年度溢利 282 240"""
    figures = found(page)
    assert figures[("revenue", "2026-03-31")] == "6061" and figures[("net_profit", "2026-03-31")] == "282" and figures[("cost_of_sales", "2025-03-31")] == "3056"


def test_a_quarter_printed_between_the_half_years_is_skipped():
    page = """Consolidated income statement
3 months ended 6 months ended 3 months ended 6 months ended
September 30, September 30, September 30, September 30,
2026 2026 2025 2025
US$’000 US$’000 US$’000 US$’000
Revenue 2 30,237 57,180 20,452 39,281
Cost of sales (25,396) (47,887) (17,305) (33,360)
Profit before taxation 1,000 2,000 900 1,800
Profit for the period 800 1,600 700 1,400"""
    figures = found(page)
    assert figures[("revenue", "2026-09-30")] == "57180" and figures[("revenue", "2025-09-30")] == "39281"


# ------------------------------------------------------------------ what the agents receive
def test_every_number_of_a_table_carries_its_period_and_keeps_its_exact_words():
    blocks = structured("Consolidated income statement\nFor the year ended March 31, 2026\n2026 2025\nUS$’000 US$’000\nRevenue 5 83,074 69,076\nOther income 12 11")
    table = next(block["table"] for block in blocks if "table" in block)
    assert (table["currency"], table["scale"]) == ("USD", "thousand")
    assert table["rows"][0] == {"row": "Revenue 5 83,074 69,076", "values": {"2025-04-01 to 2026-03-31": "83,074", "2024-04-01 to 2025-03-31": "69,076"}}


def test_a_table_whose_columns_arent_certain_says_so():
    table = next(block["table"] for block in structured("Segments\nRevenue 83,074 69,076 1,000\nOther 12,000 11,000 900") if "table" in block)
    assert "unclear" in table["columns"] and "values" not in table["rows"][0]


def test_researchers_get_a_table_of_what_is_known_and_what_is_missing(store):
    case, ctx, _ = case_with(store, CASH.format(length="year ended", note=""), SHEET, NOTE)
    research.read_by_code(ctx)
    rows = research.figure_table(ctx, ["depreciation_amortisation", "total_assets", "operating_profit"])
    first = next(row for row in rows if row.get("to") == "2026-03-31")
    assert (first["name"], first["amount"], first["scale"], first["currency"], first["from"], first["status"]) == ("depreciation_amortisation", "700", "thousand", "USD", "2025-04-01", "checked")
    assert {"name": "operating_profit", "status": "not found"} in rows
    fact = next(fact for fact in store.facts(case.id) if fact.id == first["fact_id"])
    assert [(part.label, part.value) for part in fact.parts] == [("depreciation of property, plant and equipment", "500"), ("depreciation of right-of-use assets", "120"), ("amortization of intangible assets", "80")] or len(fact.parts) == 3


# ------------------------------------------------------------------ saving
INCOME = "Consolidated income statement\nFor the year ended March 31, 2026\n2026 2025\nUS$’000 US$’000\nRevenue 5 83,074 69,076\nGross profit 12,809 11,098"


def test_last_years_number_cant_be_saved_as_this_years(store):  # A1
    _, ctx, (page,) = case_with(store, INCOME)
    refused = save(ctx, page, value="69,076", quote="Revenue 5 83,074 69,076")
    assert "stands under 2024-04-01 to 2025-03-31" in refused["error"] and "83,074" in refused["error"]
    assert "fact_id" in save(ctx, page, value="83,074", quote="Revenue 5 83,074 69,076")
    assert "fact_id" in save(ctx, page, value="69,076", quote="Revenue 5 83,074 69,076", period_start="2024-04-01", period_end="2025-03-31")


@pytest.mark.parametrize("wrong", [{"scale": "million"}, {"currency": "HKD"}])
def test_the_unit_has_to_be_the_tables_own(store, wrong):  # A2
    _, ctx, (page,) = case_with(store, INCOME)
    assert "USD thousand" in save(ctx, page, value="83,074", quote="Revenue 5 83,074 69,076", **wrong)["error"]


def test_a_number_under_an_unknown_name_is_sent_back_once(store):  # A3
    _, ctx, (page,) = case_with(store, INCOME)
    quote = "Revenue 5 83,074 69,076"
    assert "revenue" in save(ctx, page, item="total_revenue_of_year", value="83,074", quote=quote)["error"]
    assert "fact_id" in save(ctx, page, item="total_revenue_of_year", value="83,074", quote=quote, text_value="Sales of the mills in the north, which the report names by themselves")


@pytest.mark.parametrize("company", ["Harbour Mills Textiles Limited", "Harbour Limited", "Harbour"])
def test_a_parents_or_sisters_figure_isnt_the_companys_own(store, company):  # A4, A19, A32
    _, ctx, (page,) = case_with(store, INCOME)
    assert "error" in save(ctx, page, company=company, value="83,074", quote="Revenue 5 83,074 69,076")
    assert not same_company(company, NAME)


def test_the_same_company_under_its_usual_names():
    assert same_company("Harbour Mills", NAME) and same_company("Harbour Mills Holdings Ltd (HKEX: 9999) and its subsidiaries", NAME)
    assert not same_company("China Harbour Mills Holdings Limited", NAME)


PARTS = "Notes\nFor the year ended March 31, 2026\n2026 2025\nUS$’000 US$’000\nDepreciation of plant 500 450\nDepreciation of leases 120 110\nAmortisation 80 70\nTotal 700 630"


def test_code_adds_up_rows_and_refuses_their_total_among_them(store):
    _, ctx, (page,) = case_with(store, PARTS)
    part = lambda label, value, quote: {"label": label, "value": value, "page_id": page, "quote": quote}  # noqa: E731
    rows = [part("Plant", "500", "Depreciation of plant 500 450"), part("Leases", "120", "Depreciation of leases 120 110"), part("Amortisation", "80", "Amortisation 80 70")]
    give = lambda parts, **rest: save(ctx, page, item="depreciation_amortisation", quote=parts[0]["quote"], parts=parts, **rest)  # noqa: E731
    assert "total of the other rows" in give([*rows, part("Total", "700", "Total 700 630")])["error"]
    assert "isn't in the quote" in give([rows[0], part("Leases", "121", "Depreciation of leases 120 110")])["error"]
    assert "come to 700" in give(rows, value="710")["error"]
    saved = give(rows)
    fact = next(fact for fact in ctx.store.facts(ctx.case_id) if fact.id == saved["fact_id"])
    assert fact.value == "700" and len(fact.parts) == 3


def test_a_forecast_never_replaces_a_real_year(store):  # A24
    _, ctx, (page,) = case_with(store, "Plan\nRevenue 2027 expected US$ 90,000 thousand\nRevenue year to March 31, 2026 US$ 83,074 thousand")
    later = save(ctx, page, value="90,000", quote="Revenue 2027 expected US$ 90,000 thousand", period_start="2026-04-01", period_end="2027-03-31")
    assert "forecast" in later["note"]
    save(ctx, page, value="83,074", quote="Revenue year to March 31, 2026 US$ 83,074 thousand")
    facts = ctx.store.facts(ctx.case_id)
    history = build_history(facts, {fact.id: SourceInfo("A") for fact in facts}, NAME)
    assert history.current.period_end == date(2026, 3, 31) and history.current.values["revenue"].value == 83074000


# ------------------------------------------------------------------ the checks between figures
def figure(item, value, *, end=date(2026, 3, 31), start=date(2025, 4, 1), by="researcher_financial", status="not_checked", page="p1", **rest) -> Fact:
    return Fact(id=f"fact_{item}_{value}_{end}", case_id="c", question_id="LEN-2", company=NAME, item=item, value=value, unit="currency", currency="USD", scale=rest.pop("scale", "thousand"), period_start=start, period_end=end, page_id=page, quote="as printed", saved_by=by, status=status, **rest)


def judged(*facts: Fact) -> dict[str, str]:
    return {fact_id: status for fact_id, (status, _) in judge(facts, {fact.id: SourceInfo("A", date(2026, 6, 30)) for fact in facts}, NAME).items()}


def test_a_part_saved_as_the_whole_doesnt_agree_and_isnt_used():
    whole, part = figure("depreciation_amortisation", "1418231", by="code", status="checked"), figure("depreciation_amortisation", "373154", page="p2")
    assert judged(whole, part)[part.id] == "disagrees"
    history = build_history([part.model_copy(update={"status": "disagrees", "check": "The accounts show more"}), whole], {fact.id: SourceInfo("A") for fact in (whole, part)}, NAME)
    assert history.current.values["depreciation_amortisation"].value == 1418231000


def test_an_older_report_doesnt_overrule_a_newer_one():
    old, new = figure("revenue", "1000", by="code", status="checked"), figure("revenue", "1100", page="p2")
    status = judge([old, new], {old.id: SourceInfo("A", date(2025, 6, 30)), new.id: SourceInfo("A", date(2026, 6, 30))}, NAME)[new.id]
    assert status[0] == "not_checked" and "older report" in status[1]


def test_a_jump_of_a_thousand_times_is_stopped():  # A2
    this, last = figure("revenue", "83074", scale="million"), figure("revenue", "69076", end=date(2025, 3, 31), start=date(2024, 4, 1), by="code", status="checked")
    assert judged(this, last)[this.id] == "disagrees"


def test_two_names_for_one_line_are_compared():  # A5
    line, total = figure("short_term_borrowings", "900", start=None, by="code", status="checked"), figure("short_term_debt", "400", start=None, page="p2")
    assert judged(line, total)[total.id] == "disagrees"
    more = figure("short_term_debt", "950", start=None, page="p2")  # With leases in it, the total can be higher
    assert judged(line, more)[more.id] == "not_checked"


def test_a_figure_that_doesnt_agree_is_named_when_nothing_replaces_it():
    wrong = figure("inventory", "5", start=None).model_copy(update={"status": "disagrees", "check": "It is about 1,000 times less"})
    history = build_history([wrong, figure("revenue", "100")], {wrong.id: SourceInfo("A"), "fact_revenue_100_2026-03-31": SourceInfo("A")}, NAME)
    assert "inventory" not in history.current.values and any("inventory" in note and "1,000 times less" in note for note in history.notes)


def test_a_wrong_figure_of_an_agent_doesnt_keep_the_right_one_out(store):  # L6
    case, ctx, pages = case_with(store, CASH.format(length="year ended", note=""), NOTE, "Segment A\nDepreciation and amortisation US$ 373 thousand")
    save(ctx, pages[2], item="depreciation_amortisation", value="373", quote="Depreciation and amortisation US$ 373 thousand")
    research.read_by_code(ctx)
    held = {fact.value: fact.status for fact in store.facts(case.id) if fact.item == "depreciation_amortisation" and fact.period_end == date(2026, 3, 31)}
    assert held == {"373": "disagrees", "700": "checked"}
    assert Decimal(700000) == build_history(store.facts(case.id), {fact.id: SourceInfo("A") for fact in store.facts(case.id)}, NAME).current.values["depreciation_amortisation"].value
