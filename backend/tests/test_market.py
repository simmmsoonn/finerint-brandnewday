"""The automatic share price: Yahoo Finance first, then Marketstack, then the price that a person types."""
import logging
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from app.agents.crucial import fetch_price
from app.agents.selecting import price_lines
from app.data.net import Blocked, WebReader
from app.rules.prices import MARKETSTACK, YAHOO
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
    assert (quote.price, quote.currency, quote.day, quote.source) == ("350.6", "HKD", date(2026, 12, 31), MARKETSTACK)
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
    assert (intake.share_price, intake.share_price_date, intake.share_price_source) == ("350.6", date(2026, 12, 28), MARKETSTACK)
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
        assert made == {"available": True, "price": "350.6", "currency": "HKD", "day": "2026-12-31", "source": MARKETSTACK, "reason": None}
        assert client.get("/api/companies/price?stock_code=NVDA", headers=alice).json()["available"] is False
        assert client.get("/api/companies/price?stock_code=0700").status_code == 401


def test_the_price_of_the_first_company_goes_with_it(tmp_path):
    from .test_m4_api import until
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, goal="equity", intake={"share_price": "350.6", "share_price_currency": "HKD", "share_price_date": "2026-01-02", "share_price_source": MARKETSTACK})
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        client.put(f"/api/cases/{case_id}/plan", json={"company": {"legal_name": "Another Firm Limited", "stock_code": "0888.HK"}}, headers=alice)
        assert client.get(f"/api/cases/{case_id}", headers=alice).json()["intake"]["share_price"] is None


HK = timezone(timedelta(hours=8))
at = lambda *when: int(datetime(*when, tzinfo=HK).timestamp())  # noqa: E731


def yahoo_says(symbol="0700.HK", currency="HKD", price=350.6, when=(2026, 12, 31, 12, 8), rows=(((2026, 12, 29), 348.20001220703125, 9), ((2026, 12, 30), 352.79998779296875, 9), ((2026, 12, 31), 349.0, 0)), splits=()):
    """The shape of a real answer. Its row for the half day of 31 December 2026 had no trades and a wrong price."""
    result = {"meta": {"symbol": symbol, "currency": currency, "regularMarketPrice": price, "regularMarketTime": at(*when), "priceHint": 3}, "timestamp": [at(*day, 9, 30) for day, _, _ in rows],
              "indicators": {"quote": [{"close": [close for _, close, _ in rows], "volume": [volume for _, _, volume in rows]}]}, "events": {"splits": {str(at(*day)): {"date": at(*day), "numerator": 5, "denominator": 1} for day in splits}}}
    return httpx.Response(200, json={"chart": {"result": [result], "error": None}})


def both(yahoo, marketstack=None, asked=None, key="secret-key-123"):
    def answer(request):
        if asked is not None:
            asked.append(request)
        return yahoo if request.url.host == "query1.finance.yahoo.com" else marketstack or httpx.Response(500)
    return MarketData(httpx.Client(transport=httpx.MockTransport(answer)), key, yahoo=True)


def test_yahoo_gives_the_newest_price_and_learns_only_the_code():
    asked = []
    quote = both(yahoo_says(), asked=asked, key="").closing_price("0700.HK", date(2027, 1, 1))
    assert (quote.price, quote.currency, quote.day, quote.source) == ("350.6", "HKD", date(2026, 12, 31), YAHOO)
    assert len(asked) == 1 and asked[0].url.path == "/v8/finance/chart/0700.HK" and set(asked[0].url.params) == {"period1", "period2", "interval", "events"} and "secret" not in str(asked[0].url)
    assert both(yahoo_says("80700.HK", "CNY", 296.0)).closing_price("80700.HK", date(2027, 1, 1)).currency == "RMB"


def test_an_older_date_gets_the_closing_price_of_that_time():
    assert [(quote.price, quote.day) for day in (30, 29) for quote in [both(yahoo_says()).closing_price("0700.HK", date(2026, 12, day))]] == [("352.8", date(2026, 12, 30)), ("348.2", date(2026, 12, 29))]
    quote = both(yahoo_says(when=(2027, 1, 4, 10, 0))).closing_price("0700.HK", date(2027, 1, 1))
    assert (quote.price, quote.day) == ("352.8", date(2026, 12, 30))  # Never the row without trades, and never a later day


STACK = httpx.Response(200, json={"data": [ROWS[1]]})


@pytest.mark.parametrize("yahoo, as_of", [(httpx.Response(429, text="Too Many Requests"), date(2027, 1, 1)), (httpx.Response(404, json={"chart": {"result": None, "error": {"code": "Not Found"}}}), date(2027, 1, 1)), (httpx.Response(200, text="<html>"), date(2027, 1, 1)), (httpx.Response(200, json={"chart": {"result": [{}]}}), date(2027, 1, 1)), (httpx.Response(200, json={"chart": None}), date(2027, 1, 1)),
                                          (yahoo_says("7000.HK"), date(2027, 1, 1)), (yahoo_says(price=-1), date(2027, 1, 1)), (yahoo_says(when=(2027, 3, 1, 12, 0), splits=[(2027, 2, 1)]), date(2027, 1, 1))])
def test_the_backup_is_asked_if_yahoo_has_no_good_answer(yahoo, as_of):
    """The last case: after a share split Yahoo shows other prices for the days before it."""
    quote = both(yahoo, STACK).closing_price("0700.HK", as_of)
    assert (quote.price, quote.source) == ("352.8", MARKETSTACK)
    with pytest.raises(NoPrice):
        both(yahoo, key="").closing_price("0700.HK", as_of)


def test_yahoo_rests_after_too_many_requests():
    asked = []
    market = both(httpx.Response(429), STACK, asked)
    market.closing_price("0700.HK", date(2027, 1, 1))
    with pytest.raises(NoPrice):  # The backup's answer is of another share
        market.closing_price("0005.HK", date(2027, 1, 1))
    assert [request.url.host for request in asked] == ["query1.finance.yahoo.com", "api.marketstack.com", "api.marketstack.com"]


def test_the_report_says_that_the_price_is_from_yahoo(store):
    case = listed_case(store, intake=Intake())
    fetch_price(make_context(store, case, market=both(yahoo_says("0999.HK", when=(2026, 12, 28, 16, 8)))))
    assert store.get_case(case.id).intake.share_price_source == YAHOO
    lines = " ".join(price_lines(store.get_case(case.id), [], {}))
    assert "fetched automatically from Yahoo Finance" in lines and "entered by the user" not in lines


def test_agents_still_cant_open_price_websites():
    with pytest.raises(Blocked):
        WebReader().fetch("https://query1.finance.yahoo.com/v8/finance/chart/0700.HK")
