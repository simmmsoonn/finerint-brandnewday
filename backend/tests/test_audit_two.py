"""The second audit of 1 January 2027: faults in the code of rule version 13 and the fix lists."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import parse_qsl, urlsplit

import httpx
import pytest

from app.agents import research
from app.agents.context import Stopped
from app.agents.crucial import company_key, drop_early, needs, started_without, tried_before
from app.agents.deciding import _margins
from app.agents.explain import true_ratios
from app.agents.gaps import tidy_gaps
from app.agents.graph import begin_run
from app.agents.updating import _lines, can_update, run_update
from app.data import net
from app.schemas import Company
from app.tools import call_tool
from app.tools.own_site import site_score
from app.tools.records import page_sources
from app.tools.statements import statement_figures

from .conftest import make_case, make_questions, register
from .fakes import make_context, pdf_file
from .test_fix_list import ANNUAL, HALF, INTERIM, SHEET, listed_case, put, ratio, web_context
from .test_m4_api import approved_run, make_client, new_case, until, upload
from .test_update import Models, gap_named, owner_store


# ------------------------------------------------------------------ cycle 1: run order and recovery
def test_an_update_that_stops_while_deciding_can_go_on(store):
    """Deciding clears the old decision first. A stop in that minute used to leave only a whole new run."""
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    for stage in ("awaiting_approval", "researching"):
        store.set_stage(case.id, stage)
    run = begin_run(store, case, {"update": {"changed": ["share_price"], "answers": [], "files": [], "known": []}})
    store.save_run(run, ended=True)
    store.set_stage(case.id, "stopped", "You stopped this run")
    assert can_update(store, store.get_case(case.id))


def test_a_company_that_nobody_looked_up_yet_isnt_said_to_have_no_reports(store):
    case = listed_case(store)
    run = begin_run(store, case)
    store.save_run(run, state={"own_reports": {"company": company_key(case), "stored": [], "unread": []}})
    other = store.update_case(case.id, company=Company(legal_name="Third Firm Limited", stock_code="0888.HK", website="www.third.com"))
    tried = tried_before(store, other)
    assert tried is None and needs(store, other, tried, looked=tried is not None) == [] and started_without(store, other, looked=False) == []


def test_reports_of_the_first_company_go_also_after_a_restart(store):
    """The list of fetched files is empty if the server restarted in the middle of the look."""
    case = listed_case(store)
    upload = put(store, case, ANNUAL, "annual_report")
    store.add_document(case.id, title="First company interim", kind="filing", document_type="interim_results", tier="B", content=b"x", pages=[{"text": "x"}], published_on=date(2026, 9, 1))
    drop_early(store, case)
    assert [document.id for document in store.documents(case.id)] == [upload.id]


def test_a_later_price_date_alone_is_refused_too(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, goal="equity", as_of_date="2026-06-30", intake={"share_price": "30", "share_price_currency": "HKD", "share_price_date": "2026-06-30"})
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        owner = client.app.state.sessions.owner(alice["Authorization"][7:]).store
        owner.set_stage(case_id, "stopped", "x")
        run = owner.latest_run(case_id)
        owner.save_run(run["id"], state={**run["state"], "update": {}}, ended=True)
        reply = client.post(f"/api/cases/{case_id}/update", json={"details": {"share_price_date": "2026-07-05"}}, headers=alice)
        assert reply.status_code == 422 and "after the date" in reply.json()["message"]


# ------------------------------------------------------------------ cycle 2: tools
def researcher(store):
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    page = store.pages(case.id, put(store, case, [*ANNUAL, "Revenue 1,000 900\nProfit for the year 100 90"], "annual_report").id)[-1]
    ctx = make_context(store, case)
    ctx.working_on = ["EQ-2", "EQ-3", "COM-1"]
    return ctx, page


REVENUE = {"item": "revenue", "value": "1,000", "currency": "RMB", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "quote": "Revenue 1,000 900\nProfit for the year 100 90"}


def test_a_complete_figure_isnt_refused_for_a_missing_label(store):
    ctx, page = researcher(store)
    saved = call_tool(ctx, "financial", "save_fact", REVENUE)  # Without question_id and page_id
    fact = next(fact for fact in store.facts(ctx.case_id) if fact.id == saved["fact_id"])
    assert fact.page_id == page.id and fact.question_id in {question.id for question in store.questions(ctx.case_id)}


def test_a_page_is_never_guessed(store):
    ctx, page = researcher(store)
    put(store, ctx.case, [*INTERIM, "Revenue 1,000 900\nProfit for the year 100 90"], "interim_results")  # The same words on a second page
    assert "page_id" in call_tool(ctx, "financial", "save_fact", REVENUE)["error"]
    assert "page_id" in call_tool(ctx, "financial", "save_fact", {**REVENUE, "quote": "Revenue 5,555 words that are nowhere"})["error"]
    assert "question_id" in call_tool(ctx, "financial", "save_fact", {**REVENUE, "item": "something_else", "page_id": page.id})["error"]


def test_robots_rules_for_one_path_dont_close_the_whole_site(store):
    page = httpx.Response(200, text="<p>" + "Good words about the company. " * 20 + "</p>", headers={"content-type": "text/html"})
    ctx, _ = web_context(store, {"https://www.example.com/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /private/"), "https://www.example.com/open": page})
    assert "robots" in call_tool(ctx, "business", "fetch_page", {"url": "https://www.example.com/private/a"})["error"]
    opened = call_tool(ctx, "business", "fetch_page", {"url": "https://www.example.com/open"})
    assert "refused" not in str(opened) and "robots" not in str(opened)  # It was read. Only the made-up page has no date


# ------------------------------------------------------------------ cycle 3: figures
def test_the_longer_period_is_used_also_when_it_stands_first():
    turned = HALF.replace("Three months ended 30 June Six months ended 30 June", "Six months ended 30 June Three months ended 30 June")
    for row in ("67,276 60,104 134,651 117,670", "(2,979) (3,941) (5,958) (7,801)", "69,690 67,395 143,659 130,837", "(11,713) (11,351) (26,290) (25,068)", "57,977 56,044 117,369 105,769"):
        cells = row.split(" ")
        turned = turned.replace(row, " ".join([*cells[2:], *cells[:2]]))
    for text in (HALF, turned):
        lines = {(line.item, line.end.year): line.amount for line in statement_figures([("p1", text)])}
        assert lines["net_profit", 2026] == 117369 and lines["operating_profit", 2025] == 117670


def test_a_heading_with_years_is_never_debt():
    top, bottom = SHEET.split("Current liabilities\n")
    top, bottom = top.replace("Notes payable 120,000 130,000\n", ""), bottom.replace("Notes payable 30,000 9,200\n", "")
    lines = statement_figures([("p1", top), ("p2", "Notes 2025 2024\nRMB'Million RMB'Million\nCurrent liabilities\n" + bottom)])
    assert not any(line.item in ("short_term_debt", "long_term_debt") for line in lines) and any(line.item == "total_equity" for line in lines)


@pytest.mark.parametrize("text", ["Interest cover fell from 20.1x to 15.97x.", "Interest cover was 20.1x in 2024 and is 15.97x now.", "Interest cover was 20.1x a year earlier."])
def test_the_ratio_of_another_year_keeps_its_value(text):
    assert true_ratios(text, [ratio("L2", "Interest cover", "15.97")]) == text


def test_a_wrong_value_for_the_ratios_own_year_is_still_corrected():
    assert true_ratios("Interest cover was 13.2x in 2025.", [ratio("L2", "Interest cover", "15.97")]) == "Interest cover was 15.97x in 2025."


# ------------------------------------------------------------------ cycle 4: gaps
def test_a_gap_that_only_mentions_the_annual_report_stays(store):
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    put(store, case, ANNUAL, "annual_report")
    put(store, case, INTERIM, "interim_results")
    for item in ("Covenant levels in the annual report", "The company's own annual and interim report", "2025 annual report", "Good Company audited annual report 2025", "Alibaba 2025 annual report"):
        store.add_gap(case.id, question_id="EQ-5", item=item, reason="not_found", tried=["x"], request="Ask")
    tidy_gaps(make_context(store, case))
    assert [gap.item for gap in store.gaps(case.id)] == ["Covenant levels in the annual report", "Alibaba 2025 annual report"]




# ------------------------------------------------------------------ cycle 5: updates, decisions and files
@pytest.fixture
def done(tmp_path):
    with make_client(tmp_path, Models()) as client:
        alice = register(client, "alice")
        yield client, alice, approved_run(client, alice, intake={"amount": "50000000", "currency": "HKD", "tenor_months": 36})


def test_a_reader_that_fails_doesnt_end_a_quick_update(done, monkeypatch):
    client, alice, case_id = done

    def broken(ctx):
        raise ValueError("1,234")
    monkeypatch.setattr(research, "fill_statements", broken)
    gap_named(owner_store(client, alice), case_id, "The latest news", "COM-1")
    upload(client, alice, case_id, pdf_file("The latest announcement reports a new contract. " * 5))
    assert client.post(f"/api/cases/{case_id}/update", json={}, headers=alice).status_code == 202
    until(client, alice, case_id, "finished")


@pytest.mark.parametrize("details", [{"amount": "-5"}, {"amount": "0"}, {"interest_rate": "-0.01"}, {"interest_rate": "6"}])
def test_impossible_loan_terms_are_refused_everywhere(done, details):
    client, alice, case_id = done
    assert client.post(f"/api/cases/{case_id}/update", json={"details": details}, headers=alice).status_code == 422
    assert client.get(f"/api/cases/{case_id}", headers=alice).json()["intake"]["amount"] == "50000000"
    assert client.post("/api/cases", json={"goal": "lender", "company_name": "Some Firm", "intake": details}, headers=alice).status_code == 422


def test_a_refused_plan_change_saves_nothing(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, goal="equity")
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        case = until(client, alice, case_id, "awaiting_approval")
        reply = client.put(f"/api/cases/{case_id}/plan", json={"price": {"price": "30", "currency": "HKD", "day": case["as_of_date"]}, "fx_rate": "0"}, headers=alice)
        assert reply.status_code == 422 and client.get(f"/api/cases/{case_id}", headers=alice).json()["intake"]["share_price"] is None


def test_a_corrected_file_type_also_corrects_whose_words_they_are(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        sent = upload(client, alice, case_id, pdf_file("Words " * 50), document_type="other")
        document = sent.json() if hasattr(sent, "json") else sent
        assert document["origin"] == "other"
        assert client.patch(f"/api/cases/{case_id}/documents/{document['id']}", json={"document_type": "management_accounts"}, headers=alice).json()["origin"] == "borrower"


def test_a_security_that_was_taken_back_isnt_written_as_none(store):
    case = store.add_case(make_case())
    lines = _lines(case, {"changed": ["collateral"], "no_security": True}, {}, {"LEN-6"})
    assert [line["item"] for line in lines] == ["given_security"]


def test_margins_come_from_the_best_source(store):
    case = listed_case(store)
    store.set_questions(case.id, make_questions("equity"))
    own = put(store, case, ["Revenue 1,000 and profit 300"], "annual_report")
    news = store.add_document(case.id, title="News", kind="web_extract", document_type="news", tier="D", content=b"x", pages=[{"text": "Revenue 900"}], published_on=date(2026, 3, 1))
    for document, item, value, quote in ((news, "revenue", "900", "Revenue 900"), (own, "revenue", "1000", "Revenue 1,000"), (own, "operating_profit", "300", "profit 300")):
        store.add_fact(case.id, question_id="EQ-2", company=case.company.legal_name, scope="group", item=item, value=value, unit="currency", currency="RMB", scale="million", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), page_id=store.pages(case.id, document.id)[0].id, quote=quote, saved_by="financial")
    ctx = make_context(store, case)
    assert _margins(ctx, store.facts(case.id), page_sources(ctx)) == {"operating margin, year to 2025-12-31": "30.0%"}


def test_a_new_price_in_a_quick_update_asks_for_its_exchange_rate(store, monkeypatch):
    case, asked = listed_case(store), []
    store.set_questions(case.id, make_questions("equity"))
    monkeypatch.setattr(research, "fill_exchange_rate", lambda ctx: asked.append(1) or 0)
    ctx = make_context(store, case)
    run_update(ctx, {"changed": ["share_price_currency"], "answers": [], "files": [], "known": []})
    run_update(ctx, {"changed": [], "answers": [], "files": [], "known": []})
    assert asked == [1]


# ------------------------------------------------------------------ cycle 6: private data and sites that are off limits
def test_a_redirect_never_opens_a_site_that_forbids_it(monkeypatch):
    monkeypatch.setattr(net, "resolve", lambda host: ["93.184.216.34"])
    asked = []

    def send(url, host, address, headers):
        asked.append(host)
        return httpx.Response(404) if url.endswith("robots.txt") else httpx.Response(302, headers={"location": "https://hk.finance.yahoo.com/quote/0700.HK"})
    with pytest.raises(net.Blocked, match="automated collection"):
        net.WebReader(send).fetch("https://short.example/x")
    assert set(asked) == {"short.example"}


# ------------------------------------------------------------------ cycle 7: speed
def together(ctx, url, count=3):
    with ThreadPoolExecutor(count) as pool:
        return [job.result() for job in [pool.submit(call_tool, ctx.child(), "business", "fetch_page", {"url": url}) for _ in range(count)]]


def slow_web(reply, asked):
    def send(url, host, address, headers):
        if url.endswith("robots.txt"):
            return httpx.Response(404)
        asked.append(url)
        time.sleep(0.3)
        return reply
    return net.WebReader(send)


@pytest.fixture
def slow(store, monkeypatch):
    monkeypatch.setattr(net, "resolve", lambda host: ["93.184.216.34"])

    def made(reply):
        case, asked = listed_case(store, date.today()), []
        store.set_questions(case.id, make_questions("equity"))
        return make_context(store, case, web=slow_web(reply, asked)), asked
    return made


def test_one_page_that_three_agents_want_is_read_once(slow):
    ctx, asked = slow(httpx.Response(200, text="<p>" + "Good words about the company. " * 20 + "</p>", headers={"content-type": "text/html"}))
    answers = together(ctx, "https://www.example.com/report")
    assert len(asked) == 1 and len({answer["document_id"] for answer in answers}) == 1


def test_a_page_that_fails_is_heard_by_all_and_can_be_tried_later(slow):
    ctx, asked = slow(httpx.Response(404))
    assert all("doesn't exist" in answer["error"] for answer in together(ctx, "https://www.example.com/gone")) and len(asked) == 1
    assert "doesn't exist" in call_tool(ctx, "business", "fetch_page", {"url": "https://www.example.com/gone"})["error"] and len(asked) == 2


def test_a_stop_reaches_an_agent_that_waits_for_a_page(slow):
    ctx, _ = slow(httpx.Response(404))
    with ctx.one_at_a_time("https://www.example.com/a"):
        ctx.stop.set()
        with pytest.raises(Stopped), ThreadPoolExecutor(1) as pool:
            pool.submit(lambda: ctx.child().one_at_a_time("https://www.example.com/a").__enter__()).result(timeout=5)


def test_the_exchange_rate_service_is_told_which_dates_it_may_send(store):
    """Without choose=, the service ignores the dates and sends its newest rates. An older case then found no rate at all."""
    case, asked = listed_case(store), []
    store.set_questions(case.id, make_questions("equity"))
    report = put(store, case, ["Revenue 1,000"], "annual_report")
    store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="group", item="revenue", value="1000", currency="RMB", scale="million", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), page_id=store.pages(case.id, report.id)[0].id, quote="Revenue 1,000", saved_by="test")

    class Service:
        def fetch(self, url):
            asked.append(dict(parse_qsl(urlsplit(url).query)))
            raise net.ServiceError("closed")
    research.fill_exchange_rate(make_context(store, case, web=Service()))
    assert asked[0]["choose"] == "end_of_day" and asked[0]["to"] == "2026-12-29"


def test_a_banks_ordinary_figure_finds_its_question(store):
    case = store.update_case(listed_case(store).id, company_type="bank")
    store.set_questions(case.id, make_questions("equity"))
    put(store, case, [*ANNUAL, "Net cash from operating activities 17,001 (758)"], "annual_report")
    ctx = make_context(store, case)
    ctx.working_on = ["EQ-7", "EQ-2", "EQ-8"]
    saved = call_tool(ctx, "financial", "save_fact", {"item": "operating_cash_flow", "value": "17,001", "currency": "HKD", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "quote": "Net cash from operating activities 17,001 (758)"})
    assert "fact_id" in saved, saved


# ------------------------------------------------------------------ cycle 8: what the real run showed
@pytest.mark.parametrize("host, name, known", [("www.hkbea.com", "The Bank of East Asia, Limited", True), ("www.hkex.com.hk", "Hong Kong Exchanges and Clearing Limited", False), ("www.hkabc.com", "The Bank of East Asia, Limited", False)])
def test_a_site_with_hk_before_the_initials_is_the_companys(host, name, known):
    assert (site_score(host, name) >= 0.6) is known


def test_a_report_from_the_regulators_site_is_not_called_missing(store):
    """A live report said "made without the newest capital ratios" and "without the 2026 interim report". Both had been read from the regulator's own site."""
    case = store.update_case(listed_case(store).id, company_type="bank")
    store.set_questions(case.id, make_questions("equity"))
    keys = lambda: {need.key for need in needs(store, case, {})}  # noqa: E731
    assert {"interim_report", "capital_figures"} <= keys()
    filing = dict(kind="filing", document_type="regulator_record", tier="A", published_on=date(2026, 9, 10))
    store.add_document(case.id, title="Notice", content=b"n", pages=[{"text": "Good Company Limited. Interim Report 2026. CET1 ratio"}], **filing)
    store.add_document(case.id, title="Of another bank", content=b"o", pages=[{"text": "Third Firm. Interim Report 2026 for the six months ended 30 June 2026. CET1 ratio. " * 5}, *[{"text": "More words"}] * 11], **filing)
    assert {"interim_report", "capital_figures"} <= keys()  # A short notice and another bank's report prove nothing
    store.add_document(case.id, title="Interim Report 2026", content=b"i", pages=[{"text": "Good Company Limited Interim Report 2026 for the six months ended 30 June 2026"}, *[{"text": "Common equity tier 1 24.7%"}] * 11], **filing)
    assert not {"interim_report", "capital_figures"} & keys() and "annual_report" in keys()
