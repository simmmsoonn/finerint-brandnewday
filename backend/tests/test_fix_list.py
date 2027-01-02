"""The fix lists of 1 January 2027, from a test run on Tencent. Every fix has to work for any company."""
from datetime import date, timedelta
from decimal import Decimal

import httpx
import pytest

from app.agents.checking import missing_interim
from app.agents.crucial import company_key, drop_early, expected_years, looks_like, needs, refresh_without, started_without, tried_before
from app.agents.explain import true_ratios
from app.agents.gaps import in_order, tidy_gaps
from app.agents.graph import begin_run
from app.agents.research import _fill, _look_for_peers, fill_exchange_rate, missing_peers
from app.agents.formats import written_sections
from app.agents.selecting import explained_twice, fallback, for_section, key_lines, price_lines, rank_facts, wrong_direction
from app.data.net import WebReader
from app.rules.changes import latest_changes, say
from app.rules.figures import Figures, SourceInfo
from app.rules.lender import same_debt_parts
from app.rules.prices import price_problem
from app.schemas import Company, Fact, Finding, Gap, Intake, Question, Ratio, Report, Section, Sentence
from app.tools import call_tool
from app.tools.base import ToolProblem
from app.tools.research import check_query
from app.tools.services import SearchHit
from app.tools.statements import stated_free_cash, statement_figures

from .builders import document
from .conftest import GDS, make_case, make_questions, register
from .fakes import FakeEdgar, FakeSearch, make_context, pdf_file, web
from .scripted import ScriptedModels
from .test_m4_api import make_client, new_case, until, upload


def fact(number: int, item: str, value: str, end: date, start: date | None = None, **rest) -> Fact:
    return Fact(id=f"fact_{number}", case_id="case", question_id="EQ-2", company=rest.pop("company", GDS), scope="group", item=item, value=value, unit="currency", currency=rest.pop("currency", "RMB"), scale=rest.pop("scale", "million"), period_start=start, period_end=end, page_id="page", quote=f"{item} {value}", saved_by="test", **rest)


# ------------------------------------------------------------------ 11: a year is compared only with a year that has the same debt
def test_a_year_without_its_bonds_is_never_compared_with_one_that_has_them():
    whole = Figures.of({"total_debt_reported": "400000", "short_term_borrowings": "50000", "long_term_borrowings": "200000"})
    loans = Figures.of({"short_term_borrowings": "52000", "long_term_borrowings": "146000"})
    assert not same_debt_parts(whole, loans) and not same_debt_parts(loans, whole)
    assert same_debt_parts(loans, Figures.of({"short_term_borrowings": "10", "long_term_borrowings": "90000"}))  # Bank loans only, in both years
    assert same_debt_parts(whole, Figures.of({"short_term_debt": "60000", "long_term_debt": "300000"}))  # Two whole totals
    bonds = Figures.of({"short_term_borrowings": "100", "long_term_borrowings": "900", "convertible_bonds_noncurrent": "500"})
    assert not same_debt_parts(bonds, Figures.of({"short_term_borrowings": "100", "long_term_borrowings": "900"}))
    assert same_debt_parts(bonds, Figures.of({"short_term_borrowings": "90", "long_term_borrowings": "800", "convertible_bonds_noncurrent": "450"}))
    assert same_debt_parts(Figures.of({}), Figures.of({}))  # No debt at all


SHEET = """CONSOLIDATED STATEMENT OF FINANCIAL POSITION
As at 31 December 2025
2025 2024
RMB'Million RMB'Million
Total assets 2,000,000 1,780,000
Non-current liabilities
Borrowings 250,000 146,000
Notes payable 120,000 130,000
Lease liabilities 16,000 15,000
Current liabilities
Borrowings 40,000 52,000
Notes payable 30,000 9,200
Total liabilities 800,000 720,000
Total equity 1,200,000 1,060,000
"""


def test_bonds_beside_bank_loans_are_added_for_both_years():
    lines = {(line.item, line.end.year): line for line in statement_figures([("p1", SHEET)])}
    assert lines["long_term_debt", 2025].amount == 370000 and lines["long_term_debt", 2024].amount == 276000
    assert lines["short_term_debt", 2025].amount == 70000 and lines["short_term_debt", 2024].amount == 61200
    assert lines["long_term_debt", 2024].sum == "borrowings 146,000 + notes payable 130,000"
    bills = statement_figures([("p1", SHEET.replace("Notes payable 120,000 130,000\n", ""))])  # Only short-term: they can be trade bills
    assert "short_term_debt" not in {line.item for line in bills}


# ------------------------------------------------------------------ 13: what changed since the last accounts
Q3, Q3_BEFORE = (date(2026, 7, 1), date(2026, 9, 30)), (date(2025, 7, 1), date(2025, 9, 30))


def changes(facts, tier="B"):
    return {change.key: change for change in latest_changes(facts, {one.id: SourceInfo(tier, date(2026, 11, 12)) for one in facts}, GDS)}


def test_a_negative_newest_quarter_is_never_left_out():
    year = fact(1, "revenue", "751000", date(2025, 12, 31), date(2025, 1, 1))
    found = changes([year, fact(2, "free_cash_flow", "-69100", Q3[1], Q3[0]), fact(3, "free_cash_flow", "58500", Q3_BEFORE[1], Q3_BEFORE[0]), fact(4, "net_debt_stated", "13700", Q3[1]), fact(5, "revenue", "200000", Q3[1], Q3[0]), fact(6, "revenue", "180000", Q3_BEFORE[1], Q3_BEFORE[0])])
    cash = found["free_cash_flow"]
    assert cash.worse and cash.turned and cash.facts == ["fact_2", "fact_3"]
    assert cash.words == "Free cash flow was -RMB 69,100.0 million in the three months to 30 September 2026, against RMB 58,500.0 million a year earlier."
    assert found["revenue"].worse is False and found["net_cash"].words == "Net debt was RMB 13,700.0 million at 30 September 2026." and found["net_cash"].worse


def test_free_cash_flow_is_worked_out_if_the_company_doesnt_state_it():
    half, before = (date(2026, 1, 1), date(2026, 6, 30)), (date(2025, 1, 1), date(2025, 6, 30))
    found = changes([fact(1, "net_profit", "10", date(2025, 12, 31), date(2025, 1, 1)), fact(2, "operating_cash_flow", "100", half[1], half[0]), fact(3, "capital_spending", "150", half[1], half[0]), fact(4, "operating_cash_flow", "90", before[1], before[0]), fact(5, "capital_spending", "40", before[1], before[0])])
    assert found["free_cash_flow"].now == Decimal(-50000000) and found["free_cash_flow"].before == Decimal(50000000) and found["free_cash_flow"].turned
    assert found["capital_spending"].worse is None


@pytest.mark.parametrize(("other", "why"), [({"currency": "USD"}, "another currency"), ({"company": "NetEase"}, "another company")])
def test_changes_never_mix_currencies_or_companies(other, why):
    year = fact(1, "revenue", "100", date(2025, 12, 31), date(2025, 1, 1))
    found = changes([year, fact(2, "revenue", "30", Q3[1], Q3[0]), fact(3, "revenue", "20", Q3_BEFORE[1], Q3_BEFORE[0], **other)])
    assert found["revenue"].before is None, why
    assert not changes([year, fact(2, "revenue", "30", Q3[1], Q3[0])], tier="D")  # A website's figure isn't the company's
    assert say(Decimal(-150) * 10**9, "RMB") == "-RMB 150.0 billion" and make_case().goal == "lender"


# ------------------------------------------------------------------ 6: a price has to be current
@pytest.mark.parametrize(("day", "as_of", "today", "words"), [
    (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 1), None),  # A public holiday: the last trading day counts
    (date(2026, 12, 31), date(2027, 1, 3), date(2027, 1, 3), None),  # A Sunday
    (date(2026, 12, 30), date(2026, 12, 31), date(2026, 12, 31), None),  # Trading isn't over yet
    (date(2026, 12, 29), date(2026, 12, 31), date(2026, 12, 31), "29 December 2026"),
    (date(2026, 6, 30), date(2026, 6, 30), date(2027, 1, 1), None),  # A past cut-off date, with its own closing price
    (date(2026, 7, 2), date(2026, 6, 30), date(2027, 1, 1), "after the cut-off date"),
    (None, date(2026, 12, 31), date(2026, 12, 31), "no date"),
])
def test_how_old_a_price_may_be(day, as_of, today, words):
    problem = price_problem(day, as_of, today)
    assert problem is None if words is None else words in problem


# ------------------------------------------------------------------ 5 and 10: what the person has to bring
ANNUAL = ["Good Company Limited\nAnnual Report 2025", "For the year ended 31 December 2025", "INDEPENDENT AUDITOR'S REPORT\nTo the shareholders of Good Company Limited"]
INTERIM = ["Good Company Limited\n2026 INTERIM REPORT", "For the six months ended 30 June 2026"]


def listed_case(store, as_of=date(2026, 12, 29), goal="equity", intake=None):
    return store.add_case(make_case(goal=goal, company=Company(legal_name="Good Company Limited", stock_code="0999.HK", listed_on_hkex=True, website="www.good.com"), as_of=as_of, intake=intake or Intake(share_price="10", share_price_currency="HKD", share_price_date=date(2026, 12, 29))))


def put(store, case, pages, kind):
    return store.add_document(case.id, title="E700_IR (1).pdf", kind="upload", document_type=kind, tier="A" if kind == "annual_report" else "B", content="".join(pages).encode(), pages=[{"text": text} for text in pages], published_on=date(2026, 9, 1))


def test_uploads_are_counted_before_anything_is_asked_for(store):
    case = listed_case(store)
    assert [need.key for need in needs(store, case)] == ["annual_report", "interim_report"]
    put(store, case, ANNUAL, "annual_report")
    assert [need.key for need in needs(store, case)] == ["interim_report"]
    put(store, case, INTERIM, "interim_results")
    assert needs(store, case) == []


def test_an_old_report_isnt_the_newest_one(store):
    case = listed_case(store)
    put(store, case, [text.replace("2025", "2023") for text in ANNUAL], "annual_report")
    need = needs(store, case)[0]
    assert need.title == "2025 annual report" and "newest one we have is for 2023" in need.reason and need.link == "https://www.good.com"
    assert needs(store, case, {"unread": [{"kind": "annual", "year": 2025, "url": "https://www.good.com/ar.pdf"}]})[0].link == "https://www.good.com/ar.pdf"


def test_a_wrong_type_and_a_wrong_company_are_noticed(store):
    case = listed_case(store)
    put(store, case, INTERIM, "annual_report")
    wrong = needs(store, case)[0]
    assert (wrong.key, wrong.suggested_type) == ("wrong_type", "interim_results")
    assert "annual_report" in [need.key for need in needs(store, case)]  # So the annual report is still missing
    put(store, case, [text.replace("Good Company", "Other Firm") + " figures" * 40 for text in ANNUAL], "annual_report")
    assert "wrong_company" in [need.key for need in needs(store, case)]
    assert looks_like(["Good Company\nAnnual results for the year ended 31 December 2025"]) == "results_announcement" and looks_like(["A letter"]) is None


@pytest.mark.parametrize(("as_of", "years"), [(date(2026, 12, 31), (2025, 2026)), (date(2027, 1, 1), (2025, 2026)), (date(2026, 6, 1), (2025, None)), (date(2026, 9, 1), (2025, None))])
def test_which_reports_should_be_out(as_of, years):
    assert expected_years(as_of) == years


def test_the_price_is_asked_for_and_an_old_one_is_named(store):
    case = listed_case(store, intake=Intake())
    assert "share_price" in [need.key for need in needs(store, case)]
    old = listed_case(store, intake=Intake(share_price="10", share_price_currency="HKD", share_price_date=date(2026, 11, 2)))
    assert "2 November 2026" in next(need for need in needs(store, old) if need.key == "old_price").reason
    assert any(text.startswith("Started without: Share price") for text in started_without(store, case))
    lender = listed_case(store, goal="lender", intake=Intake())
    assert "share_price" not in [need.key for need in needs(store, lender)]


# ------------------------------------------------------------------ 7: "still missing" is true
def gap_context(store):
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    return make_context(store, case), case


def test_gaps_close_when_the_answer_arrives_and_twins_are_merged(store):
    ctx, case = gap_context(store)
    for document, kind in ((ANNUAL, "annual_report"), (INTERIM, "interim_results")):
        put(store, case, document, kind)
    page = put(store, case, ["No shares of the controlling holder are pledged. The auditor is Good Auditors. It gave an unqualified opinion."], "annual_report")
    page_id = store.pages(case.id, page.id)[0].id

    def gap(question, item, request="Ask the company"):
        store.add_gap(case.id, question_id=question, item=item, reason="not_found", tried=["x"], request=request)
    gap("EQ-2", "The company's own annual and interim report")
    gap("COM-1", "Controlling holder's pledged share count")
    gap("COM-1", "Controlling holder pledged shares")
    gap("EQ-5", "Auditor name and audit opinion")
    gap("COM-3", "Revenue from the largest customer", "None needed: the report gives no exact figure")
    gap("COM-4", "Total fines, orders and settlements")
    store.add_fact(case.id, question_id="COM-1", company=case.company.legal_name, scope="group", item="pledged_shares_of_controlling_holder", text_value="No shares of the controlling holder are pledged", page_id=page_id, quote="No shares of the controlling holder are pledged", saved_by="test")
    store.add_fact(case.id, question_id="EQ-5", company=case.company.legal_name, scope="group", item="audit_opinion", text_value="The auditor is Good Auditors and its opinion is unqualified", page_id=page_id, quote="The auditor is Good Auditors", saved_by="test")
    tidy_gaps(ctx)
    left = {one.item: one.reason for one in store.gaps(case.id)}
    assert left == {"Revenue from the largest customer": "not_disclosed", "Total fines, orders and settlements": "not_found"}


def test_a_gap_stays_while_only_a_weak_source_answers_it(store):
    ctx, case = gap_context(store)
    weak = store.add_document(case.id, title="blog", kind="web_extract", document_type="web_page", tier="D", content=b"x", pages=[{"text": "Total fines and settlements were 5"}], published_on=date(2026, 9, 1))
    store.add_gap(case.id, question_id="COM-4", item="Total fines, orders and settlements", reason="not_found", tried=["x"], request="Ask")
    store.add_fact(case.id, question_id="COM-4", company=case.company.legal_name, scope="group", item="total_fines_orders_settlements", value="5", page_id=store.pages(case.id, weak.id)[0].id, quote="Total fines and settlements were 5", saved_by="test")
    tidy_gaps(ctx)
    assert [gap.item for gap in store.gaps(case.id)] == ["Total fines, orders and settlements"]


def test_what_matters_to_the_decision_comes_first():
    make = lambda item, question, reason="not_found": Gap(id=f"gap_{item[:3]}", question_id=question, item=item, reason=reason, tried=["x"], request="Ask")  # noqa: E731
    gaps = [make("Registration number and LEI", "COM-1"), make("Total fines", "COM-4"), make("Exact customers", "COM-3", "not_disclosed"), make("Peer multiples", "EQ-3"), make("Share price", "EQ-3")]
    assert [gap.item for gap in in_order(gaps, {"COM-4"}, "equity", "ordinary")][:3] == ["Peer multiples", "Share price", "Total fines"]


# ------------------------------------------------------------------ 8: every question goes to somebody
@pytest.mark.parametrize("count", [9, 12, 13, 17])
def test_no_question_is_left_over_in_round_one(store, count):
    case = store.add_case(make_case(goal="equity"))
    questions = [Question(id=f"USER-{number}", text=f"Question {number}?", order=number, researcher=("financial", "legal", "business", "goal")[number % 4]) for number in range(count)]
    store.set_questions(case.id, questions)
    ctx = make_context(store, case)
    _fill(ctx, questions)
    given = [question_id for assignment in ctx.assignments for question_id in assignment.question_ids]
    assert sorted(given) == sorted(question.id for question in questions) and len(ctx.assignments) == 4


# ------------------------------------------------------------------ 1, 2, 3 and 9: websites
def web_context(store, pages, hits=()):
    case = store.add_case(make_case(goal="equity"))
    store.set_questions(case.id, make_questions("equity"))
    seen = []
    return make_context(store, case, web=web(pages, seen), search=FakeSearch(hits)), seen


def test_price_sites_are_never_opened_and_a_refusing_site_is_asked_once(store):
    hits = [SearchHit("Price", "https://hk.finance.yahoo.com/quote/0700.HK", "350.60", date(2026, 12, 1)), SearchHit("News", "https://www.example.org/a", "An article about the company", date(2026, 12, 1))]
    ctx, seen = web_context(store, {"https://www.example.org/a": httpx.Response(403), "https://www.example.org/b": httpx.Response(200, text="<p>Words</p>")}, hits)
    found = call_tool(ctx, "business", "web_search", {"query": "GDS share price"})
    assert [result["url"] for result in found["results"]] == ["https://www.example.org/a"]
    assert "doesn't allow automated" in call_tool(ctx, "goal", "fetch_page", {"url": "https://finance.yahoo.com/quote/0700.HK/"})["error"]
    first = call_tool(ctx, "business", "fetch_page", {"url": "https://www.example.org/a"})
    assert first["title"] == "News (search extract)" and first["tier"] == "D" and "weak source" in first["how"]
    before = len(seen)
    assert "already refused" in call_tool(ctx, "business", "fetch_page", {"url": "https://www.example.org/b"})["error"] and len(seen) == before


def test_a_number_seen_only_in_the_search_can_be_quoted(store):
    url = "https://www.example.com/peers"
    ctx, _ = web_context(store, {url: httpx.Response(200, text="<p>" + "Headlines of the day. " * 30 + "</p>", headers={"content-type": "text/html"})}, [SearchHit("Peers", url, "NetEase trades at a P/E of 16.4", date(2026, 12, 1))])
    call_tool(ctx, "goal", "web_search", {"query": "NetEase 9999.HK valuation"})
    stored = call_tool(ctx, "goal", "fetch_page", {"url": url})
    saved = call_tool(ctx, "goal", "save_fact", {"question_id": "EQ-3", "item": "peer_pe", "value": "16.4", "unit": "ratio", "company": "NetEase", "period_end": "2026-12-01", "page_id": stored["search_extract_page_id"], "quote": "P/E of 16.4"})
    assert "fact_id" in saved


@pytest.mark.parametrize(("query", "fine"), [("Alibaba 9988.HK P/E ratio", True), ("HKEX: 9988 EV/EBITDA", True), ("stock code 9888 peers", True), ("revenue 11,432.3 million", False), ("loan of 5000000", False), ("9988 customers", False)])
def test_stock_codes_are_names_and_figures_are_not(store, query, fine):
    ctx, _ = web_context(store, {})
    if fine:
        check_query(ctx, query)
    else:
        with pytest.raises(ToolProblem):
            check_query(ctx, query)


RATES = {"result": {"records": [{"end_of_day": "2026-11-30", "usd": 7.831, "cny": 1.17695}, {"end_of_day": "2026-11-28", "usd": 7.8335, "cny": 1.17705}]}}


def rated(store, currency, **intake):
    case = listed_case(store, intake=Intake(**{"share_price": "10", "share_price_currency": "HKD", "share_price_date": date(2026, 12, 29), **intake}))
    store.set_questions(case.id, make_questions("equity"))
    report = put(store, case, ["Revenue 1,000"], "annual_report")
    store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="group", item="revenue", value="1000", currency=currency, scale="million", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), page_id=store.pages(case.id, report.id)[0].id, quote="Revenue 1,000", saved_by="test")
    reader = WebReader(lambda url, host, address, headers: httpx.Response(200, json=RATES) if "er-eeri-daily" in url else httpx.Response(404))
    ctx = make_context(store, case, web=reader)
    return ctx, fill_exchange_rate(ctx)


def test_the_official_rate_is_read_when_the_accounts_use_another_currency(store):
    ctx, added = rated(store, "RMB")
    rate = next(fact for fact in ctx.store.facts(ctx.case_id) if fact.item == "fx_rate_closing")
    assert added == 1 and (rate.value, rate.text_value, rate.period_end) == ("1.17695", "RMB/HKD", date(2026, 11, 30))
    assert fill_exchange_rate(ctx) == 0  # Once is enough


@pytest.mark.parametrize(("currency", "intake"), [("HKD", {}), ("USD", {}), ("RMB", {"fx_to_reporting_currency": "0.85"})])
def test_no_rate_is_needed(store, currency, intake):
    assert rated(store, currency, **intake)[1] == 0


# ------------------------------------------------------------------ 12: the half-year figures are looked for by name
def test_missing_half_year_figures_are_named(store):
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    report, half = put(store, case, ANNUAL, "annual_report"), put(store, case, INTERIM, "interim_results")
    for item, number in (("revenue", "1000"), ("net_profit", "100"), ("operating_cash_flow", "120")):
        store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="group", item=item, value=number, currency="RMB", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), page_id=store.pages(case.id, report.id)[0].id, quote="Annual Report 2025", saved_by="test")
    ctx = make_context(store, case)
    brief, names = missing_interim(ctx)
    assert names == ["revenue", "net_profit", "operating_cash_flow"] and half.id in brief and "2026-06-30" in brief and "a year earlier" in brief
    for item, number in (("revenue", "500"), ("net_profit", "50"), ("operating_cash_flow", "60")):
        for year in (2025, 2026):
            store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="group", item=item, value=number, currency="RMB", period_start=date(year, 1, 1), period_end=date(year, 6, 30), page_id=store.pages(case.id, half.id)[0].id, quote="2026 INTERIM REPORT", saved_by="test")
    assert missing_interim(ctx) is None


# ------------------------------------------------------------------ 14: one value for each ratio
def ratio(code, name, value, variant="main"):
    return Ratio(id=f"ratio_{code}_{variant[:3]}", code=code, name=name, variant=variant, value=value, display=f"{Decimal(value).quantize(Decimal('0.01'))}x", result="ok", formula="a / b", period="2025")


@pytest.mark.parametrize(("said", "true"), [
    ("Interest cover of 13.2x is strong.", "Interest cover of 15.97x is strong."),
    ("Interest cover is 16.0x.", "Interest cover is 16.0x."),  # Only rounded
    ("EBITDA interest cover of 20.5x is high.", "EBITDA interest cover of 20.5x is high."),
    ("Interest cover is 20.5 times.", "Interest cover is 15.97 times."),  # The value of another ratio
    ("Interest cover is above the 3.0x limit.", "Interest cover is above the 3.0x limit."),
    ("Revenue grew 13.2x in ten years.", "Revenue grew 13.2x in ten years."),
])
def test_a_ratio_has_the_same_value_in_the_reasons_and_in_the_report(said, true):
    assert true_ratios(said, [ratio("L2", "Interest cover", "15.97"), ratio("L13", "EBITDA interest cover", "20.5")]) == true


# ------------------------------------------------------------------ the writer's facts: W2, W3, W8, W9, W10, W11
def many(store, count=160, goal="equity"):
    case = listed_case(store, goal=goal)
    store.set_questions(case.id, make_questions(goal))
    page = store.pages(case.id, put(store, case, ANNUAL, "annual_report").id)[0].id
    made = [store.add_fact(case.id, question_id="EQ-1" if goal == "equity" else "LEN-2", company=case.company.legal_name, scope="group", item=f"detail_{number}", text_value=f"Point number {number} about the business of the company", page_id=page, quote="Annual Report 2025", saved_by="test") for number in range(count)]
    return case, page, made


def test_no_fact_is_lost_however_many_there_are(store):
    case, page, made = many(store)
    documents = {page: store.document(case.id, store.page(case.id, page).document_id)}
    extra = [store.add_fact(case.id, question_id="COM-2", company=case.company.legal_name, scope="group", item="chief_executive", text_value="A new chief executive started in March 2026", page_id=page, quote="Annual Report 2025", saved_by="test")]
    choice = rank_facts([*made, *extra], documents, [], [], [])
    sections = written_sections(case)
    given = {key: for_section(section, choice, [], [], [], []) for key, section in sections.items()}
    assert extra[0] in given["risks_and_changes"] and extra[0] not in given["valuation"] and all(len(facts) <= 80 for facts in given.values())
    from types import SimpleNamespace

    from app.api.reports import collect
    from app.export.record import Builder
    store.start_report(case.id)
    data = collect(SimpleNamespace(store=store, user_id="u"), case.id)
    data.verdict = SimpleNamespace(verdict="hold", review_status="Draft", settled_because=None, disclosure="About", conditions=[])
    table = next(item for item in Builder(data).appendix() if item.caption.startswith("Every saved fact"))
    assert len(table.rows) == len(store.facts(case.id))  # The appendix has every one (O9)


def test_what_the_decision_rests_on_comes_first_and_the_same_figure_once(store):
    year = (date(2025, 1, 1), date(2025, 12, 31))
    one, same, bad = fact(1, "revenue", "100", year[1], year[0]), fact(2, "revenue", "100", year[1], year[0]), fact(3, "total_liabilities", "90", year[1])
    other = bad.model_copy(update={"page_id": "other"})
    documents = {"page": document(), "other": document()}
    cause = ratio("L9", "Liabilities to assets", "0.9").model_copy(update={"input_fact_ids": [bad.id]})
    finding = Finding(id="find_1", source_type="ratio", source_id=cause.id, code="L9", family="debt_load", severity="high", severity_after="high", summary="High")
    choice = rank_facts([one, same, other], documents, [finding], [cause], [])
    assert choice.facts[0].id == bad.id and len(choice.facts) == 2 and sum(map(len, choice.twins.values())) == 1


def written(*sections):
    return Report(id="rep", case_id="case", version=1, state="finished", sections=[Section(key=key, sentences=[Sentence(id=f"s_{key}_{number}", text=text, kind="fact", fact_ids=ids) for number, (text, ids) in enumerate(lines)]) for key, lines in sections])


def test_key_facts_are_added_or_said_to_be_missing():
    case = make_case(goal="equity")
    year = (date(2025, 1, 1), date(2025, 12, 31))
    facts = [fact(1, "revenue", "1000", year[1], year[0]), fact(2, "net_profit", "100", year[1], year[0]), fact(3, "earnings_per_share", "1.25", year[1], scale="one").model_copy(update={"unit": "per_share"})]
    lines = {line["text"]: line["facts"] for line in key_lines(case, facts, {"page": document()}, [], written(("analysis", [("Revenue was RMB 1,000.0 million in 2025.", ["fact_1"])])))}
    assert lines["Diluted earnings per share was RMB 1.25 at 31 December 2025."] == ["fact_3"] and lines["Net profit was RMB 100.0 million in the year to 31 December 2025."] == ["fact_2"]
    assert lines["Not found: dividend per share."] == [] and not any(text.startswith("Revenue") for text in lines)


def test_the_price_always_has_its_date_and_its_source():
    intake = Intake(share_price="10.00", share_price_currency="HKD", share_price_date=date(2026, 12, 29), share_price_source="Yahoo Finance")
    case = make_case(goal="equity", intake=intake)
    lines = price_lines(case, [], {})
    assert lines[0] == "The share price used is HKD 10.00 at 29 December 2026, entered by the user from Yahoo Finance." and "wasn't checked" in lines[-1] and len(lines) == 2
    old = price_lines(make_case(goal="equity", intake=intake.model_copy(update={"share_price_date": date(2026, 11, 2)})), [], {})
    assert "2 November 2026" in old[1]
    assert price_lines(make_case(goal="equity"), [], {}) == ["No share price was given, so we can't work out a return or target price."] and price_lines(make_case(), [], {}) == []


@pytest.mark.parametrize(("text", "wrong"), [("Revenue rose in 2025.", True), ("Revenue fell in 2025.", False), ("Revenue rose, but profit fell.", False), ("Revenue was RMB 80 million.", False), ("The loss grew.", False)])
def test_words_that_say_the_opposite_of_the_figures(text, wrong):
    cited = [fact(1, "revenue", "100", date(2024, 12, 31), date(2024, 1, 1)), fact(2, "revenue", "80", date(2025, 12, 31), date(2025, 1, 1))]
    assert bool(wrong_direction(text, cited)) is wrong
    assert wrong_direction(text, [cited[1], fact(3, "revenue", "40", date(2026, 6, 30), date(2026, 1, 1))]) is None  # A year and a half-year


def test_a_figure_is_explained_once():
    report = written(("company_snapshot", [("Revenue was RMB 751.8 billion.", ["fact_1"])]), ("analysis", [("The company had revenue of RMB 751.8 billion.", ["fact_1"]), ("Debt was RMB 453.0 billion.", ["fact_2"])]), ("decision_summary", [("Revenue was RMB 751.8 billion.", ["fact_1"])]))
    again = explained_twice(report)
    assert [sentence.text for sentence in again["analysis"]] == ["The company had revenue of RMB 751.8 billion."] and list(again) == ["analysis"]


def test_a_section_that_lost_its_sentences_gets_the_next_facts(store):
    case, page, made = many(store, 4)
    documents = {page: store.document(case.id, store.page(case.id, page).document_id)}
    ready = fallback("analysis", made, documents, written(("analysis", [("Point 0", [made[0].id])])))
    assert [one.id for one in ready] == [one.id for one in made[1:]]


# ------------------------------------------------------------------ 4, 5 and 10 through the API
def planned(client, headers, **body):
    case_id = new_case(client, headers, **body)
    client.post(f"/api/cases/{case_id}/runs", headers=headers)
    until(client, headers, case_id, "awaiting_approval")
    return f"/api/cases/{case_id}", case_id


def test_the_plan_asks_once_for_what_is_missing(tmp_path):
    with make_client(tmp_path, edgar=FakeEdgar()) as client:
        alice = register(client, "alice")
        base, case_id = planned(client, alice, goal="equity", company_name="Good Company Limited", stock_code="0999.HK")
        keys = lambda: [need["key"] for need in client.get(f"{base}/needs", headers=alice).json()]  # noqa: E731
        assert keys() == ["annual_report", "interim_report", "share_price"]
        wrong = upload(client, alice, case_id, pdf_file(*INTERIM), name="E700_IR (1).pdf", document_type="annual_report", published_on="2026-08-20").json()
        assert wrong["looks_like"] == "interim_results" and wrong["tier"] == "A" and "wrong_type" in keys()
        right = client.patch(f"{base}/documents/{wrong['id']}", json={"document_type": "interim_results"}, headers=alice).json()
        assert right["tier"] == "B" and keys() == ["annual_report", "share_price"]
        today = date.today()
        put_price = lambda **price: client.put(f"{base}/plan", json={"price": {"price": "348.20", "currency": "HKD", "day": str(today), **price}}, headers=alice)  # noqa: E731
        assert put_price(price="0").status_code == 422 and put_price(day=str(today + timedelta(days=1))).status_code == 422
        answer = put_price(source="Yahoo Finance").json()
        assert keys() == ["annual_report"] and not any("share price wasn't given" in text for text in answer["assumptions"])
        client.put(f"{base}/plan", json={"company": answer["company"]}, headers=alice)
        assert client.post(f"{base}/plan/approve", headers=alice).status_code == 200
        until(client, alice, case_id, "finished", "failed")
        report = client.get(f"{base}/report", headers=alice).json()
        assert [text.split(".")[0] for text in report["started_without"]] == [f"{expected_years(today)[0]} annual report"]
        assert [gap["item"] for gap in report["gaps"]].count(f"{expected_years(today)[0]} annual report") == 1
        assert client.patch(f"{base}/documents/{wrong['id']}", json={"document_type": "annual_report"}, headers=alice).json()["code"] == "wrong_stage"


def test_a_price_without_a_date_is_refused(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        send = lambda **intake: client.post("/api/cases", json={"goal": "equity", "company_name": GDS, "as_of_date": "2026-06-30", "intake": {"share_price": "30", "share_price_currency": "HKD", **intake}}, headers=alice).status_code  # noqa: E731
        assert send() == 422 and send(share_price_date="2026-07-02") == 422 and send(share_price_date="2026-06-30") == 201


def test_what_was_added_later_is_no_longer_missing(store):
    case = listed_case(store, intake=Intake())
    store.update_case(case.id, assumptions=[*started_without(store, case), "Something else"])
    store.update_case(case.id, intake=Intake(share_price="10", share_price_currency="HKD", share_price_date=date(2026, 12, 29)))
    put(store, case, ANNUAL, "annual_report")
    refresh_without(store, case.id)
    assert [text[:38] for text in store.get_case(case.id).assumptions] == ["Started without: 2026 interim report. ", "Something else"]


def test_choosing_another_company_drops_the_reports_of_the_first(store):
    case = listed_case(store)
    kept = put(store, case, ANNUAL, "annual_report")
    fetched = store.add_document(case.id, title="Interim", kind="filing", document_type="interim_results", tier="B", content=b"x", pages=[{"text": "x"}], published_on=date(2026, 9, 1))
    run = begin_run(store, case)
    store.save_run(run, state={"own_reports": {"company": company_key(case), "stored": [fetched.id], "unread": []}})
    assert tried_before(store, case) is not None
    drop_early(store, case)
    assert [document.id for document in store.documents(case.id)] == [kept.id]
    other = store.update_case(case.id, company=case.company.model_copy(update={"legal_name": "Other Firm Limited"}))
    assert tried_before(store, other) is None


HALF = """Condensed Consolidated Income Statement
For the three and six months ended 30 June 2026
Unaudited Unaudited
Three months ended 30 June Six months ended 30 June
2026 2025 2026 2025
Note RMB'Million RMB'Million RMB'Million RMB'Million
Operating profit 67,276 60,104 134,651 117,670
Finance costs 10 (2,979) (3,941) (5,958) (7,801)
Profit before income tax 69,690 67,395 143,659 130,837
Income tax expense 11(a) (11,713) (11,351) (26,290) (25,068)
Profit for the period 57,977 56,044 117,369 105,769
"""


def test_a_half_year_statement_with_four_columns_is_read():
    lines = {(line.item, line.end.year): line for line in statement_figures([("p1", HALF)])}
    assert lines["operating_profit", 2026].amount == 134651 and lines["net_profit", 2025].amount == 105769 and lines["interest_expense", 2026].amount == 5958
    line = lines["operating_profit", 2026]
    assert (line.start, line.end) == (date(2026, 1, 1), date(2026, 6, 30)) and line.row == "Operating profit 67,276 60,104 134,651 117,670"  # The quote is the row as printed


def test_short_term_notes_count_when_the_long_ones_stand_on_the_page_before():
    top, bottom = SHEET.split("Current liabilities\n")
    lines = {(line.item, line.end.year): line for line in statement_figures([("p1", top), ("p2", "Current liabilities\n" + bottom)])}
    assert lines["short_term_debt", 2024].amount == 61200 and lines["short_term_debt", 2024].value == "61200"


def test_one_step_that_fails_doesnt_stop_the_others(store, monkeypatch):
    from app.agents import research

    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    ctx, ran = make_context(store, case, models=ScriptedModels()), []
    monkeypatch.setattr(research, "fill_statements", lambda ctx: 1 / 0)
    monkeypatch.setattr(research, "fill_exchange_rate", lambda ctx: ran.append("rate"))
    monkeypatch.setattr(research, "_research", lambda ctx, assignment: None)
    monkeypatch.setattr(research, "bring_own_reports", lambda ctx: None)
    research.run_research(ctx)
    assert ran == ["rate", "rate"]  # Before the researchers start, and again after them, because they can bring in a new report


def test_a_repeated_figure_stays_if_the_next_sentence_explains_it():
    report = written(("company_snapshot", [("Revenue was RMB 751.8 billion.", ["fact_1"])]), ("risks_and_changes", [("Revenue was RMB 751.8 billion.", ["fact_1"])]))
    report.sections[1].sentences.append(Sentence(id="next", text="That makes it large.", kind="judgement"))
    assert explained_twice(report) == {}


def test_a_six_month_period_is_a_half_year():
    page = """CONDENSED CONSOLIDATED FINANCIAL STATEMENTS Consolidated Statement of Cash Flows
For the six-month period ended June 30, 2026
June 30 June 30
2026 2025
Note US$'000 US$'000
Investing Activities
Additions to intangible assets (143,763) (156,095)
Purchase of property, plant and equipment (91,792) (95,815)
Financing Activities
Dividend paid (310,847) (278,154)
Repayment of lease liabilities (81,689) (81,581)
"""
    lines = {(line.item, line.end.year): line for line in statement_figures([("p1", page)])}
    assert lines["capital_spending", 2026].amount == 235555 and lines["capital_spending", 2025].start == date(2025, 1, 1)


def test_net_debt_is_compared_with_the_net_cash_of_a_year_before():
    year = fact(1, "revenue", "751000", date(2025, 12, 31), date(2025, 1, 1))
    found = changes([year, fact(2, "net_debt_stated", "13702", Q3[1]), fact(3, "net_cash_stated", "102422", Q3_BEFORE[1])])["net_cash"]
    assert found.turned and found.words == "Net debt was RMB 13,702.0 million at 30 September 2026, against net cash of RMB 102.4 billion a year earlier."


@pytest.mark.parametrize(("text", "value", "end"), [
    ("We recorded negative free cash flow of RMB69.1 billion for 3Q2026, as net cash", "-69.1", date(2026, 9, 30)),
    ("Free cash flow was RMB58.5 billion for the third quarter of 2025, up 1%", "58.5", date(2025, 9, 30)),
    ("free cash flow of HK$1,234.5 million for the six months ended 30 June 2026", "1234.5", date(2026, 6, 30)),
    ("Excluding the prepayments, our free cash flow was RMB16.9 billion for 3Q2026", None, None),
    ("Free cash flow matters in 2026", None, None),
])
def test_free_cash_flow_in_a_sentence(text, value, end):
    found = stated_free_cash([("p1", text)])
    assert [(line.value, line.end) for line in found] == ([(value, end)] if value else []) and all(line.row in text for line in found)


def test_round_two_looks_for_peers_first(store):
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    ctx = make_context(store, case)
    ctx.round = 2
    assert missing_peers(ctx) == 4
    page = store.pages(case.id, put(store, case, ["NetEase trades at 16.4 times earnings"], "annual_report").id)[0].id
    store.add_fact(case.id, question_id="EQ-3", company="NetEase", scope="group", item="peer_pe", value="16.4", unit="ratio", page_id=page, quote="16.4 times earnings", saved_by="test")
    assert missing_peers(ctx) == 4  # Nobody saved yet why it is similar (change A22)
    store.add_fact(case.id, question_id="EQ-3", company="NetEase", scope="group", item="peer_business", text_value="Online games in mainland China, like the company", page_id=page, quote="NetEase trades at 16.4 times earnings", saved_by="test")
    assert missing_peers(ctx) == 3
    _look_for_peers(ctx, 3)
    assert ctx.assignments[0].researcher == "goal" and "3 more comparable" in ctx.assignments[0].focus
    assert missing_peers(make_context(store, listed_case(store, goal="lender"))) == 0
