"""Faults found on 2 January 2027 by acting as several users: wrong inputs, interrupted runs, other people's cases and odd accounts."""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.agents.intake import run_intake
from app.rules.engine import Evidence, run_rules
from app.rules.figures import Fig
from app.rules.lender import Covenant, test_covenant as check_covenant
from app.schemas import Company, Intake
from app.settings import figure_names
from app.tools.companies import fill_in

from .builders import document, fact
from .conftest import make_case, make_questions, register
from .fakes import FakeEdgar, FakeGleif, make_context
from .scripted import ScriptedModels
from .test_m4_api import make_client, new_case, until

JSON = {"content-type": "application/json"}
CASE = {"goal": "lender", "company_name": "GDS Holdings Limited"}


@pytest.mark.parametrize("path, body", [
    ("register", {"email": "a@example.com", "password": "half an emoji \ud83d and more"}), ("login", {"email": "a@example.com", "password": "half an emoji \ud83d and more"}),
    ("reset", {"code": "\ud83d", "password": "a long test phrase 1"}), ("google", {"credential": "\ud83d"}),
])
def test_half_a_character_is_a_wrong_input_and_not_a_server_fault(client, path, body):
    """A password cut in the middle of an emoji gave HTTP 500."""
    reply = client.post(f"/api/auth/{path}", content=json.dumps(body), headers=JSON)
    assert reply.status_code == 422 and reply.json()["code"] == "invalid_input" and "half an emoji" not in reply.text


@pytest.mark.parametrize("change", [{"as_of_date": "0021-12-31"}, {"as_of_date": "1999-12-31"}, {"intake": {"amount": "5", "currency": "BITCOIN"}}, {"intake": {"amount": "5", "currency": ""}}])
def test_a_case_with_an_impossible_year_or_currency_is_refused(client, change):
    alice = register(client, "alice")
    assert client.post("/api/cases", json={**CASE, **change}, headers=alice).status_code == 422 and client.get("/api/cases", headers=alice).json() == []
    assert client.post("/api/cases", json={**CASE, "as_of_date": "2000-01-01", "intake": {"amount": "5", "currency": "HKD"}}, headers=alice).status_code == 201


def test_a_plan_with_thousands_of_questions_is_refused(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        kept = client.get(f"/api/cases/{case_id}/plan", headers=alice).json()["questions"]
        many = [{**kept[0], "id": f"USER-{number}"} for number in range(31)]
        assert client.put(f"/api/cases/{case_id}/plan", json={"questions": many}, headers=alice).status_code == 422
        assert client.get(f"/api/cases/{case_id}/plan", headers=alice).json()["questions"] == kept


def test_nobody_reaches_another_persons_case_on_any_route(tmp_path):
    """Every route with a case in it, as the app lists them, so a new route is checked too."""
    with make_client(tmp_path) as client:
        alice, bob = register(client, "alice"), register(client, "bob")
        case_id = new_case(client, alice)
        places = [(method, path) for path, methods in client.app.openapi()["paths"].items() if "{case_id}" in path for method in methods]
        assert len(places) > 20
        for method, path in places:
            address = path.replace("{case_id}", case_id).replace("{document_id}", "doc_x").replace("{page_id}", "page_x")
            sent = {"json": {"text": "hi"}} if method in ("post", "put", "patch") else {}
            theirs, nobodys = client.request(method, address, headers=bob, **sent), client.request(method, address, **sent)
            assert theirs.status_code in (404, 415, 422) and "GDS" not in theirs.text, (method, path, theirs.text)
            assert nobodys.status_code == 401, (method, path)
        assert client.get(f"/api/cases/{case_id}", headers=alice).status_code == 200


@pytest.mark.parametrize("kind, value, limit, level", [("max", "-1", "0", "healthy"), ("max", "0", "0", "warning"), ("max", "1", "0", "breached"), ("min", "1", "0", "healthy"), ("min", "-5", "-10", "healthy"), ("min", "-9.5", "-10", "warning"), ("max", "1.5", "2", "healthy"), ("max", "1.9", "2", "warning")])
def test_a_loan_condition_with_a_limit_of_zero_does_not_end_the_run(kind, value, limit, level):
    """"No net debt" is a limit of zero. Dividing by it ended the whole calculation."""
    result = check_covenant(Covenant("L3", "Net debt / EBITDA", kind, ((None, Fig(Decimal(limit))),)), Fig(Decimal(value)), None)
    assert result.level == level


def odd_company(seed: int) -> Evidence:
    """Accounts with zeros, minus signs, missing years, part-years and other year ends."""
    pick, names = random.Random(seed), figure_names()
    goal = pick.choice(["lender", "equity", "startup"])
    case = make_case(goal, company_type=pick.choice(["ordinary", "ordinary", "bank", "insurer"]) if goal != "startup" else "ordinary", intake=Intake(share_price="24.52", share_price_currency="HKD", share_price_date=date(2026, 12, 28)) if goal == "equity" else Intake())
    end = pick.choice([date(2025, 12, 31), date(2026, 3, 31), date(2026, 6, 30)])
    facts = []
    for name in pick.sample(sorted(names), pick.choice([0, 15, 60, len(names)])):
        kind = names[name]["kind"]
        if kind == "text":
            facts.append(fact(name, None, case=case, text_value=pick.choice(["yes", "no", "unknown"]), end=end))
            continue
        for back in range(pick.choice([1, 2, 3])):
            day = date(end.year - back, end.month, end.day)
            facts.append(fact(name, pick.choice(["0", "-1", "0.0001", "999999999999", str(pick.randint(-500, 9000)), str(pick.randint(1, 9000))]), case=case, end=day, start=date(day.year - 1, day.month, day.day) + timedelta(days=1) if kind == "flow" else None))
    return Evidence(case, facts, {"page_A": document()}, make_questions(goal))


def test_no_odd_accounts_end_the_calculation():
    """A zero or a misread figure becomes "Not found" or "Not meaningful", and never a crash or a word such as NaN."""
    for seed in range(250):
        results = run_rules(odd_company(seed))
        said = [*(ratio.display or "" for ratio in results.ratios), *(finding.summary for finding in results.findings), *results.assumptions]
        assert not any(word in text for text in said for word in ("NaN", "Infinity", "E+", "to None")), seed
        assert all(Decimal(ratio.value).is_finite() for ratio in results.ratios if ratio.value is not None), seed


def test_a_name_with_another_companys_stock_code_loses_the_code(store):
    """"Tencent Holdings" with HSBC's code 0005 was accepted, and would have been valued at HSBC's share price."""
    asked = []

    class Market:
        ready = staticmethod(lambda: True)
        closing_price = staticmethod(lambda code, day: asked.append(code) or (_ for _ in ()).throw(AssertionError))
    case = store.add_case(make_case("equity", company=Company(legal_name="Tencent Holdings", stock_code="0005.HK")))
    ctx = make_context(store, case, models=ScriptedModels(), edgar=FakeEdgar(), gleif=FakeGleif(), market=Market())
    run_intake(ctx)
    found = store.get_case(case.id)
    assert found.company.stock_code != "0005.HK" and asked in ([], ["0700.HK"]) and any("0005 belongs to HSBC Holdings plc" in text for text in found.assumptions)


def test_a_cayman_company_is_not_called_a_hong_kong_company():
    register_says = Company(legal_name="Alibaba Group Holding Limited", place_of_registration="Cayman Islands", hong_kong_incorporated=False)
    sec_says = Company(legal_name="Alibaba Group Holding Limited", cik="1577552", place_of_registration="Hong Kong", hong_kong_incorporated=True)
    joined = fill_in(register_says, sec_says)
    assert joined.cik == "1577552" and joined.place_of_registration == "Cayman Islands" and joined.hong_kong_incorporated is False
    assert fill_in(Company(legal_name="A"), sec_says).hong_kong_incorporated is True


def test_last_years_dividend_is_converted_too():
    """Alibaba earns in RMB and pays in US dollars. Last year's dividend wasn't converted, so the report said that the cover "got worse by 88% in one year"."""
    case = make_case("equity", as_of=date(2027, 1, 2), intake=Intake(share_price="81.40", share_price_currency="HKD", share_price_date=date(2026, 12, 31)))
    now, before = date(2026, 3, 31), date(2025, 3, 31)

    def share(item, value, end, currency):
        return fact(item, value, case=case, end=end, unit="per_share").model_copy(update={"currency": currency, "period_start": date(end.year - 1, 4, 1)})
    facts = [*(fact("revenue", value, case=case, end=end, start=date(end.year - 1, 4, 1)) for value, end in (("1023670", now), ("996347", before))), share("earnings_per_share", "5.50", now, "RMB"), share("earnings_per_share", "6.70", before, "RMB"),
             share("dividend_per_share", "0.13125", now, "USD"), share("dividend_per_share", "0.13125", before, "USD"), fact("fx_rate_closing", "1.17695", case=case, end=date(2026, 11, 30), text_value="RMB/HKD")]
    results = run_rules(Evidence(case, facts, {"page_A": document()}, make_questions("equity")))
    cover = next(ratio for ratio in results.ratios if ratio.code == "E4" and ratio.variant == "main")
    assert cover.display == "6.32x" and not any(finding.summary.startswith("E4") for finding in results.findings)  # 7.70x a year ago: 18% less
