"""The automatic share price: from a data service that allows it, with the typed price as the backup."""
import logging
from datetime import date

import httpx
import pytest

from app.agents.crucial import fetch_price
from app.agents.selecting import price_lines
from app.data.net import Blocked, WebReader
from app.rules.prices import AUTOMATIC
from app.schemas import Intake
from app.tools.market import MarketData, NoPrice

from .conftest import register
from .fakes import make_context
from .test_fix_list import listed_case
from .test_m4_api import make_client, new_case

ROWS = [{"symbol": "0700.HK", "exchange": "XHKG", "close": 350.6, "date": "2026-12-31T00:00:00+0000", "price_currency": "HKD"}, {"symbol": "0700.HK", "close": 352.8, "date": "2026-12-30T00:00:00+0000"}]


def service(reply, asked=None, key="secret-key-123"):
    def answer(request):
        if asked is not None:
            asked.append(dict(request.url.params))
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)
    return MarketData(httpx.Client(transport=httpx.MockTransport(answer)), key)


def test_the_last_closing_price_with_its_date():
    asked = []
    market = service({"data": ROWS}, asked)
    quote = market.closing_price("0700.HK", date(2027, 1, 1))
    assert (quote.price, quote.currency, quote.day, quote.source) == ("350.6", "HKD", date(2026, 12, 31), AUTOMATIC)
    assert asked[0]["symbols"] == "0700.HK" and asked[0]["date_to"] == "2027-01-01"
    market.closing_price("700.HK", date(2027, 1, 1))
    assert len(asked) == 1  # Kept, because the free plan has 100 requests a month
    assert set(asked[0]) == {"access_key", "symbols", "date_from", "date_to", "sort", "limit"}  # Nothing about the case or the person


@pytest.mark.parametrize("data, as_of", [([{**ROWS[0], "date": "2027-01-04T00:00:00+0000"}], date(2027, 1, 1)), ([{**ROWS[0], "symbol": "7000.HK"}], date(2027, 1, 1)), ([{**ROWS[0], "close": 0}], date(2027, 1, 1)), ([{**ROWS[0], "close": None}], date(2027, 1, 1)), ([], date(2027, 1, 1)), ([{}], date(2027, 1, 1))])
def test_a_later_another_or_an_empty_price_is_never_used(data, as_of):
    with pytest.raises(NoPrice):
        service({"data": data}).closing_price("0700.HK", as_of)


def test_a_day_without_trading_isnt_a_closing_price():
    """A real answer of the service: its row for the newest day came before that day's figures."""
    empty = {"symbol": "0700.HK", "open": 349.0, "high": 349.0, "low": 349.0, "close": 349.0, "volume": 0.0, "date": "2026-12-31T00:00:00+0000", "price_currency": "HKD"}
    real = {"symbol": "0700.HK", "close": 352.8, "volume": 17828244.0, "date": "2026-12-30T00:00:00+0000", "price_currency": "HKD"}
    quote = service({"data": [empty, real]}).closing_price("0700.HK", date(2027, 1, 1))
    assert (quote.price, quote.day) == ("352.8", date(2026, 12, 30))
    with pytest.raises(NoPrice):
        service({"data": [empty]}).closing_price("0700.HK", date(2027, 1, 1))


@pytest.mark.parametrize("reply", [httpx.Response(401, json={"error": {"code": "invalid_access_key", "message": "secret-key-123 is wrong"}}), httpx.Response(429, json={"error": {"code": "rate_limit_reached"}}), httpx.Response(500, text="secret-key-123"), httpx.Response(200, text="<html>"), httpx.Response(200, json=[1])])
def test_a_failure_gives_plain_words_and_never_the_key(reply, caplog):
    caplog.set_level(logging.INFO, logger="finerint")
    with pytest.raises(NoPrice) as problem:
        service(reply).closing_price("0700.HK", date(2027, 1, 1))
    assert "secret" not in str(problem.value) + caplog.text


def test_the_plan_gets_the_price_and_the_report_says_where_it_is_from(store):
    case = listed_case(store, intake=Intake())
    ctx = make_context(store, case, market=service({"data": [{**row, "symbol": "0999.HK", "date": row["date"].replace("-31T", "-28T").replace("-30T", "-24T")} for row in ROWS]}))
    fetch_price(ctx)
    intake = store.get_case(case.id).intake
    assert (intake.share_price, intake.share_price_date, intake.share_price_source) == ("350.6", date(2026, 12, 28), AUTOMATIC)
    lines = " ".join(price_lines(store.get_case(case.id), [], {}))
    assert "fetched automatically from the market data service Marketstack" in lines and "entered by the user" not in lines
    store.update_case(case.id, intake=Intake(share_price="12", share_price_currency="HKD", share_price_date=date(2026, 12, 29), share_price_source="Yahoo Finance"))
    fetch_price(ctx)
    assert store.get_case(case.id).intake.share_price == "12"  # The person's own price always stays
    assert "entered by the user from Yahoo Finance" in " ".join(price_lines(store.get_case(case.id), [], {}))


def test_without_a_key_nothing_is_asked_and_the_boxes_stay(tmp_path, monkeypatch):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        services = client.app.state.jobs.services
        services.market = service({"data": ROWS}, asked := [], key="")
        assert client.get("/api/companies/price?stock_code=0700", headers=alice).json()["available"] is False and not asked
        services.market = service({"data": ROWS})
        made = client.get("/api/companies/price?stock_code=0700&as_of=2027-01-01", headers=alice).json()
        assert made == {"available": True, "price": "350.6", "currency": "HKD", "day": "2026-12-31", "source": AUTOMATIC, "reason": None}
        assert client.get("/api/companies/price?stock_code=NVDA", headers=alice).json()["available"] is False
        assert client.get("/api/companies/price?stock_code=0700").status_code == 401


def test_the_price_of_the_first_company_goes_with_it(tmp_path):
    from .test_m4_api import until
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, goal="equity", intake={"share_price": "350.6", "share_price_currency": "HKD", "share_price_date": "2026-01-02", "share_price_source": AUTOMATIC})
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        client.put(f"/api/cases/{case_id}/plan", json={"company": {"legal_name": "Another Firm Limited", "stock_code": "0888.HK"}}, headers=alice)
        assert client.get(f"/api/cases/{case_id}", headers=alice).json()["intake"]["share_price"] is None


def test_price_websites_stay_closed():
    with pytest.raises(Blocked):
        WebReader().fetch("https://query1.finance.yahoo.com/v8/finance/chart/0700.HK")
