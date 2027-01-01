"""The company's own website and its reports, read by code, and the mistakes that live runs on MGM China, GDS and ICBC showed."""
from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.agents.crucial import needs
from app.agents.research import bring_own_reports, note_missing_reports, fill_bank_ratios, fill_statements
from app.agents.graph import begin_run
from app.data.net import blocked_site
from app.data.reader import file_date
from app.rules.figures import D, Figures, SourceInfo, build_history
from app.rules.lender import clean_base
from app.rules.sources import home_of, web_document_type
from app.rules.verdict import Allowed, VerdictInputs, as_decided
from app.schemas import Company, Decision
from app.tools import call_tool
from app.tools.own_site import _published_by, find_website, label_of, own_reports, site_score, year_tabs
from app.tools.records import _covenant_named, dated_ratios, wrong_act
from app.tools.services import SearchHit
from app.tools.statements import adjusted_ebitda, statement_figures

from .builders import fact
from .conftest import make_case, make_questions
from .fakes import FakeSearch, make_context, pdf_file, web

AS_OF = date(2026, 12, 29)
MGM = Company(legal_name="MGM China Holdings Limited", stock_code="2282.HK", place_of_registration="Cayman Islands", listed_on_hkex=True, confirmed_by_user=True)
INCOME = """CONSOLIDATED STATEMENT OF PROFIT OR LOSS
For the year ended December 31, 2025
2025 2024
Notes HK$'000 HK$'000
Operating revenue 4 34,787,468 31,387,155
Depreciation and amortization (2,135,977) (1,854,178)
Operating profit 6,709,200 6,156,404
Finance costs 6 (1,526,034) (1,656,907)
Profit before tax 5,141,237 4,663,532
Income tax expense 7 (66,469) (60,124)
Profit for the year attributable to owners of the Company 5,074,768 4,603,408"""
BALANCE = """CONSOLIDATED STATEMENT OF FINANCIAL POSITION
At December 31, 2025
2025 2024
Notes HK$'000 HK$'000
Bank balances and cash 4,396,610 5,315,440
TOTAL ASSETS 29,673,625 30,603,648
Non-current liabilities
Borrowings 12 13,124,094 19,041,640
Current liabilities
Borrowings 12 5,831,553 3,878,299
TOTAL LIABILITIES 26,426,166 30,076,121
TOTAL EQUITY 3,247,459 527,527"""


@pytest.fixture(autouse=True)
def made(monkeypatch):
    """The day the test's PDF files say they were made. Its value can be changed inside a test."""
    day = {"day": date(2026, 4, 15)}
    monkeypatch.setattr("app.tools.research.file_date", lambda content: day["day"])
    return day


def by_name(lines):
    return {(line.item, line.end.year): line.amount for line in lines}


# ------------------------------------------------------------------ the statement reader
def test_code_reads_the_statements_of_a_pdf():
    read = by_name(statement_figures([("p1", INCOME), ("p2", BALANCE)]))
    assert read["revenue", 2025] == 34787468 and read["interest_expense", 2025] == 1526034 and read["net_profit", 2024] == 4603408
    assert read["short_term_borrowings", 2025] == 5831553 and read["long_term_borrowings", 2025] == 13124094  # The heading above says which is which
    line = next(line for line in statement_figures([("p1", INCOME)]) if line.item == "revenue" and line.end.year == 2025)
    assert (line.currency, line.scale, line.start, line.end) == ("HKD", "thousand", date(2025, 1, 1), date(2025, 12, 31))


CASH = """Consolidated Statement of Cash Flows
For the year ended 31 December 2025
2025 2024
Note RMB’million RMB’million
Operating activities
Profit before taxation 21,446 21,884
– Depreciation of property, plant and equipment 10 1,371 1,023
– Depreciation of right-of-use assets 11 4,787 4,305
– Amortisation/write-off of intangible assets 14 177 143
– Amortisation of deferred finance costs 99 98
– Interest expenses 3 833 626
Net cash generated from operating activities 20,996 16,741
Investing activities
Payments for purchase of property, plant and equipment (1,208) (1,412)
Payments for construction in progress (1,297) (846)
Payments for acquisition of subsidiaries, net of cash acquired 31 (2,170) (38)
Payments for purchase of intangible assets (145) (133)
Financing activities
Dividends paid to equity shareholders of the Company 27 (6,585) (6,072)
Dividends paid to non-controlling interests of subsidiaries (1,088) (957)"""


def test_rows_without_a_total_are_added_up():
    lines = {(line.item, line.end.year): line for line in statement_figures([("p1", CASH)])}
    worn, spent = lines["depreciation_amortisation", 2025], lines["capital_spending", 2025]
    assert (lines["dividends_and_distributions", 2025].amount, lines["dividends_paid", 2025].amount) == (7673, 6585)
    assert (worn.amount, worn.sum, worn.currency, worn.scale) == (6335, "1,371 + 4,787 + 177", "RMB", "million")
    assert (spent.amount, lines["interest_expense", 2025].amount) == (2650, 833)  # Not the subsidiaries that were bought


def test_a_printed_total_is_not_added_to_its_parts():
    page = CASH.replace("– Depreciation of property, plant and equipment 10", "Depreciation and amortisation 6,335 5,471\n– Depreciation of property, plant and equipment 10")
    line = next(line for line in statement_figures([("p1", page)]) if line.item == "depreciation_amortisation" and line.end.year == 2025)
    assert line.amount == 6335 and line.sum is None


def test_an_added_up_figure_is_stored_with_its_rows(store):
    ctx = own_site_context(store, **{"https://filecache.investorroom.com/mr5ir_mgmchina/109/2025AR.pdf": httpx.Response(200, content=pdf_file("MGM China Holdings Limited\nAnnual Report 2025", CASH.replace("’", "'").replace("– ", "")), headers={"content-type": "application/pdf"})})
    bring_own_reports(ctx)
    fill_statements(ctx)
    [saved] = [item for item in ctx.store.facts(ctx.case_id) if item.item == "depreciation_amortisation" and item.period_end.year == 2025]
    assert Decimal(saved.value) == 6335 and "1,371 + 4,787 + 177" in saved.text_value and "right-of-use" in saved.quote


def test_a_half_year_keeps_its_own_dates():
    half = INCOME.replace("For the year ended December 31, 2025", "For the six months ended June 30, 2026").replace("2025 2024", "2026 2025").replace("the year", "the period")
    line = next(line for line in statement_figures([("p1", half)]) if line.item == "revenue" and line.end.year == 2026)
    assert (line.start, line.end) == (date(2026, 1, 1), date(2026, 6, 30))


@pytest.mark.parametrize("page", [
    BALANCE.replace("29,673,625", "29,673,999"),  # It doesn't add up
    INCOME.replace("2025 2024\n", ""),  # No dated columns
    INCOME.replace("HK$'000 HK$'000", ""),  # No currency or scale
    BALANCE.replace("CONSOLIDATED STATEMENT OF FINANCIAL POSITION", "STATEMENT OF FINANCIAL POSITION OF THE COMPANY"),  # The parent alone
])
def test_a_page_that_is_not_certain_gives_nothing(page):
    assert statement_figures([("p1", page)]) == []


def test_adjusted_ebitda_needs_a_table_that_starts_at_profit():
    table = """For the year ended December 31
2025 2024
HK$'000 HK$'000
Profit for the year attributable to owners of the Company 5,074,768 4,603,408
Income tax expense 66,469 60,124
Finance costs 1,526,034 1,656,907
Depreciation and amortization 2,135,977 1,854,178
Share-based payments 95,000 90,000
Adjusted EBITDA (unaudited) 10,005,194 9,058,637"""
    assert by_name(adjusted_ebitda([("p1", table)]))["adjusted_ebitda", 2025] == 10005194
    assert adjusted_ebitda([("p1", "2025 2024\nHK$'000 HK$'000\nAdjusted EBITDA 10,005,194 9,058,637")]) == []


# ------------------------------------------------------------------ the website
def test_a_site_belongs_to_the_company_by_name():
    assert home_of("https://en.mgmchinaholdings.com/x") == "mgmchinaholdings.com" and home_of("www.icbc-ltd.com") == "icbc-ltd.com" and home_of(None) == ""
    assert site_score("en.mgmchinaholdings.com", MGM.legal_name) == 1 and site_score("www.mgmresorts.com", MGM.legal_name) < 0.6
    assert site_score("www.icbc-ltd.com", "Industrial and Commercial Bank of China Limited") >= 0.6 and site_score("www.reuters.com", MGM.legal_name) == 0


def test_harder_names_and_addresses():
    assert site_score("www.wh-group.com", "WH Group Limited") == 1 and site_score("ir.anta.com", "ANTA Sports Products Limited") == 0.6
    assert site_score("ir.china.com", "China Something Holdings Limited") < 0.6 and site_score("www.anta.com", "ANTA Sports Products Limited") < 0.5


@pytest.mark.parametrize("page, found", [("<p>Copyright &copy; 2026 The Hong Kong and China Gas Company Limited</p>", "www.towngas.com"), ("<title>Towngas news</title><p>&copy; Some News Site</p>", None)])
def test_a_site_with_another_name_needs_the_company_in_its_copyright_line(store, page, found):
    gas = Company(legal_name="The Hong Kong and China Gas Company Limited", stock_code="0003.HK", listed_on_hkex=True, confirmed_by_user=True)
    hit = SearchHit("The Hong Kong and China Gas Company annual report", "https://www.towngas.com/ar2024.pdf", "", None)
    ctx = make_context(store, store.add_case(make_case(company=gas)), search=FakeSearch([hit]), web=web({"https://www.towngas.com/": httpx.Response(200, html=page)}))
    assert find_website(ctx) == found


def test_a_page_that_only_forwards_is_followed_and_a_refusing_site_is_left(store):
    site = "https://ir.anta.com"
    case = store.add_case(make_case(company=Company(legal_name="ANTA Sports Products Limited", website=site)))
    seen = []
    pages = {site: httpx.Response(200, html='<script>location.href = "/en/index.php"</script>'), f"{site}/en/index.php": httpx.Response(200, html="<a href='/f/2025.pdf'>Annual Report 2025</a><a href='/f/2026.pdf'>Interim Report 2026</a>")}
    assert [(kind, year) for kind, year, *_ in own_reports(make_context(store, case, web=web(pages)))] == [("annual", 2025), ("interim", 2026)]
    hits = [SearchHit("ANTA financial reports", f"{site}/reports/{number}", "", None) for number in range(9)]
    assert own_reports(make_context(store, case, search=FakeSearch(hits), web=web({}, seen))) == []
    assert len({url for url, *_ in seen if "robots" not in url}) <= 2


LENOVO = Company(legal_name="Lenovo Group Limited", stock_code="0992.HK", place_of_registration="Hong Kong", listed_on_hkex=True, confirmed_by_user=True, website="https://investor.lenovo.com")
FILES = "https://doc.irasia.com/listco/hk/lenovo"


def year_tab_site(tab: str) -> dict:
    """Like investor.lenovo.com: the list opens on a year whose annual report isn't out, and the annual results stand on the front page."""
    site = LENOVO.website
    tabs = "".join(f"<li><a href='reports.php?year={year}'>{year - 1}/{str(year)[2:]}</a></li>" for year in range(2027, 2000, -1))
    other = "".join(f"<a href='/en/financial/page{number}.php'>Financial page {number}</a>" for number in range(30))
    front = f"<a href='{FILES}/annual/2026/res.pdf'>FY2025/26 Annual Results Announcement</a><a href='{FILES}/interim/2027/intrep.pdf'>FY2026/27 Interim Report</a>{other}<a href='/en/publications/reports.php'>Annual/Interim Reports</a>"
    return {site: httpx.Response(200, html=front), f"{site}/en/publications/reports.php": httpx.Response(200, html=tabs),
            f"{site}/en/publications/reports.php?year=2026": httpx.Response(200, html=tabs + tab),
            **{f"{site}/en/financial/page{number}.php": httpx.Response(200, html=other) for number in range(30)}}


def test_the_annual_report_behind_a_year_tab_is_found(store):
    case, seen = store.add_case(make_case(company=LENOVO, as_of=date(2027, 1, 2))), []
    pages = year_tab_site(f"<p>Annual Report 2025/26 <a href='{FILES}/annual/2026/ar2026.pdf'>PDF (45.8 MB)</a></p>")
    search = FakeSearch([])
    found = own_reports(make_context(store, case, search=search, web=web(pages, seen)))
    assert [(kind, year, address) for kind, year, address, _ in found] == [("annual", 2025, f"{FILES}/annual/2026/ar2026.pdf"), ("interim", 2026, f"{FILES}/interim/2027/intrep.pdf")]
    assert not any("year=2024" in url or "year=2023" in url for url, *_ in seen)  # It stops at the newest one


def test_annual_results_alone_do_not_end_the_search(store):
    case = store.add_case(make_case(company=LENOVO, as_of=date(2027, 1, 2)))
    hit = SearchHit("Lenovo annual report 2025", "https://investor.lenovo.com/files/ar2025.pdf", "", None)
    found = own_reports(make_context(store, case, search=FakeSearch([hit]), web=web(year_tab_site(""))))
    assert [(kind, year) for kind, year, *_ in found] == [("annual", 2025), ("interim", 2026)]
    assert [kind for kind, *_ in own_reports(make_context(store, case, search=FakeSearch([]), web=web(year_tab_site(""))))] == ["results", "interim"]


def test_year_tabs_are_only_read_on_a_page_that_lists_reports():
    rows = [("https://x.com/reports?y=1", "2026/27"), ("https://x.com/reports?y=2", "FY2025/26"), ("https://x.com/reports?y=3", "2024"), ("https://x.com/reports?y=4", "2023"), ("https://x.com/a.pdf", "2026"), ("https://other.com/reports", "2026"), ("https://x.com/b", "News 2026")]
    links = "".join(f"<li><a href='{address}'>{words}</a></li>" for address, words in rows).encode()
    assert year_tabs(links, "https://x.com/reports", "x.com", date(2026, 12, 29)) == [("https://x.com/reports?y=1", 2026), ("https://x.com/reports?y=2", 2025), ("https://x.com/reports?y=3", None)]
    assert year_tabs(links, "https://x.com/products", "x.com", AS_OF) == []


@pytest.mark.parametrize("text, known", [("Lenovo Group Limited\nFY2025/26 ANNUAL RESULTS ANNOUNCEMENT\nfor the year ended March 31, 2026", True), ("Lenovo Group Limited\nANNUAL RESULTS ANNOUNCEMENT\nfor the year ended March 31, 2024", False)])
def test_the_message_says_when_only_the_annual_results_are_here(store, text, known):
    case = store.add_case(make_case(company=LENOVO, as_of=date(2027, 1, 2)))
    store.add_document(case.id, title="Results announcement", kind="filing", document_type="results_announcement", tier="B", content=b"x", pages=[{"text": text}])
    need = next(need for need in needs(store, case) if need.key == "annual_report")
    assert ("We have the annual results for 2025" in need.reason) == known and ("Most ratios" in need.without) != known


def test_the_website_is_found_only_if_it_names_the_company(store):
    hits = [SearchHit("MGM China Holdings Limited 2282 quote", "https://www.aastocks.com/2282", "MGM China 2282.HK", None),
            SearchHit("MGM China Holdings Limited Annual report", "https://en.mgmchinaholdings.com/ir", "Stock code 2282", None)]
    ctx = make_context(store, store.add_case(make_case(company=MGM)), search=FakeSearch(hits), web=web({}))
    assert find_website(ctx) == "en.mgmchinaholdings.com"
    other = make_context(store, store.add_case(make_case(company=MGM)), search=FakeSearch([SearchHit("Casino news", "https://www.mgmchinafans.com/", "A fan page", None)]), web=web({}))
    assert find_website(other) is None


def test_links_are_named_by_kind_and_year():
    assert label_of("Annual Report", "https://x.com/image/e02282_2025AR.pdf", AS_OF) == ("annual", 2025)
    assert label_of("Interim Report", "https://x.com/image/e02282+IR_2026.pdf", AS_OF) == ("interim", 2026)
    assert label_of("30 March 2026", "https://x.com/1_2025%20Annual%20Report.pdf", AS_OF) == ("annual", 2025)  # The file name beats the day it was published
    assert label_of("Annual Report 2025 | 28 April 2026", "https://x.com/933511f1.pdf", AS_OF) == ("annual", 2025)
    assert label_of("2025/26 Annual Report", "https://x.com/a.pdf", AS_OF) == ("annual", 2025)
    assert label_of("Sustainability Report 2025", "https://x.com/esg.pdf", AS_OF) is None


def test_a_report_from_after_the_cut_off_is_left_alone():
    assert not _published_by(("annual", 2025), date(2025, 12, 31)) and _published_by(("annual", 2024), date(2025, 12, 31))


def own_site_context(store, **pages):
    site = "https://en.mgmchinaholdings.com"
    served = {site: httpx.Response(200, html=f"<a href='{site}/image/2025AR.pdf'>Annual Report 2025</a>"),
              f"{site}/image/2025AR.pdf": httpx.Response(302, headers={"location": "https://filecache.investorroom.com/mr5ir_mgmchina/109/2025AR.pdf"}),
              "https://filecache.investorroom.com/mr5ir_mgmchina/109/2025AR.pdf": httpx.Response(200, content=pdf_file("MGM China Holdings Limited\nAnnual Report 2025", "INDEPENDENT AUDITOR'S REPORT\nTo the shareholders of MGM China Holdings Limited\nOpinion\nIn our opinion, the consolidated financial statements give a true and fair view", INCOME, BALANCE), headers={"content-type": "application/pdf"}), **pages}
    case = store.add_case(make_case(company=MGM.model_copy(update={"website": site})))
    store.set_questions(case.id, make_questions("lender", status="open"))
    return make_context(store, case, web=web(served))


def test_own_reports_are_stored_whole_and_read_by_code(store):
    ctx = own_site_context(store)
    assert [(kind, year) for kind, year, *_ in own_reports(ctx)] == [("annual", 2025)]
    bring_own_reports(ctx)
    [document] = ctx.store.documents(ctx.case_id)
    assert document.tier == "A" and document.page_count == 4  # Its own site forwards to a file server. That made it Tier D before
    assert fill_statements(ctx) > 10
    saved = {(item.item, item.period_end.year): item.value for item in ctx.store.facts(ctx.case_id) if item.period_end}
    assert Decimal(saved["revenue", 2025]) == 34787468 and Decimal(saved["short_term_borrowings", 2025]) == 5831553
    assert fill_statements(ctx) == 0  # A second round adds nothing twice


@pytest.mark.parametrize("day", [None, date(2026, 12, 27), date(2026, 12, 30)])
def test_a_file_that_may_be_newer_than_the_cut_off_is_refused(store, made, day):
    made["day"] = day
    ctx = own_site_context(store)
    bring_own_reports(ctx)
    assert ctx.store.documents(ctx.case_id) == []


def test_a_pdf_carries_its_own_date():
    assert abs((file_date(pdf_file("A page")) - date.today()).days) <= 1 and file_date(b"%PDF-broken") is None


def test_a_report_that_may_not_be_read_is_asked_for(store):
    ctx = own_site_context(store, **{"https://filecache.investorroom.com/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /")})
    ctx.run_id = begin_run(ctx.store, ctx.case)
    bring_own_reports(ctx)
    note_missing_reports(ctx)
    gap = next(gap for gap in ctx.store.gaps(ctx.case_id) if gap.item == "2025 annual report")
    assert gap.reason == "no_access" and "https://en.mgmchinaholdings.com/image/2025AR.pdf" in gap.request and ctx.store.documents(ctx.case_id) == []


def test_the_same_file_server_is_not_trusted_for_others(store):
    ctx = own_site_context(store, **{"https://filecache.investorroom.com/other/report.pdf": httpx.Response(200, content=pdf_file("Another company"), headers={"content-type": "application/pdf"})})
    bring_own_reports(ctx)
    from app.tools.research import _kind_of
    assert _kind_of(ctx, "https://filecache.investorroom.com/other/report.pdf", "https://filecache.investorroom.com/other/report.pdf") == "web_page"
    assert web_document_type("https://filecache.investorroom.com/mr5ir_mgmchina/a.pdf", ctx.case.company.website) == "web_page"


def test_copies_of_exchange_notices_are_blocked():
    assert blocked_site("https://newsfile.futunn.com/public/NN-PersistNoticeAttachment/1.pdf") and blocked_site("https://newsfile.moomoo.com/a.pdf") and blocked_site("http://notice.10jqka.com.cn/api/pdf/1.pdf") and not blocked_site("https://www.futunn.com/")


# ------------------------------------------------------------------ guards on saved facts
def test_a_yes_or_no_figure_needs_a_yes_or_no(store):
    ctx = own_site_context(store)
    bring_own_reports(ctx)
    page = next(page for page in ctx.store.pages(ctx.case_id) if "Operating profit" in page.text)
    asked = {"question_id": "LEN-1", "item": "ebitda_adjustments_published", "page_id": page.id, "quote": "Operating profit 6,709,200 6,156,404"}
    assert "yes or no" in str(call_tool(ctx, "financial", "save_fact", {**asked, "text_value": "The page has a table of adjustments"}))
    net = {**asked, "item": "current_liabilities", "value": "5,414,327", "currency": "HKD", "scale": "thousand", "period_end": "2025-12-31", "quote": "Net current liabilities 5,414,327"}
    assert "less current assets" in str(call_tool(ctx, "financial", "save_fact", net))


def test_a_new_conversion_price_is_not_the_day_the_bonds_were_issued():
    notice = "2026.05.12 ADJUSTMENT TO CONVERSION PRICE OF EUR1,500,000,000 ZERO COUPON GUARANTEED CONVERTIBLE BONDS DUE 2029"
    assert wrong_act("In May 2026 the company issued EUR 1,500.0 million of zero coupon guaranteed convertible bonds due 2029.", [notice])
    assert wrong_act("The company issued EUR 1.5 billion of convertible bonds in May 2026.", [notice])
    assert wrong_act("The conversion price of the bonds changed in May 2026.", [notice]) is None
    assert wrong_act("In December 2024 the company issued EUR 1.5 billion of convertible bonds.", [notice, "On 5 December 2024, the Group completed the issuance of EUR1.5 billion zero coupon convertible bonds"]) is None


def test_a_loan_limit_is_saved_under_its_own_name():
    quote = "In addition, the Group is required to maintain an interest coverage ratio of no less than 2.5 to 1.0 at each quarter end"
    assert _covenant_named(quote, "covenant_min_debt_service_cover") == "covenant_min_interest_cover" and _covenant_named(quote, "covenant_min_interest_cover") is None
    assert _covenant_named("a debt service coverage ratio of at least 1.2", "covenant_min_interest_cover") == "covenant_min_debt_service_cover"
    assert _covenant_named("The ratio must be at least 1.2", "covenant_min_debt_service_cover") is None


def half_year(case, **changed):
    start, half, end = date(2025, 1, 1), date(2025, 6, 30), date(2025, 12, 31)
    flows = {"revenue": (100, 45, 55), "interest_expense": (10, 5, 4), "cash_tax": (6, None, None)}
    facts = [fact(item, str(value), case=case, start=begin, end=last) for item, values in flows.items() for value, begin, last in zip(values, (start, start, date(2026, 1, 1)), (end, half, date(2026, 6, 30))) if value is not None]
    balances = {"cash_unrestricted": (20, 30), "short_term_borrowings": (40, 50), "principal_due_12m": (41, None), **changed}
    dates = {"principal_due_12m": date(2026, 12, 31)}
    facts += [fact(item, str(value), case=case, end=dates.get(item, day)) for item, values in balances.items() for value, day in zip(values, (end, date(2026, 6, 30))) if value is not None]
    return build_history(facts, {item.id: SourceInfo("A") for item in facts}, case.company.legal_name)


def test_a_missing_tax_line_does_not_stop_the_last_12_months():
    now = half_year(make_case()).current
    assert "last 12 months" in now.label and now.get("revenue").value == D("110000000") and now.get("cash_tax").value == D("6000000")
    assert now.get("cash_unrestricted").value == D("30000000") and now.get("principal_due_12m") is None  # That schedule started at the year-end


def test_an_announced_dividend_does_not_hide_the_ones_that_were_paid():
    case = make_case()
    facts = [*(fact(item, "100", case=case) for item in ("revenue", "net_profit", "operating_profit", "total_assets")), fact("dividends_and_distributions", "60", case=case), fact("dividends_and_distributions", "13", case=case, start=date(2026, 1, 1), end=date(2026, 12, 31))]
    history = build_history(facts, {item.id: SourceInfo("A") for item in facts}, case.company.legal_name)
    assert history.current.get("dividends_and_distributions").value == D("60000000")


def test_debt_under_two_names_is_one_debt():
    now = half_year(make_case(), short_term_borrowings=(None, 50), short_term_debt=(40, None), total_debt_reported=(99, None), goodwill=(7, None)).current
    assert now.get("total_debt_reported") is None and "2025-12-31" in now.get("goodwill").notes[0]
    assert "last 12 months" in now.label and now.get("short_term_debt") is None and now.get("short_term_borrowings").value == D("50000000")


def test_two_balance_sheet_dates_are_never_mixed():
    history = half_year(make_case(), cash_unrestricted=(20, None))
    assert "12 months to" not in history.current.label and any("balance sheet of 2026-06-30 is incomplete" in note for note in history.notes)


def test_a_clear_answer_beats_a_vague_one():
    case = make_case()
    facts = [fact("ebitda_adjustments_published", None, case=case, text_value=text) for text in ("The page says a table can be found", "yes, its own table")]
    history = build_history(facts, {item.id: SourceInfo("A") for item in facts}, case.company.legal_name)
    assert history.said_yes("ebitda_adjustments_published")


# ------------------------------------------------------------------ figures and rules
def test_gains_below_operating_profit_are_not_taken_out_of_ebitda():
    figures = {"operating_profit": "100", "depreciation_amortisation": "50", "interest_expense": "20", "one_off_gains": "200", "cash_tax": "0", "maintenance_capex": "0", "short_term_debt": "0", "long_term_debt": "0"}
    assert clean_base(Figures.of({**figures, "pre_tax_profit": "280"})).ebitda.value == 150
    assert clean_base(Figures.of({**figures, "pre_tax_profit": "80"})).ebitda.value == -50


KM1 = """2026年 2026年
9月30日 6月30日
核心一级资本充足率（%） 13.07 13.20
Liquidity coverage ratio (%) 138.88 139.10
Minimum common equity tier 1 ratio requirement (%) 9.00 9.00"""


def test_bank_ratios_are_read_at_each_date():
    found = dated_ratios([("p1", KM1)])
    assert found["cet1_ratio"][date(2026, 9, 30)][0] == "13.07" and found["lcr"][date(2026, 6, 30)][0] == "139.10" and set(found) == {"cet1_ratio", "lcr"}
    assert date(2026, 9, 30) not in dated_ratios([("p1", KM1), ("p2", KM1.replace("13.07", "13.70"))])["cet1_ratio"]  # Two tables that disagree


def test_the_newest_quarter_comes_from_two_totals():
    case = make_case(company_type="bank")
    facts = [fact("net_profit", value, case=case, currency="RMB", scale="million", start=date(2026, 1, 1), end=end) for value, end in (("288278", date(2026, 9, 30)), ("180000", date(2026, 6, 30)))]
    history = build_history(facts, {item.id: SourceInfo("B") for item in facts}, case.company.legal_name)
    assert history.current.get("latest_quarter_profit").value == D("108278000000")


def test_a_more_careful_agent_still_gives_conditions():
    allowed = Allowed(verdict="lend", row="None of the above", reasons=["None of the above"], conditions=[])
    decision = Decision(id="d", run_number=1, judgements=[], verdict="lend_with_conditions", reasons_for=[], reasons_against=[], would_change_verdict=["The next quarterly report.", "A new rating"], final_draft_verdict="lend_with_conditions")
    shown = as_decided(allowed, decision, VerdictInputs(goal="lender", check_by="31 March 2027"))
    assert len(shown.conditions) == 2 and "next quarterly report" in shown.conditions[0] and "more careful" in shown.reasons[0]
    assert as_decided(allowed, decision.model_copy(update={"final_draft_verdict": "lend"}), VerdictInputs(goal="lender")) is allowed
