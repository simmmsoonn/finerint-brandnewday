"""Mistakes found on 2 January 2027, when each of the three options was tried on the screen with real companies."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from app.agents.crucial import fetch_price, share_count
from app.agents.intake import ASSUMPTIONS, _look_in_the_group, _said_once
from app.agents.research import bring_own_reports, fill_statements
from app.agents.scope import in_scope
from app.data.net import QuotaUsed
from app.schemas import Company
from app.tools import call_tool
from app.tools.own_site import find_website, own_reports
from app.rules.figures import SourceInfo, build_history, fact_amount
from app.rules.startup import startup_ratios
from app.tools.records import _without_examples
from app.tools.services import Filing, SearchHit, Wikidata
from app.tools.statements import cash_notes, filing_figures, lease_notes, share_counts, statement_figures

from .builders import fact
from .conftest import make_case, make_questions
from .fakes import FakeEdgar, FakeSearch, make_context, web

LENOVO = Company(legal_name="Lenovo Group Limited", stock_code="0992.HK", listed_on_hkex=True, confirmed_by_user=True)
EXCHANGE = "Q496672"


class NoCredits(FakeSearch):
    def search(self, *_, **__):
        raise QuotaUsed("The web search has no credits left")


def claim(value, rank="normal", **qualifiers):
    return {"rank": rank, "mainsnak": {"datavalue": {"value": value}}, "qualifiers": {name: [{"datavalue": {"value": each}}] for name, each in qualifiers.items()}}


def wikidata(*items, status=200, seen=None):
    """Answers like www.wikidata.org: a search gives numbers, and a second question their claims."""
    entities = {f"Q{number}": {"claims": claims} for number, claims in enumerate(items, 1)}

    def answer(request):
        if seen is not None:
            seen.append(dict(request.url.params))
        if request.url.params["action"] == "query":
            return httpx.Response(status, json={"query": {"search": [{"title": name} for name in entities]}})
        return httpx.Response(200, json={"entities": entities})
    return Wikidata(httpx.Client(transport=httpx.MockTransport(answer)))


def listed(code, *sites):
    return {"P414": [claim({"id": EXCHANGE}, P249=code)], "P856": list(sites)}


def test_without_search_credits_the_website_comes_from_wikidata(store):
    seen = []
    other, right = listed("2038", claim("https://www.other.com/")), listed("992", claim("https://old.example.com/", "deprecated"), claim("https://www.lenovo.com/cn", P582="2020"), claim("https://www.lenovo.com"))
    ctx = make_context(store, store.add_case(make_case(company=LENOVO)), search=NoCredits(), wikidata=wikidata(other, right, seen=seen))
    assert find_website(ctx) == "www.lenovo.com"
    assert seen[0]["srsearch"] == f"haswbstatement:P414={EXCHANGE} Lenovo"  # Only the company's name is sent


@pytest.mark.parametrize("items", [
    [listed("0993", claim("https://www.lenovo.com"))],  # Another company's code
    [{"P414": [claim({"id": "Q13677"}, P249="992")], "P856": [claim("https://www.lenovo.com")]}],  # Another exchange
    [listed("0992", claim("https://www.hkexnews.hk/lenovo"))],  # A site that may not be read
    [listed("0992", claim("https://www.someone-else.com"))],  # A site that isn't the company's: anyone can edit Wikidata
    [listed("0992")],
    [],
])
def test_a_wikidata_match_needs_the_code_and_the_companys_own_site(store, items):
    ctx = make_context(store, store.add_case(make_case(company=LENOVO)), search=NoCredits(), wikidata=wikidata(*items), web=web({"https://www.someone-else.com/": httpx.Response(200, html="<title>Someone else</title>")}))
    assert find_website(ctx) is None


def test_a_wikidata_that_fails_stops_nothing(store):
    page = httpx.Response(200, html="<title>Lenovo Group Limited</title>")
    ctx = make_context(store, store.add_case(make_case(company=LENOVO)), search=NoCredits(), wikidata=wikidata(status=429), web=web({"https://www.lenovo.com/": page}))
    assert find_website(ctx) == "www.lenovo.com"  # The address that it would choose itself, and whose front page carries its name


def test_wikidata_finds_a_company_by_its_lei():
    lei = "254900VUZRGD5U73RE46"
    assert wikidata({"P1278": [claim(lei)], "P856": [claim("https://www.lenovo.com")]}).websites("Lenovo Group Limited", None, lei) == ["https://www.lenovo.com"]
    assert wikidata({"P1278": [claim("5493000000000000CLP0")], "P856": [claim("http://www.colonialprop.com/")]}).websites("CLP Holdings Limited", "0002.HK", lei) == []


PARENT = Company(legal_name="Prenetics Global Ltd", cik="1876431", place_of_registration="Cayman Islands", scope_evidence="Files with the SEC as CIK 1876431 (Nasdaq)")
LIST = b"<html><body><p>Subsidiaries of Prenetics Global Limited</p><table><tr><td>Prenetics Asia Limited</td><td>British Virgin Islands</td></tr><tr><td>%s</td><td>%s</td></tr></table></body></html>"


def group(store, name=b"Prenetics Limited", place=b"Hong Kong", filed="2021-11-09", goal="startup", typed="Prenetics Limited"):
    hit = {"accession": "0001104659-21-136233", "file": "ex21-1.htm", "form": "F-4", "filed": filed, "file_type": "EX-21.1", "period": None, "description": ""}
    case = store.add_case(make_case(goal, company=Company(legal_name=typed), as_of=date(2021, 12, 31)))
    store.update_case(case.id, company_matches=[PARENT], assumptions=["No public record has exactly this name. The closest is Prenetics Global Ltd. Confirm which company you mean.", "The valuation isn't known."])
    ctx = make_context(store, store.get_case(case.id), edgar=FakeEdgar(hits=[hit], files={"ex21-1.htm": LIST % (name, place)}))
    _look_in_the_group(ctx)
    return ctx.case


def test_the_parents_list_of_subsidiaries_proves_a_hong_kong_start_up(store):
    case = group(store)
    assert in_scope(case.company) and case.company.legal_name == "Prenetics Limited" and case.company.cik == "1876431"
    assert "list of subsidiaries that it filed with the SEC on 2021-11-09" in case.company.scope_evidence and not case.company.confirmed_by_user
    assert not any("No public record" in text for text in case.assumptions) and any("figures are those of its group" in text for text in case.assumptions)


@pytest.mark.parametrize("changes", [{"place": b"Taiwan"}, {"name": b"Prenetics Limited Taiwan Branch"}, {"filed": "2022-03-01"}, {"goal": "lender"}, {"typed": "Harbour Robots Limited"}])
def test_nothing_else_makes_a_start_up_a_hong_kong_company(store, changes):
    assert not in_scope(group(store, **changes).company)


def test_an_unknown_answer_is_stated_once():
    """The start-up's plan said five things twice, once in the agent's own words."""
    code = list(ASSUMPTIONS["startup"].values())
    agent = ["The stage of the funding round is not known.", "The proposed raise amount is not known.", "The valuation is not known.", "No must-have conditions were given by the user."]
    new = ["The Hong Kong listing check could not be completed because the search service has no credits.", "No pitch materials were uploaded, so no founder claims are available to verify against documents."]
    assert _said_once([*code, *agent, *new], code) == [*code, *new]
    lender = list(ASSUMPTIONS["lender"].values())
    assert _said_once([*lender, "The facility type isn't known, so a general loan is assumed given the HKD 800 million amount."], lender) == lender  # And nothing that code says is lost


def investor_site(store, **pages):
    company = Company(legal_name="Xiaomi Corporation", stock_code="1810.HK", website="www.mi.com", listed_on_hkex=True, confirmed_by_user=True)
    return own_reports(make_context(store, store.add_case(make_case(company=company)), search=NoCredits(), web=web({"https://www.mi.com": httpx.Response(200, html="<a href='/phones'>Phones</a>"), **pages})))


def test_reports_are_found_on_an_investor_site_that_the_main_site_does_not_link_to(store):
    site = "https://ir.mi.com"
    front = "<a href='/financial-information/annual-interim-reports'>Annual &amp; Interim Reports</a>"
    tabs = "<a href='?year=2026'>2026</a><a href='?year=2025'>2025</a>"
    page = f"{site}/financial-information/annual-interim-reports"
    found = investor_site(store, **{site: httpx.Response(200, html=front), page: httpx.Response(200, html=f"{tabs}<p><a href='/static-files/b903a881'>2026 Interim Report</a></p>"), f"{page}?year=2026": httpx.Response(200, html=tabs),
                                    f"{page}?year=2025": httpx.Response(200, html=f"{tabs}<p><a href='https://files.example.com/Xiaomi%202025%20AR_EN.pdf'>2025 Annual Report</a></p>")})
    assert [(kind, year, address) for kind, year, address, _ in found] == [("annual", 2025, "https://files.example.com/Xiaomi%202025%20AR_EN.pdf"), ("interim", 2026, f"{site}/static-files/b903a881")]
    assert investor_site(store) == []  # None of the usual addresses exists


def test_a_price_that_was_found_is_not_called_unknown(store):
    case = store.add_case(make_case("equity", company=LENOVO))
    store.update_case(case.id, assumptions=list(ASSUMPTIONS["equity"].values()))

    class Market:
        ready = staticmethod(lambda: True)
        closing_price = staticmethod(lambda *_: SimpleNamespace(price="10.5", currency="HKD", day=date(2026, 12, 29), source="Yahoo Finance"))
    ctx = make_context(store, store.get_case(case.id), market=Market())
    fetch_price(ctx)
    assert ctx.case.intake.share_price == "10.5" and not any("share price" in text for text in ctx.case.assumptions) and len(ctx.case.assumptions) == len(ASSUMPTIONS["equity"]) - 1


# ------------------------------------------------------------------ the lending run: Lenovo's own layout
CASH_FLOW = """Consolidated cash flow statement
For the year ended March 31, 2026
2026 2025
Note US$’000 US$’000
Cash flows from operating activities
Net cash generated from operations 31(a) 5,304,003 2,312,940
Interest paid (585,595) (725,686)
Tax paid (694,703) (487,432)
Net cash generated from operating activities 4,023,705 1,099,822
Cash flows from investing activities
Purchase of property, plant and equipment (653,978) (352,979)
Payment for construction-in-progress (608,017) (313,499)
Payment for intangible assets (596,979) (484,674)
Purchase of financial assets at fair value through profit or loss (284,028) (155,775)
Net cash used in investing activities (1,909,137) (1,056,275)"""
BALANCE = """Consolidated balance sheet
At March 31, 2026
2026 2025
Note US$’000 US$’000
Inventories 18 11,720,885 7,923,804
Total assets 57,129,094 44,230,812
Total liabilities 48,685,481 37,570,895
Total equity 8,443,613 6,659,917"""
NOTE = """31 Note to the consolidated cash flow statement
(a) Reconciliation of profit before taxation to net cash generated from operations
2026 2025
US$’000 US$’000
Profit before taxation 2,669,908 1,480,870
Finance costs 688,102 773,269
Depreciation of property, plant and equipment 521,892 453,861
Depreciation of right-of-use assets 118,381 115,965
Amortization of intangible assets 777,958 849,309
Other items 147,347 325,769
Increase in inventories (3,935,889) (1,294,730)
Increase in trade, lease and notes receivables, deposits,
prepayments and other receivables (7,060,703) (3,001,091)
Increase in trade and notes payables, provisions,
other payables and accruals 11,377,932 2,562,146
Effect of foreign exchange rate changes (925) 47,572
Net cash generated from operations 5,304,003 2,312,940"""
DEBTS = """Notes to the financial statements
For the year ended March 31, 2026
(b) Reconciliation of financing liabilities
2026 2025
Financing liabilities US$’000 US$’000
Short-term loans — current 280,678 65,364
Lease liabilities — current 110,017 94,972
Lease liabilities — non-current 305,397 269,828"""


def values(lines, item):
    return {line.end.year: abs(line.amount) for line in lines if line.item == item}


def test_lenovos_depreciation_construction_and_leases_are_read():
    pages = [("a", BALANCE), ("b", CASH_FLOW), ("c", NOTE), ("d", DEBTS)]
    printed = statement_figures(pages)
    assert values(printed, "capital_spending") == {2026: 1858974, 2025: 1151152}  # With the payment for construction-in-progress
    assert values(cash_notes(pages, printed), "depreciation_amortisation") == {2026: 1418231, 2025: 1419135}
    leases = lease_notes(pages, printed)
    assert values(leases, "lease_liabilities_due_12m") == {2026: 110017, 2025: 94972} and values(leases, "lease_liabilities_noncurrent") == {2026: 305397, 2025: 269828}


def test_a_table_that_does_not_add_up_gives_no_depreciation():
    pages = [("a", BALANCE), ("b", CASH_FLOW), ("c", NOTE.replace("Finance costs 688,102", "Finance costs 588,102"))]
    assert 2026 not in values(cash_notes(pages, statement_figures(pages)), "depreciation_amortisation")
    assert cash_notes([("c", NOTE)]) == []  # Without the statement nobody knows which year "2026" is


# ------------------------------------------------------------------ the start-up run: Prenetics' prospectus
PROSPECTUS = b"""<html><body>
<p>CONDENSED BALANCE SHEETS</p><p>(Expressed in United States dollars)</p><table><tr><td></td><td>September 30, 2021</td><td>December 31, 2020</td></tr><tr><td>Cash and cash equivalents</td><td>226,963</td><td>1,000</td></tr><tr><td>Total assets</td><td>340,418,000</td><td>1,000</td></tr><tr><td>Total liabilities</td><td>340,418,000</td><td>1,000</td></tr></table><p>F-86</p>
<p>Consolidated statement of financial position at June 30, 2021 - unaudited</p><p>(Expressed in United States dollars unless otherwise indicated)</p>
<table><tr><td>Note</td><td>June 30, 2021 $</td><td>December 31, 2020 (audited) $</td></tr>
<tr><td>Inventories</td><td></td><td>4,119,292</td><td>4,497,577</td></tr><tr><td>Cash and cash equivalents</td><td></td><td>37,581,411</td><td>14,489,880</td></tr><tr><td>Total assets</td><td></td><td>148,989,486</td><td>78,883,311</td></tr><tr><td>Contract liabilities</td><td></td><td>8,135,258</td><td>7,054,586</td></tr><tr><td>Total liabilities</td><td></td><td>403,093,668</td><td>47,876,304</td></tr></table><p>F-53</p>
<p>Condensed consolidated statement of cash flows for the six months ended June 30, 2021 - unaudited</p><p>(Expressed in United States dollars unless otherwise indicated)</p>
<table><tr><td>For the six months ended</td></tr><tr><td>June 30, 2021 $</td><td>June 30, 2020 $</td></tr><tr><td>Operating activities</td></tr><tr><td>Net cash (used in)/generated from operating activities</td><td>(949,244)</td><td>2,263,799</td></tr>
<tr><td>Investing activities</td></tr><tr><td>Payment for purchase of property, plant and equipment</td><td>(4,231,711)</td><td>(300,707)</td></tr><tr><td>Payment for purchase of intangible assets</td><td>(1,472,542)</td><td>(4,124)</td></tr></table></body></html>"""


def test_a_start_ups_newest_cash_comes_from_its_prospectus(store):
    company = Company(legal_name="Prenetics Limited", cik="1876431", place_of_registration="Hong Kong", hong_kong_incorporated=True, confirmed_by_user=True)
    case = store.add_case(make_case("startup", company=company, as_of=date(2021, 12, 31)))
    store.set_questions(case.id, make_questions("startup", status="open"))
    filings = [Filing(1876431, form, filed, None, "0001104659-21-154736", "f4a.htm") for form, filed in (("425", date(2021, 12, 31)), ("F-4/A", date(2021, 12, 30)), ("F-4", date(2022, 2, 1)))]
    hit = {"accession": "0001104659-21-136233", "file": "ex21-1.htm", "form": "F-4", "filed": "2021-11-09", "file_type": "EX-21.1", "period": None, "description": ""}
    ctx = make_context(store, case, edgar=FakeEdgar(filings=filings, hits=[hit], files={"f4a.htm": PROSPECTUS, "ex21-1.htm": LIST % (b"Prenetics Limited", b"Hong Kong")}))
    bring_own_reports(ctx)
    assert {(document.document_type, str(document.published_on)) for document in store.documents(case.id)} == {("prospectus", "2021-12-30"), ("company_announcement", "2021-11-09")}
    fill_statements(ctx)
    held = {(fact.item, str(fact.period_end)): fact_amount(fact) for fact in store.facts(case.id)}
    assert held["cash_balance", "2021-06-30"] == 37581411 and held["customer_prepayments", "2021-06-30"] == 8135258
    assert held["operating_cash_flow", "2021-06-30"] == -949244 and held["capital_spending", "2021-06-30"] == 5704253
    assert not any(day == "2021-09-30" for _, day in held)  # The cash of the listed shell isn't the start-up's
    facts = store.facts(case.id)
    runway = next(ratio for ratio in startup_ratios(build_history(facts, {fact.id: SourceInfo("A") for fact in facts}, company.legal_name), case.intake) if ratio.code == "S1")
    assert 26 < float(runway.value) < 27  # It said 1.0 months, on the cash of March 2021


def test_an_unconsolidated_or_proforma_statement_is_not_read():
    page = "Unaudited pro forma condensed combined statement of financial position | x\nCONDENSED BALANCE SHEETS\n(Expressed in United States dollars)\nSeptember 30, 2021 | December 31, 2020\nTotal assets | 340,418,000 | 1,000"
    assert filing_figures([("p", page)]) == []


# ------------------------------------------------------------------ the shares run: Xiaomi has two classes of shares
MANDATE = "As at January 1, 2025, 2,467,437,966 new Shares were available for issue under the 2023 Share Scheme Mandate"
AVERAGE = "13 Earnings per share\n(a) Basic\nWeighted average number of outstanding ordinary shares\n(thousand shares) 25,656,635 24,825,170\nBasic earnings per share (expressed in RMB per share) 1.62 0.95"


def test_shares_that_may_be_issued_are_not_the_shares_in_issue():
    """The report said that Xiaomi's share count grew by 945% in a year, and so "Sell". It grew by about 3%."""
    assert share_counts([("p", f"Share capital\nNumber of ordinary shares\n{MANDATE}")]) == []
    kept = share_counts([("p", "Share capital\nNumber of ordinary shares\nIssued:\nAt 31 December 2025 9,092,234,841\nAt 31 December 2024 9,162,000,000")])
    assert [line.value for line in kept] == ["9,092,234,841", "9,162,000,000"]


def shares_case(store, *pages):
    case = store.add_case(make_case("equity", company=Company(legal_name="Xiaomi Corporation", stock_code="1810.HK", listed_on_hkex=True, confirmed_by_user=True)))
    store.set_questions(case.id, make_questions("equity", status="open"))
    store.add_document(case.id, title="Xiaomi annual report 2025", kind="filing", document_type="annual_report", tier="A", publisher="Xiaomi", origin="xiaomi", url="https://ir.mi.com/ar.pdf", published_on=date(2026, 4, 28), content=b"x", pages=[{"text": page} for page in pages])
    return case


def test_one_class_of_shares_is_not_the_whole_company(store):
    """4.4 billion Class A shares gave a value of HKD 109 billion. All 25.7 billion give about HKD 630 billion."""
    one_class = "Issued Shares\nAs at 31 December 2025, the total number of issued Class A Shares was 4,445,553,144"
    found = share_count(store, shares_case(store, one_class, AVERAGE))
    assert found.count == "25656635000" and "page 2" in found.source
    assert share_count(store, shares_case(store, "As at 31 December 2025, the total number of issued Shares was 26,047,235,278", one_class, AVERAGE)).count == "26047235278"


def test_an_agent_cannot_save_them_either(store):
    case = shares_case(store, MANDATE)
    ctx = make_context(store, case)
    question = next(question.id for question in store.questions(case.id))
    answer = call_tool(ctx, "financial", "save_fact", {"question_id": question, "item": "shares_outstanding", "value": "2467437966", "unit": "shares", "period_end": "2024-12-31", "page_id": store.pages(case.id)[0].id, "quote": MANDATE})
    assert "aren't all the shares in issue" in answer["error"] and not store.facts(case.id)


# ------------------------------------------------------------------ the start-up's ratios
def startup_figures(*facts_given):
    case = make_case("startup", name="Prenetics Limited", as_of=date(2021, 12, 31))
    facts = [fact(item, value, case=case, company="Prenetics Limited", currency="USD", scale="one", start=start, end=end) for item, value, start, end in facts_given]
    history = build_history(facts, {each.id: SourceInfo("A") for each in facts}, "Prenetics Limited")
    return {ratio.code: ratio for ratio in startup_ratios(history, case.intake)}


YEAR, HALF, BEFORE = (date(2020, 1, 1), date(2020, 12, 31)), (date(2021, 1, 1), date(2021, 6, 30)), (date(2020, 1, 1), date(2020, 6, 30))


def test_the_cash_runway_includes_capital_spending():
    """The year had no capital spending on file, so the 12 months to June left it out and gave 58 months."""
    ratios = startup_figures(("revenue", "65179515", *YEAR), ("operating_cash_flow", "-2879711", *YEAR), ("operating_cash_flow", "-949244", *HALF), ("operating_cash_flow", "2263799", *BEFORE), ("capital_spending", "5704253", *HALF), ("capital_spending", "304831", *BEFORE),
                             ("revenue", "136477480", *HALF), ("revenue", "11980796", *BEFORE), ("cash_balance", "37581411", None, HALF[1]), ("cash_balance", "14489880", None, YEAR[1]), ("customer_prepayments", "8135258", None, HALF[1]), ("operating_cash_flow", "-900000", date(2021, 4, 1), HALF[1]))
    assert 26.5 < float(ratios["S1"].value) < 26.6 and not any("not included" in note for note in ratios["S1"].notes)


def test_one_off_revenue_is_compared_with_the_same_period():
    ratios = startup_figures(("revenue", "65179515", *YEAR), ("revenue", "136477480", *HALF), ("revenue", "11980796", *BEFORE), ("one_off_revenue", "50914543", *YEAR), ("one_off_revenue", "128476057", *HALF))
    assert ratios["S7"].display == "94.1%" and ratios["S7"].level == "high"


def test_the_newest_round_counts():
    ratios = startup_figures(("revenue", "65179515", *YEAR), ("cash_balance", "37581411", None, HALF[1]), ("pre_money_valuation", "850000000", None, HALF[1]), ("pre_money_valuation", "1150000000", None, date(2021, 12, 30)), ("new_investment", "30000000", None, date(2021, 12, 30)), ("new_investment", "60000000", None, date(2021, 12, 30)))
    assert float(ratios["POST_MONEY"].value) == 1210000000 and any("more than one amount" in note for note in ratios["POST_MONEY"].notes)


def test_a_plan_names_nobody_from_memory():
    known = "prenetics limited, diagnostics and circledna, danny yeung"
    assert _without_examples("Are the founders' (e.g. Philip Ching, Zack Li) experience and key claims proven?", known) == "Are the founders' experience and key claims proven?"
    assert _without_examples("How much revenue (e.g. CircleDNA) is signed?", known) == "How much revenue (e.g. CircleDNA) is signed?"
    assert _without_examples("Do the unit economics work (gross margin per test)?", known) == "Do the unit economics work (gross margin per test)?"


# ------------------------------------------------------------------ with live web search, 2 January 2027
def test_a_file_server_is_not_the_companys_website(store):
    """The search gave cnbj1.fds.api.xiaomi.com. Nothing lists reports there, so the newest annual report in the case was of 2019."""
    xiaomi = Company(legal_name="Xiaomi Corporation", stock_code="1810.HK", listed_on_hkex=True, confirmed_by_user=True)
    hits = [SearchHit("Xiaomi Corporation 2019 annual report", "https://cnbj1.fds.api.xiaomi.com/company/2019.pdf", "Xiaomi Corporation Stock Code: 1810", None)]
    front = web({"https://www.mi.com/": httpx.Response(200, html="<title>Xiaomi Corporation</title>")})
    case = store.add_case(make_case(company=xiaomi))
    assert find_website(make_context(store, case, search=FakeSearch(hits), wikidata=wikidata(listed("1810", claim("https://www.mi.com"))), web=front)) == "www.mi.com"
    assert find_website(make_context(store, case, search=FakeSearch(hits), wikidata=wikidata(), web=web({}))) == "www.xiaomi.com"
    people = [SearchHit("Xiaomi Corporation investors", "https://ir.xiaomi.com/reports", "Xiaomi Corporation Stock Code: 1810", None)]
    assert find_website(make_context(store, case, search=FakeSearch([*hits, *people]), wikidata=wikidata(), web=web({}))) == "ir.xiaomi.com"


def test_shares_in_millions_with_the_unit_above_the_table(store):
    """New World prints "Number of shares (million)" and then 2,516.6. A wrong number made the whole company worth HKD 87.9 million."""
    note = "Number of shares (million)\n2026 2025\nWeighted average number of shares for calculating\nbasic and diluted losses per share 2,516.6 2,516.6"
    wrong = "As at 30 June 2026, the total number of issued shares held by the trust was 34,812,500"
    assert share_count(store, shares_case(store, wrong, note)).count == "2516600000"
