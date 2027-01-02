"""What the first loan report on a toy company got wrong (2 January 2027). Each fix is tested on other kinds of companies too, and on cases where the old behaviour must stay."""
from datetime import date
from decimal import Decimal

import httpx
import pytest
from app.agents.research import fill_exchange_rate, fill_statements
from app.rules.agree import Side, already_happened, amounts_added, both_true, opinions_added
from app.rules.changes import latest_changes
from app.rules.engine import Evidence, loan_amount, run_rules
from app.rules.figures import SourceInfo, build_history, leaves_out_rows
from app.rules.pressure import listed_pressure
from app.rules.results import Period, _Facts, _line
from app.schemas import Intake
from app.tools import call_tool
from app.tools.statements import Line, depreciation_in_notes, expense_notes, no_loans, statement_figures

from .builders import document, fact
from .conftest import make_case, make_questions
from .test_fix_list import RATES, WebReader
from .test_m2_tools import add_page, make_context
from .test_overnight_analysis import started

# ------------------------------------------------------------------ 1. two statements that can both be true
def side(words, item="note", amount=None):
    return Side(item, None if amount is None else Decimal(amount), words, words)


@pytest.mark.parametrize("one, two, fine", [
    (side("The Group did not have any bank borrowings", "short_term_debt", 0), side("Lease liabilities 1,030,000", "lease_liabilities_due_12m", "1030000"), True),
    (side("The company has no bank loans"), side("Lease liabilities of HK$12 million for its restaurants", "lease_liabilities_noncurrent", 12), True),
    (side("The company has no bank loans"), side("A term loan of HK$50 million from Bank of East Asia", "long_term_debt", 50), False),
    (side("The company has no bank loans"), side("Lease liabilities of HK$12 million and a bank loan of HK$50 million"), False),
    (side("No borrowings or lease liabilities"), side("Lease liabilities 1,030,000", "lease_liabilities_due_12m", "1030000"), False),
    (side("The Group was not involved in any material litigation"), side("One lawsuit against two former employees was concluded in 2025"), True),
    (side("The Group was not involved in any material litigation"), side("One lawsuit against a director was concluded in 2025"), False),
    (side("The Group was not involved in any material litigation"), side("The lawsuit was concluded and the company was ordered to pay HK$30 million"), False),
    (side("The Group was not involved in any material litigation"), side("The lawsuit of its supplier is still pending"), False),
    (side("Revenue was HK$100 million", "revenue", 100), side("Revenue was HK$140 million", "revenue", 140), False),
])
def test_only_statements_that_can_both_be_true_are_explained(one, two, fine):
    assert bool(both_true([one, two])) is fine and bool(both_true([two, one])) is fine


def test_an_explained_pair_doesnt_hold_the_decision_back_and_a_real_one_does(store):
    _, ctx, none = started(store, "The Group did not have any bank borrowings as of 31 December 2025.", goal="lender", document_type="annual_report")
    lease = add_page(store, ctx.case, "Lease liabilities 2,861,600")
    loan = add_page(store, ctx.case, "A bank loan of 500,000 falls due in 2027", kind="news")
    save = lambda page, item, words: call_tool(ctx, "financial", "save_fact", dict(question_id="LEN-3", item=item, text_value=words, page_id=page, quote=words))["fact_id"]  # noqa: E731
    first, second, third = save(none, "bank_debt_statement", "The Group did not have any bank borrowings as of 31 December 2025"), save(lease, "lease_statement", "Lease liabilities 2,861,600"), save(loan, "loan_news", "A bank loan of 500,000 falls due in 2027")
    log = lambda other: call_tool(ctx, "cross_checker", "log_conflict", dict(question_id="LEN-3", type="status", fact_ids=[first, other], likely_explanation="One says there is debt", settling_action="Ask the company for its list of debts", state="open"))  # noqa: E731
    assert "both statements can be true" in log(second)["note"].lower()
    assert log(third)["note"] == "Code sets the severity"
    assert sorted(conflict.state for conflict in store.conflicts(ctx.case_id)) == ["explained", "open"]


# ------------------------------------------------------------------ words and amounts that only the agent said
@pytest.mark.parametrize("words, refused", [
    ("The instalment is negligible beside the company's cash", "negligible"),
    ("Each instalment is approximately RMB 280,000", "280,000"),
    ("The loan is HK$10 million, repaid in 36 instalments", None),
])
def test_the_applicants_paper_is_only_quoted_with_what_it_says(store, words, refused):
    paper = "Amount requested: HK$10,000,000\nRepaid in 36 equal instalments"
    _, ctx, page = started(store, paper, goal="lender", document_type="loan_application", tier="D")
    answer = call_tool(ctx, "goal", "save_fact", dict(question_id="LEN-1", item="loan_terms", text_value=words, page_id=page, quote="Repaid in 36 equal instalments"))
    assert ("fact_id" in answer) is (refused is None), answer
    assert refused is None or refused in answer["error"]


def test_the_helpers_know_scales_and_words_of_the_page():
    assert opinions_added("The cover is ample", "The cover is ample") == [] and opinions_added("The cover is ample", "Cover 3.0") == ["ample"]
    assert amounts_added("HK$20 million", "HK$20,000,000") == [] and amounts_added("about 25", "HK$20,000,000") == ["25"]


def test_one_person_with_two_spellings_is_no_contradiction_until_the_characters_were_compared(store):
    _, ctx, report = started(store, "Mr. Moon Duk Il 文德一 was appointed as an executive director in 2026.", goal="lender", document_type="annual_report")
    news = add_page(store, ctx.case, "Wen De Yi was appointed as a director", "C", "news")
    save = lambda page, words: call_tool(ctx, "legal", "save_fact", dict(question_id="COM-1", item="director", text_value=words, page_id=page, quote=words))["fact_id"]  # noqa: E731
    ids = [save(report, "was appointed as an executive director in 2026"), save(news, "Wen De Yi was appointed as a director")]
    ids[0] = call_tool(ctx, "legal", "save_fact", dict(question_id="COM-1", item="new_director", text_value="Moon Duk Il was appointed", page_id=report, quote="Mr. Moon Duk Il 文德一 was appointed as an executive director in 2026"))["fact_id"]
    log = lambda why: call_tool(ctx, "cross_checker", "log_conflict", dict(question_id="COM-1", type="status", fact_ids=ids, likely_explanation=why, settling_action="Ask the company for its list of directors", state="open"))  # noqa: E731
    assert "文德一" in log("The report names Moon Duk Il and the news names Wen De Yi as the new director")["error"]
    assert "conflict_id" in log("Moon Duk Il is 文德一 and Wen De Yi is 溫德儀, so these are two directors")


@pytest.mark.parametrize("words, past", [
    ("Third-quarter sales fell 45% to 50%", True), ("The CFO resigned on 3 December 2026", True),
    ("The company will open 20 stores in March 2027", False), ("It announced a new factory that is due to open in 2027", False), ("Annual results on 25 March 2027", False),
])
def test_an_event_that_is_over_isnt_a_coming_one(words, past):
    assert already_happened(words) is past


# ------------------------------------------------------------------ 2. the loan in another currency than the accounts
@pytest.mark.parametrize("goal_case, rate", [(("RMB", "HKD"), ("1.17695", "RMB/HKD")), (("USD", "HKD"), None), (("HKD", "HKD"), None)])  # USD against HKD is the official peg
def test_a_loan_gets_the_official_rate_if_the_accounts_use_another_currency(store, goal_case, rate):
    accounts, asked = goal_case
    case = store.add_case(make_case(goal="lender", intake=Intake(amount="10000000", currency=asked, tenor_months=36)))
    store.set_questions(case.id, make_questions("lender"))
    page = add_page(store, case, "Revenue 1,000")
    store.add_fact(case.id, question_id="LEN-1", company=case.company.legal_name, scope="group", item="revenue", value="1000", currency=accounts, scale="million", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), page_id=page, quote="Revenue 1,000", saved_by="financial")
    ctx = make_context(store, case, web=WebReader(lambda url, host, address, headers: httpx.Response(200, json=RATES) if "er-eeri-daily" in url else httpx.Response(404)))
    added = fill_exchange_rate(ctx)
    found = [(one.value, one.text_value) for one in store.facts(case.id) if one.item == "fx_rate_closing"]
    assert (added, found) == ((1, [rate]) if rate else (0, []))


@pytest.mark.parametrize("accounts, asked, rates, wanted", [
    ("RMB", "HKD", [("RMB/HKD", "1.25", date(2026, 11, 30)), ("RMB/HKD", "1.10", date(2025, 12, 31))], "8.00"),  # The rate closest to today
    ("RMB", "EUR", [("RMB/HKD", "1.25", date(2026, 11, 30)), ("EUR/HKD", "9.00", date(2026, 11, 30))], "72.00"),
    ("USD", "HKD", [], "1.28"),
    ("HKD", "HKD", [], "10.00"),
    ("RMB", "HKD", [], None),  # No rate: never 1 to 1
])
def test_the_loan_is_tested_in_the_currency_of_the_accounts(accounts, asked, rates, wanted):
    case = loan_case(currency=asked)
    facts = [fact("revenue", "1000", case=case, currency=accounts)] + [fact("fx_rate_closing", value, case=case, text_value=pair, end=day, id=f"{pair}{day}") for pair, value, day in rates]
    amount = loan_amount(case, build_history(facts, {one.id: SourceInfo("A") for one in facts}, case.company.legal_name), [])
    assert (None if amount is None else f"{amount.value / 10**6:.2f}") == wanted


def loan_case(**intake):
    return make_case(goal="lender", intake=Intake(**{"amount": "10000000", "currency": "HKD", "tenor_months": 36, **intake}))


# ------------------------------------------------------------------ 3. depreciation with a row that got lost
ROWS = {
    "on one line": "Adjustments for:\nDepreciation of property, plant and equipment 398,202 286,481\n",
    "over two lines under the heading": "Adjustments for:\nDepreciation of property, plant and\nequipment 398,202 286,481\n",
    "after the heading": "Adjustments for: Depreciation of property, plant and equipment 398,202 286,481\n",
}


def worn(first_row):
    page = f"Cash generated from operations\n2025 2024\nRMB'000 RMB'000\nProfit before income tax 17,000,000 4,366,000\n{first_row}Amortisation of intangible assets 127,050 124,024\nDepreciation of right-of-use assets 592,713 452,318\nCash generated from operations 18,117,965 5,228,823"
    lines = [Line("revenue", "1", Decimal(1), "RMB", "thousand", date(year, 1, 1), date(year, 12, 31), "p", "r") for year in (2025, 2024)]
    return {line.end.year: int(line.amount) for line in depreciation_in_notes([("p", page)], lines)}


@pytest.mark.parametrize("layout", ROWS)
def test_depreciation_counts_every_row_whatever_the_layout(layout):
    assert worn(ROWS[layout]) == {2025: 1117965, 2024: 862823}


def test_a_table_by_segment_is_never_read_as_two_years():
    page = "Segment information\nSix months ended 30 June\n2026 2025\nRMB'000 RMB'000\nProfit before income tax 9,000 8,000 7,000 6,000\nDepreciation of property, plant and equipment 6,445 18,867 4,212 451,934\nAmortisation of intangible assets 1,000 2,000 3,000 4,000"
    lines = [Line("revenue", "1", Decimal(1), "RMB", "thousand", date(year, 1, 1), date(year, 6, 30), "p", "r") for year in (2026, 2025)]
    assert depreciation_in_notes([("p", page)], lines) == []


def test_costs_without_amortisation_dont_count_as_a_lost_row():
    page = "7 EXPENSES BY NATURE\nYear ended 31 December\n2025 2024\nRMB'000 RMB'000\nContent costs (excluding amortisation of intangible assets) 9,000 8,000\nDepreciation of property, plant and equipment 500 400\nAmortisation of intangible assets 300 200"
    assert {line.end.year: int(line.amount) for line in expense_notes([("p", page)])} == {2025: 800, 2024: 600}


def test_the_fuller_total_replaces_one_that_misses_a_row():
    case = make_case()
    part = lambda *values: [{"label": value, "value": value, "page_id": "page_A", "quote": f"row {value}"} for value in values]  # noqa: E731
    low = fact("depreciation_amortisation", "720", case=case, id="low", parts=part("127", "593"))
    full = fact("depreciation_amortisation", "1118", case=case, id="full", parts=part("398", "127", "593"))
    other = fact("depreciation_amortisation", "900", case=case, id="other", parts=part("800", "100"))
    assert leaves_out_rows(low, full) and not leaves_out_rows(full, low) and not leaves_out_rows(other, full)
    history = build_history([low, full], {one.id: SourceInfo("A") for one in (low, full)}, case.company.legal_name)
    assert history.current.get("depreciation_amortisation").value == Decimal("1118000000")


# ------------------------------------------------------------------ 4. restricted cash, longer deposits and a debt of zero
SHEET = """CONSOLIDATED STATEMENT OF FINANCIAL POSITION
As at 31 December 2025
2025 2024
HK$'000 HK$'000
Non-current assets
Restricted cash 2,658 2,000
Total non-current assets 2,658 2,000
Current assets
Term deposits with initial terms of over three months 3,449 3,511
Restricted cash 256,265 23,649
Cash and cash equivalents 900,000 800,000
Total current assets 1,159,714 827,160
Total assets 1,162,372 829,160
Current liabilities
Trade payables 100,000 90,000
{row}Total current liabilities 100,000 90,000
Total liabilities 100,000 90,000
Total equity 1,062,372 739,160"""


def test_both_rows_of_restricted_cash_count_and_longer_deposits_are_kept_apart():
    found = {(line.item, line.end.year): int(line.amount) for line in statement_figures([("p", SHEET.format(row=""))])}
    assert found["cash_restricted", 2025] == 258923 and found["cash_restricted", 2024] == 25649
    assert found["term_deposits", 2025] == 3449 and found["cash_unrestricted", 2025] == 900000


@pytest.mark.parametrize("row, words, zero", [
    ("", "As of 31 December 2025, the Group did not have any bank borrowings.", True),
    ("", "The Group had no outstanding borrowings as at 31 December 2025.", True),
    ("", "The Group had no outstanding borrowings as at 31 December 2024.", False),  # Another date
    ("", "The Group did not have any bank borrowings guaranteed by its directors as of 31 December 2025.", False),
    ("Convertible bonds 5,000 4,000\n", "As of 31 December 2025, the Group did not have any bank borrowings.", False),
    ("Bank borrowings 5,000 4,000\n", "As of 31 December 2025, the Group did not have any bank borrowings.", False),
    ("", "The Group repaid its loans.", False),
])
def test_debt_is_zero_only_if_the_report_says_it_and_the_balance_sheet_shows_none(row, words, zero):
    pages = [("p", SHEET.format(row=row)), ("q", words)]
    made = [line for line in no_loans(pages, statement_figures(pages)) if line.end.year == 2025]
    assert sorted(line.item for line in made) == (["long_term_debt", "short_term_debt"] if zero else [])
    assert all(line.amount == 0 and line.page_id == "q" for line in made)


def test_a_start_ups_cash_never_loses_its_restricted_cash_twice(store):
    saved = {}
    for goal in ("lender", "startup"):
        case = store.add_case(make_case(goal=goal))
        store.set_questions(case.id, make_questions(goal, status="open"))
        store.add_document(case.id, title="Accounts", kind="upload", document_type="annual_report", tier="A", content=f"{goal}{SHEET}".encode(), pages=[{"text": SHEET.format(row="")}], published_on=date(2026, 4, 1))
        fill_statements(make_context(store, case))
        saved[goal] = {one.item for one in store.facts(case.id)}
    assert "cash_restricted" in saved["lender"] and "cash_restricted" not in saved["startup"]


# ------------------------------------------------------------------ 5. EBITDA of a company that publishes none
def ebitda_row(*facts_of):
    rule = {"name": "EBITDA without one-offs", "items": ["adjusted_ebitda"], "sum_of": ["operating_profit", "depreciation_amortisation"], "sum_name": "EBITDA, before one-offs are taken out"}
    case = make_case()
    held = _Facts([fact(item, value, case=case, end=date(year, 12, 31)) for item, value, year in facts_of], {"page_A": document()}, case)
    line = _line(rule, [Period(date(2024, 12, 31)), Period(date(2025, 12, 31))], held)
    return line.name, [None if value is None else int(value / 10**6) for value in line.values]


def test_the_ebitda_row_is_worked_out_when_the_company_publishes_none():
    worked = ("operating_profit", "16890", 2025), ("depreciation_amortisation", "1118", 2025), ("operating_profit", "4154", 2024), ("depreciation_amortisation", "863", 2024)
    assert ebitda_row(*worked) == ("EBITDA, before one-offs are taken out", [5017, 18008])
    own = ("adjusted_ebitda", "19000", 2025), ("adjusted_ebitda", "5500", 2024)
    assert ebitda_row(*worked, *own) == ("EBITDA without one-offs", [5500, 19000])  # The company's own comes first
    assert ebitda_row(*own) == ("EBITDA without one-offs", [5500, 19000])
    assert ebitda_row(("operating_profit", "16890", 2025)) == ("EBITDA without one-offs", [None, None])  # Never from one half


# ------------------------------------------------------------------ 6. risks that no ratio shows
def half(item, value, year, case, **rest):
    return fact(item, value, case=case, start=date(year, 1, 1), end=date(year, 6, 30), **rest)


def weighed(facts, case, documents=None):
    documents = documents or {"page_A": document(published=date(2026, 9, 1)), "page_C": document("C", "news", date(2026, 11, 1))}
    sources = {one.id: SourceInfo(documents[one.page_id].tier, documents[one.page_id].published_on) for one in facts}
    return {finding.code: finding for finding in listed_pressure(facts, sources, documents, case.company.legal_name)}


def test_payouts_above_the_cash_that_came_in_are_listed():
    case = loan_case()
    flow = half("operating_cash_flow", "3637.3", 2026, case)
    found = weighed([flow, half("dividends_paid", "3149.4", 2026, case), half("share_buybacks", "1545.7", 2026, case)], case)["payouts-above-cash"]
    assert "dividends of RMB 3,149.4 million and share buybacks of RMB 1,545.7 million" in found.summary and not found.counts and found.severity == "low"
    assert weighed([flow, half("dividends_paid", "3149.4", 2026, case)], case) == {}  # Dividends alone are covered
    assert weighed([half("operating_cash_flow", "5000", 2026, case), half("dividends_paid", "3149.4", 2026, case), half("share_buybacks", "1545.7", 2026, case)], case) == {}


@pytest.mark.parametrize("words, listed", [
    ("Third-quarter revenue fell 45% to 50% from a year earlier", "45% to 50%"),
    ("Sales dropped by 38% in the quarter", "38%"),
    ("Revenue fell 12% in the quarter", None),
    ("Overseas revenue fell 60% in the quarter", None),
    ("Revenue fell 70% to 75% in the Americas, 65% to 70% in Asia-Pacific", None),
    ("Revenue fell 60% in its main market", None),
    ("GDS Holdings Limited said its third-quarter revenue fell 45% to 50% from a year earlier, as sales weakened in every market", "45% to 50%"),
    ("Revenue could fall 50% next year", None),
    ("Revenue rose 50% in the quarter", None),
])
def test_a_fall_in_sales_that_is_worse_than_our_severe_case_is_listed(words, listed):
    case = loan_case()
    year = [fact("revenue", "37120", case=case)]
    news = fact("sales_update", None, case=case, text_value=words, page="page_C", end=date(2026, 9, 30)).model_copy(update={"quote": words})
    found = weighed([*year, news], case).get("sales-fall-above-stress")
    assert (found is not None) is (listed is not None)
    assert listed is None or f"Sales fell {listed}" in found.summary


@pytest.mark.parametrize("name", ["Pop Mart International Group Limited", "China Retail Holdings Limited", "Asia Products International Co., Ltd."])
def test_the_name_of_a_company_is_never_taken_for_a_region(name):
    case = make_case(name=name, intake=Intake(amount="10000000", currency="HKD", tenor_months=36))
    for words in (f"{name} said its revenue fell 45% in the quarter", f"{' '.join(name.split()[:2])}'s revenue fell 45% in the quarter"):
        news = fact("sales_update", None, case=case, text_value=words, page="page_C", end=date(2026, 9, 30)).model_copy(update={"quote": words})
        assert "sales-fall-above-stress" in weighed([fact("revenue", "1000", case=case), news], case)


def test_a_fall_that_the_companys_own_figures_show_counts_too():
    case = loan_case()
    found = weighed([fact("revenue", "1000", case=case), half("revenue", "300", 2026, case), half("revenue", "500", 2025, case)], case)
    assert "Sales fell 40%" in found["sales-fall-above-stress"].summary
    assert weighed([fact("revenue", "1000", case=case), half("revenue", "450", 2026, case), half("revenue", "500", 2025, case)], case) == {}


@pytest.mark.parametrize("words, listed", [
    ("Purchases from the five largest suppliers accounted for 63.5% of total purchases and purchases from the largest supplier accounted for 34.6%", "34.6% of purchases, and the five largest for 63.5%"),
    ("The largest supplier accounted for 41% of purchases", "41% of purchases."),
    ("The largest supplier accounted for 9% of purchases", None),
    ("The largest supplier accounted for less than 30% of purchases", None),
    ("The largest customer accounted for 41% of revenue", None),
])
def test_reliance_on_one_supplier_is_listed(words, listed):
    case = loan_case()
    found = weighed([fact("supplier_share", None, case=case, text_value=words)], case).get("supplier-reliance")
    assert (found is not None) is (listed is not None) and (listed is None or listed in found.summary)


def test_listed_risks_are_only_for_loans_to_ordinary_companies_and_never_change_the_result():
    words = "The largest supplier accounted for 41% of purchases"
    results = {}
    for name, extra in (("without", []), ("with", [words])):
        case = loan_case()
        facts = [fact("revenue", "1000", case=case), fact("operating_profit", "300", case=case), *(fact("supplier_share", None, case=case, text_value=one) for one in extra)]
        results[name] = run_rules(Evidence(case, facts, {"page_A": document()}, make_questions("lender")))
    assert any(finding.code == "supplier-reliance" for finding in results["with"].findings)
    assert results["with"].allowed.verdict == results["without"].allowed.verdict
    case = make_case(goal="equity")
    shares = run_rules(Evidence(case, [fact("revenue", "1000", case=case), fact("supplier_share", None, case=case, text_value=words)], {"page_A": document()}, make_questions("equity")))
    assert not any(finding.code == "supplier-reliance" for finding in shares.findings)


def test_more_tax_explains_less_cash():
    case = loan_case()

    def changes(tax_now, tax_before):
        facts = [fact("operating_cash_flow", "10865", case=case), fact("revenue", "37120", case=case), half("operating_cash_flow", "3637.3", 2026, case), half("operating_cash_flow", "5977.5", 2025, case), half("cash_tax", tax_now, 2026, case), half("cash_tax", tax_before, 2025, case)]
        return [one.words for one in latest_changes(facts, {one.id: SourceInfo("A", date(2026, 9, 1)) for one in facts}, case.company.legal_name)]
    told = next(words for words in changes("3219.7", "1189.6") if "Income tax paid" in words)
    assert "RMB 3,219.7 million" in told and "87% of the fall" in told
    assert not any("Income tax paid" in words for words in changes("1200", "1189.6"))


def test_a_change_of_directors_that_is_over_isnt_called_planned():
    from app.settings import event_rules
    assert "lanned" not in event_rules()["management_change"]["text"]
