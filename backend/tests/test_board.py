"""The market bar: real closing prices of the ten largest shares, and never more requests than it may use."""
import json
import time
from datetime import UTC, date, datetime, timedelta

import httpx

from app.settings import config
from app.tools.board import Board, newest_close
from app.tools.market import MarketData

from .conftest import register
from .test_m4_api import make_client

DAYS = [("2026-12-31", 349.0, 0.0), ("2026-12-30", 352.8, 1e6), ("2026-12-29", 348.2, 1e6), ("2026-12-28", 351.8, 1e6), ("2026-12-23", 360.6, 1e6)]
NEW_YEAR = datetime(2027, 1, 1, 14, tzinfo=UTC)
TEN = len(config()["market_board"]["shares"])


class Clock:
    def __init__(self, now=NEW_YEAR):
        self.now = now

    def __call__(self):
        return self.now


def service(asked, days=None, left=None):
    def answer(request):
        symbol = request.url.params["symbols"]
        asked.append(symbol)
        rows = [{"symbol": symbol, "close": close, "volume": volume, "date": f"{day}T00:00:00+0000", "price_currency": "HKD"} for day, close, volume in (days or DAYS)]
        return httpx.Response(200, json={"data": rows}, headers={"x-quota-limit": "100", "x-quota-remaining": str(left if left is not None else 100 - len(asked))})
    return MarketData(httpx.Client(transport=httpx.MockTransport(answer)), "key")


def settled(board):
    for _ in range(200):
        if not board._busy:
            return board.view()
        time.sleep(0.01)
    raise AssertionError("still busy")


def test_the_ten_largest_with_their_real_last_close(tmp_path):
    asked, board = [], None
    board = Board(service(asked), tmp_path, Clock())
    assert board.view()["updating"]  # The page never waits for it
    made = settled(board)
    assert [share["code"] for share in made["shares"]] == ["0700", "0005", "9988", "0939", "1299", "1398", "0941", "1810", "0388", "3988"]
    top = made["shares"][0]
    assert (top["price"], top["day"], top["change"]) == ("352.80", date(2026, 12, 30), 1.32)  # The empty row of 31 December isn't a price
    assert top["history"] == [360.6, 351.8, 348.2, 352.8] and made["day"] == date(2026, 12, 30) and len(asked) == TEN


def test_a_change_over_two_days_isnt_shown_as_one(tmp_path):
    board = Board(service([], [("2026-12-28", 351.8, 1.0), ("2026-12-23", 360.6, 1.0)]), tmp_path, Clock())
    board.view()
    assert settled(board)["shares"][0]["change"] is None  # 24 December was a trading day


def test_a_restart_asks_nothing_and_a_look_for_a_new_day_costs_one(tmp_path):
    asked, clock = [], Clock()
    board = Board(service(asked), tmp_path, clock)
    board.view()
    settled(board)
    again = Board(service(asked), tmp_path, clock)
    assert len(again.view()["shares"]) == TEN and not again._busy and len(asked) == TEN
    clock.now += timedelta(hours=13)
    again.view()
    settled(again)
    assert len(asked) == TEN + 1  # Still 30 December
    newer = Board(service(asked, [("2027-01-04", 360.0, 1.0), *DAYS]), tmp_path, Clock(datetime(2027, 1, 4, 12, tzinfo=UTC)))
    newer.view()
    assert settled(newer)["day"] == date(2027, 1, 4) and len(asked) == 2 * TEN + 1


def test_the_bar_never_uses_up_the_month(tmp_path):
    asked, clock = [], Clock(datetime(2027, 1, 4, 12, tzinfo=UTC))
    for number in range(40):  # Somebody opens the page on every day, and each has a new close
        day = (clock.now + timedelta(hours=8)).date()
        board = Board(service(asked, [(str(day), 350.0 + number, 1.0), *DAYS]), tmp_path, clock)
        board.view()
        settled(board)
        clock.now += timedelta(days=1)
        if clock.now.month > 1:
            break
    assert 30 <= len(asked) <= 65
    few = []
    poor = Board(service(few, left=15), tmp_path / "poor", Clock())
    poor.view()
    settled(poor)
    assert len(few) == 1  # Fifteen are left, and they are for the cases


def test_todays_close_is_expected_from_the_evening():
    assert newest_close(datetime(2027, 1, 4, 6, tzinfo=UTC)) == date(2026, 12, 31) and newest_close(datetime(2027, 1, 4, 12, tzinfo=UTC)) == date(2027, 1, 4)


def test_without_a_key_or_an_answer_there_is_no_bar(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        assert client.get("/api/market", headers=alice).json() == {"shares": [], "day": None, "updating": False} and client.get("/api/market").status_code == 401
    broken = Board(MarketData(httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500))), "key"), tmp_path, Clock())
    broken.view()
    assert settled(broken)["shares"] == []
    (tmp_path / "market-bar.json").write_text("{broken")
    assert Board(MarketData(key=""), tmp_path, Clock()).view()["shares"] == []
    assert json.dumps(config()["market_board"]["shares"][0]) == '{"code": "0700", "name": "Tencent", "sector": "technology"}'
