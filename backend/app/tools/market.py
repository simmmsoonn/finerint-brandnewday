"""The share price of a Hong Kong company, so nobody has to type it.

Yahoo Finance is asked first, at the one address in settings.yaml and never on its web pages. The project owner decided this on 1 January 2027, although
Yahoo's terms forbid automated collection (W11), so agents still can't open Yahoo. Yahoo promises nothing about this address. If it stops working,
Marketstack is asked, which needs a key and allows it. If both fail, the person types the price. Only the stock code and the dates are sent.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from ..data.net import tls
from ..rules.prices import MARKETSTACK, YAHOO
from ..settings import config, secrets

_HONG_KONG = timezone(timedelta(hours=8))


class NoPrice(Exception):
    """Why there is no price, in words for the person. Never the service's own text, which could repeat the key."""


@dataclass(frozen=True)
class Quote:
    price: str  # Exact decimal text
    currency: str
    day: date
    source: str


class MarketData:
    """Keeps each answer for a while, so looking twice at one company costs one request."""
    yahoo = True  # Tests turn it off, so they never ask the real service

    def __init__(self, client: httpx.Client | None = None, key: str | None = None, yahoo: bool | None = None):
        self._client, self._key = client, key
        if yahoo is not None:
            self.yahoo = yahoo
        self._kept: dict[tuple[str, date], tuple[float, Quote | NoPrice]] = {}
        self._resting: dict[str, float] = {}  # Service -> until when it isn't asked, because it said "too many requests"
        self._lock = threading.Lock()

    def _asks_yahoo(self) -> bool:
        return self.yahoo and bool(config()["market_data"]["yahoo_url"])

    def _backup_key(self) -> str:
        return self._key if self._key is not None else secrets().market_data_key

    def ready(self) -> bool:
        return self._asks_yahoo() or bool(self._backup_key())

    def closing_price(self, stock_code: str, as_of: date) -> Quote:
        """The last price on or before this date: a closing price, or the price so far if shares are being traded now. stock_code: such as 0700.HK."""
        if not self.ready():
            raise NoPrice("No price service is set up")
        number = stock_code.upper().removesuffix(".HK").lstrip("0").zfill(4)
        if not number.isdigit() or not int(number):
            raise NoPrice("This isn't a Hong Kong stock code")
        with self._lock:  # One at a time: two tabs for one company cost one request
            kept = self._kept.get((number, as_of))
            if kept and kept[0] > time.monotonic():
                answer = kept[1]
            else:
                answer = self._yahoo(number, as_of) if self._asks_yahoo() else NoPrice("No price service is set up")
                if isinstance(answer, NoPrice) and self._backup_key():
                    answer = self._marketstack(number, as_of)
                rule = config()["market_data"]
                self._kept = {old: entry for old, entry in self._kept.items() if entry[0] > time.monotonic()}
                self._kept[number, as_of] = (time.monotonic() + (rule["keep_seconds"] if isinstance(answer, Quote) and answer.day < _today() else rule["keep_new_seconds"]), answer)
        if isinstance(answer, NoPrice):
            raise answer
        return answer

    def _get(self, name: str, url: str, asked: dict[str, str]) -> Any:
        """The answer of one service, or NoPrice."""
        rule = config()["market_data"]
        if time.monotonic() < self._resting.get(name, 0):
            return NoPrice("The price service has no requests left for now")
        try:
            client = self._client or httpx.Client(verify=tls(), timeout=httpx.Timeout(rule["timeout_seconds"]), trust_env=False)
            try:
                reply = client.get(url, params=asked, headers={"User-Agent": rule["user_agent"]})
            finally:
                if client is not self._client:
                    client.close()
            body = reply.json() if reply.status_code != 429 else {}
        except (httpx.HTTPError, ValueError):
            return NoPrice("The price service didn't answer")
        if reply.status_code == 429 or (isinstance(body, dict) and isinstance(body.get("error"), dict) and "limit" in str(body["error"].get("code", ""))):
            self._resting[name] = time.monotonic() + rule["rest_seconds"]
            return NoPrice("The price service has no requests left for now")
        if reply.status_code in (401, 403):
            return NoPrice("The price service refused us")
        if reply.status_code != 200 or not isinstance(body, dict):
            return NoPrice("The price service doesn't have this share")
        return body

    def _yahoo(self, number: str, as_of: date) -> Quote | NoPrice:
        rule = config()["market_data"]
        start = datetime(as_of.year, as_of.month, as_of.day, tzinfo=_HONG_KONG) - timedelta(days=rule["look_back_days"])
        # Up to now, also for an old date, because a later share split changes the older prices
        body = self._get("yahoo", f"{rule['yahoo_url']}{number}.HK", {"period1": str(int(start.timestamp())), "period2": str(int(time.time())), "interval": "1d", "events": "split"})
        if isinstance(body, NoPrice):
            return body
        try:
            return _read_yahoo(body["chart"]["result"][0], number, as_of) or NoPrice("The price service doesn't have this share")
        except (KeyError, IndexError, TypeError, ValueError, AttributeError, OverflowError, OSError, InvalidOperation):
            return NoPrice("The price service doesn't have this share")

    def _marketstack(self, number: str, as_of: date) -> Quote | NoPrice:
        rule = config()["market_data"]
        asked = {"access_key": self._backup_key(), "symbols": f"{number}.{rule['suffix']}", "date_from": str(as_of - timedelta(days=rule["look_back_days"])), "date_to": str(as_of), "sort": "DESC", "limit": "10"}
        body = self._get("marketstack", rule["url"], asked)
        if isinstance(body, NoPrice):
            return body
        found = [quote for row in body.get("data") or [] if (quote := _read(row, number, as_of))]
        return max(found, key=lambda quote: quote.day) if found else NoPrice("The price service doesn't have this share")


def _today() -> date:
    return datetime.now(_HONG_KONG).date()


def _read_yahoo(result: dict[str, Any], number: str, as_of: date) -> Quote | None:
    """The newest price if it isn't from after the date, otherwise the closing price of the last traded day before it.

    Yahoo's list of days has a row without trades for a half day, such as 31 December 2026: 173.30 for NetEase, and the real closing price was 173.90. Those rows are left out.
    """
    meta = result["meta"]
    if meta["symbol"] != f"{number}.HK":
        return None
    places = min(max(int(meta.get("priceHint", 3)), 0), 6)
    day_of = lambda moment: datetime.fromtimestamp(moment, _HONG_KONG).date()  # noqa: E731
    latest, day = meta.get("regularMarketPrice"), day_of(meta["regularMarketTime"])
    if latest is None or day > as_of:
        rows = result["indicators"]["quote"][0]
        traded = [(day_of(moment), close) for moment, close, volume in zip(result.get("timestamp") or [], rows.get("close") or [], rows.get("volume") or []) if close and volume and day_of(moment) <= as_of]
        if not traded:
            return None
        day, latest = max(traded)
        if any(day_of(split["date"]) > day for split in ((result.get("events") or {}).get("splits") or {}).values()):
            return None  # Yahoo has changed the prices from before a split, so this isn't what a share cost on that day
    price = round(Decimal(str(latest)), places)  # 344.6000061035156 is 344.6
    if not price.is_finite() or price <= 0:
        return None
    return Quote(format(price.normalize(), "f"), _currency(meta.get("currency"), number), day, YAHOO)


def _currency(given: Any, number: str) -> str:
    usual = "RMB" if len(number) == 5 and number.startswith("8") else "HKD"  # A counter from 80000 to 89999 is traded in renminbi
    named = str(given or "").upper()
    return {"CNY": "RMB", "CNH": "RMB"}.get(named, named) or usual


def _read(row: Any, number: str, as_of: date) -> Quote | None:
    """One day of Marketstack, if it is this share, was really traded, and isn't from after the date.

    The service can have a row for the newest day before that day's figures arrive: no trades, and one number four times. On 31 December 2026 it gave 349.00 for
    Tencent in this way, and the real closing price was 350.60.
    """
    try:
        code = str(row["symbol"]).split(".")[0].lstrip("0").zfill(4)
        price, day = Decimal(str(row["close"])), date.fromisoformat(str(row["date"])[:10])
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return None
    if row.get("volume") is not None and not row["volume"]:
        return None
    if code != number or not price.is_finite() or price <= 0 or day > as_of:
        return None
    return Quote(format(price.normalize(), "f"), _currency(row.get("price_currency"), number), day, MARKETSTACK)
