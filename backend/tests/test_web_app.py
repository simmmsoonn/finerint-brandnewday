"""What the web app needs beside the run itself: the company lookup, a confirmed company, file removal, progress events, limits and the valuation."""
from __future__ import annotations

import json
import logging
import time
from datetime import date

import pytest

from app.agents.context import Assignment, Progress
from app.agents.intake import run_intake
from app.agents.research import _research
from app.api import companies as lookups
from app.api.reports import level_rules, valuation_view
from app.data.net import ServiceError
from app.rules.equity import describe_valuation
from app.rules.levels import make_ratio
from app.rules.figures import D, Fig
from app.schemas import Company
from app.settings import config
from app.tools import companies
from app.tools.companies import SEC, Found, fits, join, proof, scope_of
from app.tools.services import place_name, sec_place_name

from .conftest import GDS, make_case, make_questions, register
from .fakes import GDS_CIK, GDS_GLEIF, FakeEdgar, FakeGleif, FakeSearch, gds_edgar, make_context, pdf_file
from .scripted import GLEIF, Reply, ScriptedModels, call, edgar
from .test_m4_api import approved_run, make_client, new_case, until, upload
from .test_share_currency import share

APPLE = Company(legal_name="Apple Inc.", lei="LEIA", place_of_registration="California, United States", hong_kong_incorporated=False)


@pytest.fixture(autouse=True)
def a_short_list_of_our_own(monkeypatch):
    monkeypatch.setattr(companies, "own_list", lambda: [{"code": 700, "name": "Tencent Holdings Limited", "lei": "LEIT", "place": "Cayman Islands"}])


def look(client, headers, **asked):
    reply = client.get("/api/companies/lookup", params=asked, headers=headers)
    assert reply.status_code == 200, reply.text
    return reply.json()


# ------------------------------------------------------------------ the lookup
@pytest.mark.parametrize("typed, name, yes", [
    ("GDS", "GDS Holdings Limited", True), ("GDS Holdings Ltd", "GDS Holdings Limited", True), ("CK Hut", "CK HUTCHISON HOLDINGS LIMITED", True), ("Hutchison", "CK Hutchison Holdings Limited", True), ("the link", "Link REIT", True), ("騰訊", "騰訊控股有限公司", True),
    ("Apple Bank", "Apple Inc.", False), ("GD", "Good Day Limited", False), ("Holdings", "GDS Holdings Limited", False), ("Hut", "CK Hutchison Holdings Limited", False)])
def test_typed_words_have_to_fit_the_name(typed, name, yes):
    assert fits(typed, name) is yes


def test_places_have_plain_names():
    assert [place_name(code) for code in ("HK", "KY", "US-DE", "DE", "XX", None)] == ["Hong Kong", "Cayman Islands", "Delaware, United States", "Germany", "XX", None]
    assert [sec_place_name(text) for text in ("DE", "Cayman Islands", "")] == ["Delaware, United States", "Cayman Islands", None]


def test_a_lookup_joins_the_registers_and_proves_the_listing(tmp_path):
    with make_client(tmp_path, gleif=FakeGleif([GDS_GLEIF.model_copy(update={"place_of_registration": "Cayman Islands"}), Company(legal_name="GDS Elec", lei="LEIF", place_of_registration="France", hong_kong_incorporated=False)])) as client:
        alice = register(client, "alice")
        found = look(client, alice, name="gds")
        assert len(found["matches"]) == 1 and found["problem"] is None  # The French company isn't a choice, because GDS Holdings is the exact name and in scope
        match = found["matches"][0]
        assert match["proof"] == "Listed in Hong Kong as 9698. Found in its SEC filing." and match["in_scope"] is True
        company = match["company"]
        assert (company["legal_name"], company["stock_code"], company["cik"], company["lei"], company["place_of_registration"], company["confirmed_by_user"]) == (GDS, "9698.HK", str(GDS_CIK), "LEI1", "Cayman Islands", False)
        assert not client.app.state.jobs.services.search.queries  # Never the paid web search
        assert client.get("/api/companies/lookup", params={"name": "GDS"}).status_code == 401
        for empty in ({}, {"name": " "}, {"stock_code": ""}):
            reply = client.get("/api/companies/lookup", params=empty, headers=alice)
            assert (reply.status_code, reply.json()["code"]) == (422, "invalid_input")


def test_a_stock_code_alone(tmp_path):
    hit = {**gds_edgar().hits[0], "ciks": [f"{GDS_CIK:010d}"], "companies": ["GDS Holdings Ltd"]}
    with make_client(tmp_path, edgar=gds_edgar(hits=[hit]), gleif=FakeGleif()) as client:
        alice = register(client, "alice")
        assert look(client, alice, stock_code="09698")["matches"][0]["proof"] == "Listed in Hong Kong as 9698. Found in its SEC filing."
        ours = look(client, alice, stock_code="0700.HK")["matches"][0]
        assert ours["company"]["legal_name"] == "Tencent Holdings Limited" and ours["proof"] == "Listed in Hong Kong as 0700. From our own list of large Hong Kong companies."
        unknown = look(client, alice, stock_code="1234")  # GDS's own filing names 9698, so it is never offered for another code
        assert unknown["matches"] == [] and "stock code 1234" in unknown["problem"]
        assert "isn't a Hong Kong stock code" in look(client, alice, stock_code="AAPL")["problem"]


def test_out_of_scope_is_only_said_if_it_was_checked():
    apple = Found(APPLE.model_copy(update={"cik": "320193"}), [SEC], exchanges_known=True)
    assert scope_of(apple) is False and proof(apple) == "Not listed in Hong Kong, and registered in California, United States. Found in its SEC filing."
    unknown = Found(GDS_GLEIF.model_copy(update={"place_of_registration": "Cayman Islands"}), [companies.GLEIF])
    assert scope_of(unknown) is None and "We couldn't check whether it's listed" in proof(unknown) and "the Cayman Islands" in proof(unknown)


def test_registers_that_disagree_are_both_shown():
    cayman = Found(Company(legal_name="Example Group", lei="L1", place_of_registration="Cayman Islands"), [companies.GLEIF])
    home = Found(Company(legal_name="Example Group", cik="7", place_of_registration="Hong Kong"), [SEC])
    assert len(join([cayman, home])) == 2
    # Two companies share the words of a name once "Holdings" is left out. The SEC's record joins the one with the whole name.
    small, large = (Found(Company(legal_name=name, lei=name), [companies.GLEIF]) for name in ("Tencent Limited", "Tencent Holdings Limited"))
    joined = join([small, large, Found(Company(legal_name="TENCENT HOLDINGS LTD", cik="9"), [SEC])])
    assert [item.company.cik for item in joined] == [None, "9"]


class Down(FakeGleif):
    calls = 0

    def suggest(self, name):
        Down.calls += 1
        raise ServiceError("api.gleif.org answered with HTTP 503")

    near_home = suggest


def test_a_failed_or_slow_register_is_said_and_not_kept(tmp_path, monkeypatch):
    with make_client(tmp_path, gleif=Down()) as client:
        alice = register(client, "alice")
        found = look(client, alice, name="GDS")
        assert found["matches"] and found["problem"] == "GLEIF didn't answer. Try again in a moment"
        before = Down.calls
        look(client, alice, name="GDS")
        assert Down.calls > before
        monkeypatch.setattr(companies, "SECONDS", 0.2)

        class Slow(FakeGleif):
            def suggest(self, name):
                time.sleep(3)
                return []
        started = time.monotonic()
        late = companies.look_up(make_slow(client, Slow()), "GDS", None, date.today(), seconds=0.4)
        assert time.monotonic() - started < 2 and "GLEIF was too slow to answer" in late.problems and late.found


def make_slow(client, gleif):
    services = client.app.state.jobs.services
    services.gleif = gleif
    return services


def test_answers_are_kept_but_never_another_users_companies(tmp_path, monkeypatch):
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif()) as client:
        alice, bob = register(client, "alice"), register(client, "bob")
        real, calls = lookups.look_up, []
        monkeypatch.setattr(lookups, "look_up", lambda *rest: calls.append(rest[1:3]) or real(*rest))
        secret = {"legal_name": "Quiet Harbour Limited", "stock_code": "8123.HK", "place_of_registration": "Hong Kong", "hong_kong_incorporated": True, "listed_on_hkex": True}
        new_case(client, alice, company_name="Quiet Harbour Limited", company=secret)
        mine = look(client, alice, name="Quiet Har")["matches"]
        assert mine[0]["company"]["stock_code"] == "8123.HK" and mine[0]["proof"] == "Listed in Hong Kong as 8123. Known from your saved cases." and mine[0]["company"]["confirmed_by_user"] is False
        assert look(client, alice, stock_code="8123")["problem"] is None
        assert look(client, bob, name="quiet  har")["matches"] == [] and calls == [("Quiet Har", None), (None, "8123.HK")]


def test_a_searched_name_isnt_written_to_the_access_log(caplog):
    with caplog.at_level(logging.INFO, "uvicorn.access"):
        logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "127.0.0.1", "GET", "/api/companies/lookup?name=Quiet", "1.1", 200)
    assert "Quiet" not in caplog.text and "/api/companies/lookup" in caplog.text


# ------------------------------------------------------------------ a company that the user confirmed
CONFIRMED = {"legal_name": GDS, "stock_code": "9698.HK", "place_of_registration": "Cayman Islands", "listed_on_hkex": True, "scope_evidence": "Listed on HKEX as 9698.HK"}


def test_a_confirmed_company_is_kept_and_needs_no_second_confirmation(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, stock_code=None, company=CONFIRMED)
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        company = until(client, alice, case_id, "awaiting_approval")["company"]
        assert company["confirmed_by_user"] and (company["stock_code"], company["cik"], company["lei"]) == ("9698.HK", str(GDS_CIK), "LEI1")  # Filled in
        assert company["scope_evidence"].count("Files with the SEC") == 1
        assert company["place_of_registration"] == "Cayman Islands"  # The register's "KY" doesn't replace it
        assert client.post(f"/api/cases/{case_id}/plan/approve", headers=alice).status_code == 200
        until(client, alice, case_id, "finished")


def test_another_company_never_replaces_the_confirmed_one(store):
    case = store.add_case(make_case(company=Company(legal_name="Tencent Holdings Limited", lei="LEIT", stock_code="0700.HK", listed_on_hkex=True, confirmed_by_user=True)))
    ctx = make_context(store, case, gleif=FakeGleif([Company(legal_name="Tencent Limited", lei="OTHER", place_of_registration="British Virgin Islands", registration_number="5")]), models=ScriptedModels())
    assert run_intake(ctx) == "awaiting_approval"
    assert ctx.case.company.lei == "LEIT" and ctx.case.company.registration_number is None and ctx.case.company.confirmed_by_user


def test_a_confirmed_company_outside_hong_kong_is_declined_with_its_details(tmp_path):
    local = Company(legal_name="Apple Orchard Limited", lei="LEIO", place_of_registration="Hong Kong", hong_kong_incorporated=True)
    with make_client(tmp_path, edgar=FakeEdgar(companies=[(320193, "Apple Inc.", "AAPL")]), gleif=FakeGleif([local, APPLE])) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, company_name="Apple Inc.", stock_code=None, company=APPLE.model_dump(mode="json"))
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        company = until(client, alice, case_id, "out_of_scope")["company"]  # A Hong Kong company with a similar name doesn't change that
        assert company["legal_name"] == "Apple Inc." and company["place_of_registration"] == "California, United States" and "(Nasdaq)" in company["scope_evidence"]


# ------------------------------------------------------------------ intake when a service fails
class Shaky(FakeEdgar):
    """SEC's full-text search fails the first times, as it did in a live run."""
    failures = 2

    def full_text(self, *rest):
        if self.failures:
            self.failures -= 1
            raise ServiceError("efts.sec.gov answered with HTTP 500")
        return super().full_text(*rest)


def shaky(failures) -> Shaky:
    made = edgar()
    service = Shaky(made.companies, made._filings, made.hits, made.files_by_name)
    service.failures = failures
    return service


@pytest.mark.parametrize("failures", [1, 2, 3])
def test_a_listing_is_found_although_the_search_failed_at_first(store, failures):
    case = store.add_case(make_case(company=Company(legal_name=GDS, stock_code="9698.HK")))
    ctx = make_context(store, case, edgar=shaky(failures), gleif=GLEIF, models=ScriptedModels())
    assert run_intake(ctx) == "awaiting_approval"
    assert ctx.case.company.listed_on_hkex and ctx.case.company.cik == str(GDS_CIK) and not any("couldn't be checked" in text for text in ctx.case.assumptions)


def test_a_poorer_second_answer_doesnt_undo_the_first(store):
    class Twice(ScriptedModels):
        def intake(self, ctx, agent, messages, turn):
            if turn == 0:
                return Reply(calls=[call("find_company", name=GDS, stock_code="9698.HK")])
            if turn == 1:
                ctx.services.edgar.failures = 99
                return Reply(calls=[call("find_company", name=GDS)])
            return super().intake(ctx, agent, messages, turn)
    case = store.add_case(make_case(company=Company(legal_name=GDS, stock_code="9698.HK")))
    ctx = make_context(store, case, edgar=shaky(0), gleif=GLEIF, models=Twice())
    assert run_intake(ctx) == "awaiting_approval" and ctx.case.company.listed_on_hkex


def test_code_looks_the_company_up_if_the_agent_didnt(store):
    class Forgetful(ScriptedModels):
        def intake(self, ctx, agent, messages, turn):
            return Reply(calls=[call("save_plan", questions=[{"id": question.id} for question in make_questions("equity")], assumptions=[])])
    case = store.add_case(make_case(goal="equity", company=Company(legal_name=GDS, stock_code="9698.HK")))
    ctx = make_context(store, case, edgar=edgar(), gleif=GLEIF, models=Forgetful())
    assert run_intake(ctx) == "awaiting_approval" and ctx.case.company.listed_on_hkex and ctx.case.company.lei == "LEI1"


def test_a_company_isnt_refused_because_a_search_failed(store):
    class NoSearch(FakeSearch):
        def search(self, *rest, **more):
            raise ServiceError("Web search answered with HTTP 500")
    case = store.add_case(make_case(company=Company(legal_name=GDS)))
    ctx = make_context(store, case, gleif=GLEIF, search=NoSearch(), models=ScriptedModels())
    assert run_intake(ctx) == "awaiting_approval" and "Add its stock code" in ctx.case.assumptions[-1]


# ------------------------------------------------------------------ progress
def events_of(client, headers, case_id, **more) -> list[dict]:
    with client.stream("GET", f"/api/cases/{case_id}/progress", headers={**headers, **more}) as reply:
        return [json.loads(line[6:]) for line in "".join(reply.iter_text()).splitlines() if line.startswith("data: ")]


def test_every_agent_says_when_it_starts_and_finishes(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice)
        events = events_of(client, alice, case_id)
        marks = [(event["agent"], event["round"], event["event"]) for event in events if event["event"]]
        assert {agent for agent, _, _ in marks} == {"intake", "supervisor", "financial", "legal", "business", "goal", "cross_checker", "calculator", "decision", "writer", "citation_checker"}
        for agent, number, _ in marks:
            assert [mark for who, turn, mark in marks if (who, turn) == (agent, number)] == ["started", "finished"], (agent, number)
        # After a restart nothing is in memory: the stream gives the saved state in the same form, also to a browser with an old number.
        progress, key = client.app.state.jobs.progress, next(iter(client.app.state.jobs.progress._numbers))
        progress._events.clear()
        progress._numbers.clear()
        for header in ({}, {"Last-Event-ID": "50"}):
            state = events_of(client, alice, case_id, **header)
            assert set(state[-1]) == set(events[0]) and state[-1]["stage"] == "finished" and state[-1]["event"] is None and state[-1]["round"] >= 1
        assert key[1] == case_id


@pytest.mark.parametrize("trouble", ["model", "code", "stop"])
def test_a_researcher_finishes_exactly_once(store, trouble):
    models = ScriptedModels(broken=("researcher_legal",) if trouble == "model" else ())
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender", status="open"))
    ctx = make_context(store, case, edgar=edgar(), gleif=GLEIF, models=models)
    mine = [question.id for question in store.questions(case.id)][:2]
    if trouble == "code":
        models.researcher_legal = lambda *rest: 1 / 0
    if trouble == "stop":
        ctx.stop.set()
        with pytest.raises(Exception, match="stopped"):
            _research(ctx, Assignment("legal", mine))
    else:
        _research(ctx, Assignment("legal", mine))
        assert {gap.question_id for gap in store.gaps(case.id)} == set(mine)
    events = ctx.progress.since(ctx.key, 0)
    assert [event["event"] for event in events if event["agent"] == "legal" and event["event"]] == ["started", "finished"]
    assert trouble == "stop" or any("stopped early" in event["message"] for event in events)


# ------------------------------------------------------------------ files and deletion
def test_a_file_can_be_removed_and_sent_again(tmp_path):
    with make_client(tmp_path) as client:
        alice, bob = register(client, "alice"), register(client, "bob")
        case_id = new_case(client, alice)
        base, pdf = f"/api/cases/{case_id}", pdf_file("Net revenue 11,432.3", "Second page")
        first = upload(client, alice, case_id, pdf).json()["id"]
        page = client.get(f"{base}/documents/{first}/first-page", headers=alice).json()
        assert (page["page_count"], page["previous_page_id"]) == (2, None) and client.get(f"{base}/pages/{page['next_page_id']}", headers=alice).json()["previous_page_id"] == page["page"]["id"]
        assert client.delete(f"{base}/documents/{first}", headers=bob).status_code == 404
        assert client.delete(f"{base}/documents/{first}", headers=alice).status_code == 204
        assert client.get(f"{base}/documents", headers=alice).json() == [] and client.get(f"{base}/pages/{page['page']['id']}", headers=alice).status_code == 404
        second = upload(client, alice, case_id, pdf)
        assert second.status_code == 201 and second.json()["id"] != first
        client.post(f"{base}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        assert client.delete(f"{base}/documents/{second.json()['id']}", headers=alice).status_code == 204  # Still before the research
        filing = client.app.state.sessions.owner(alice["Authorization"][7:]).store.add_document(case_id, title="Filing", kind="filing", document_type="annual_report", tier="A", content=b"f", pages=[{"text": "x"}], published_on=date(2026, 1, 1))
        assert client.delete(f"{base}/documents/{filing.id}", headers=alice).json()["code"] == "not_an_upload"


def test_the_search_index_forgets_a_removed_file(store):
    case = store.add_case(make_case())
    add = lambda text: store.add_document(case.id, title="Notes", kind="upload", document_type="other", tier="D", content=text.encode(), pages=[{"text": text}], published_on=date(2026, 1, 5))  # noqa: E731
    old = add("The zebra covenant")
    ctx = make_context(store, case)
    assert ctx.index.search("zebra")
    ctx.close()
    store.delete_document(case.id, old.id)
    add("Another giraffe")
    ctx.index.refresh()
    assert not ctx.index.search("zebra") and ctx.index.search("giraffe")


def test_files_stay_and_cases_go_while_a_run_is_active(tmp_path):
    models = ScriptedModels()
    real, gate = models.intake, {"shut": True}

    def slow(ctx, *rest):
        while gate["shut"] and not ctx.stop.is_set():
            time.sleep(0.02)
        ctx.check_stop()
        return real(ctx, *rest)
    models.intake = slow
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        document = upload(client, alice, case_id, pdf_file("words")).json()["id"]
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        assert client.delete(f"/api/cases/{case_id}/documents/{document}", headers=alice).json()["code"] == "already_running"
        assert client.delete(f"/api/cases/{case_id}", headers=alice).status_code == 204
        assert client.get(f"/api/cases/{case_id}", headers=alice).status_code == 404 and client.get("/api/cases", headers=alice).json() == []


def test_deleting_a_case_doesnt_wait_for_a_slow_model(tmp_path):
    models = ScriptedModels()
    real, busy = models.intake, []

    def deaf(ctx, *rest):
        busy.append(1)
        time.sleep(5)  # A request to a model can't be interrupted
        return real(ctx, *rest)
    models.intake = deaf
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        while not busy:
            time.sleep(0.01)
        started = time.monotonic()
        assert client.delete(f"/api/cases/{case_id}", headers=alice).status_code == 204 and time.monotonic() - started < 4.5
        time.sleep(2.5)  # The run has ended by now, and brought nothing back
        assert client.get("/api/cases", headers=alice).json() == [] and client.app.state.jobs.progress.since((client.app.state.sessions.owner(alice["Authorization"][7:]).user_id, case_id), 0) == [] and not client.app.state.jobs._running


# ------------------------------------------------------------------ limits and the valuation
def test_every_level_has_its_limits():
    ratios = [make_ratio(code, None) for code in config()["levels"]]
    rules = level_rules(ratios)
    assert set(rules) == set(config()["levels"])
    assert (rules["L8"].healthy, rules["L8"].high, rules["L8"].unit) == ("0.60", "1.00", "percent") and rules["M1"].healthy is None
    assert rules["L6"].capped and not rules["K4"].capped and not rules["L3"].capped
    assert rules["K6"].high is None and "return on equity" in rules["K6"].note and level_rules(ratios, "equity")["K6"].high == "-0.03"
    bank = level_rules([make_ratio("K1", Fig(D("0.1366")), level="healthy", notes=("The bank's requirement is 9.5%",))])["K1"]
    assert (bank.healthy, bank.high, bank.requirement) == ("0.02", "0.0", "0.095") and rules["K1"].requirement is None
    data_centre = level_rules([make_ratio("L3", Fig(D("6.15")), sector="long_contract_infrastructure")])["L3"]
    assert (data_centre.healthy, data_centre.sector_healthy, data_centre.sector_high) == ("3.0", "4.0", "7.0") and "Data centres" in data_centre.sector_name


def test_the_valuation_has_everything_the_shares_screen_shows():
    results = share("HKD")
    shown = valuation_view(json.loads(json.dumps(describe_valuation(results.valuation))))
    method = shown.methods[0]
    assert (shown.currency, shown.price, shown.price_date) == ("HKD", "20", "2026-12-29") and shown.price_fact_ids and not shown.price_given_by_user
    assert shown.leading_method == method.name == "Discounted cash flow" and D(method.bear) < D(method.base) < D(method.bull) and shown.value == method.value == results.ratio("VALUE", variant="Discounted cash flow").value
    assert D(shown.above_price) == (D(shown.value) / 20 - 1).quantize(D("0.0001")) and shown.meets_required and shown.methods_needed == 2
    dcf = shown.dcf
    assert D(dcf.value_at_higher_rate) < D(method.base) < D(dcf.value_at_lower_rate) and D(dcf.higher_rate) - D(dcf.discount_rate) == D("0.01") and D(dcf.value_without_growth) < D(method.base)
    assert valuation_view(None) is None
    missing = valuation_view(describe_valuation(share("RMB").valuation))
    assert missing.value is None and missing.dcf is None and missing.missing


def test_the_report_returns_limits_and_no_valuation_for_a_lender(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        data = client.get(f"/api/cases/{approved_run(client, alice)}/report", headers=alice).json()
        assert data["levels"]["L3"]["healthy"] == "3.0" and data["valuation"] is None and data["edited"] is False


def test_an_equity_report_returns_its_valuation(tmp_path):
    with make_client(tmp_path, ScriptedModels(verdicts=("hold",) * 3)) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice, goal="equity", intake={"share_price": "30", "share_price_currency": "HKD", "share_price_date": "2026-01-02", "cost_of_equity": "0.10", "fx_to_reporting_currency": "0.9",
                                                                     "targets": {"bull": {"price": "45", "probability": "0.25"}, "base": {"price": "36", "probability": "0.5"}, "bear": {"price": "24", "probability": "0.25"}}})
        shown = client.get(f"/api/cases/{case_id}/report", headers=alice).json()["valuation"]
        assert (shown["price"], shown["price_given_by_user"], shown["leading_method"], shown["value"]) == ("30", True, "User target prices", "35.25") and shown["methods"][0]["bear"] == "24"
        # A new run clears the ratios, and the old valuation with them.
        store = client.app.state.sessions.owner(alice["Authorization"][7:]).store
        store.reset_for_new_run(case_id)
        assert client.get(f"/api/cases/{case_id}/report", headers=alice).json()["valuation"] is None


def test_every_row_of_our_own_list_can_be_used():
    from app.agents.scope import hkex_code
    from app.settings import CONFIG, load_yaml
    rows = load_yaml(CONFIG / "hk_listed.yaml")["companies"]
    assert 20 <= len(rows) <= 60 and len({row["code"] for row in rows}) == len({row["lei"] for row in rows}) == len(rows)
    for row in rows:
        assert hkex_code(str(row["code"])) and len(row["lei"]) == 20 and row["place"] and (row["filed"] <= date.today() if row.get("seen_in") else row["seen_at"] and row["checked"] <= date.today())
        assert scope_of(companies._own(row)) and "our own list" in proof(companies._own(row))


def test_the_agent_log_survives_a_restart(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice)

        def log() -> list[dict]:
            return [json.loads(line[6:]) for line in client.get(f"/api/cases/{case_id}/progress", headers=alice).text.splitlines() if line.startswith("data: ")]

        before = log()
        client.app.state.jobs.progress = Progress()  # What a restart does
        assert len(before) > 10 and log() == before and before[-1]["message"] == "The report is ready"
        raw = b"".join(path.read_bytes() for path in (tmp_path / "var").rglob("*") if path.is_file())
        assert b"The report is ready" not in raw and b"researcher started" not in raw  # Saved, but encrypted


@pytest.mark.parametrize("text, code", [
    ("BYD Company Limited listed on the Hong Kong Stock Exchange in 1995", None), ("ANTA Sports was listed on the Hong Kong Stock Exchange in July 2007, stock code 2020", "2020.HK"),
    ("AAC Technologies, Hong Kong stock code 2018", "2018.HK"), ("Country Garden (SEHK: 2007)", "2007.HK")])
def test_a_year_is_never_read_as_a_stock_code(text, code):
    """Seen live: BYD got the code 1995.HK, from the year of its listing."""
    assert companies.listing_in(text, " ".join(text.split()[:2]).strip(","), None) == code
