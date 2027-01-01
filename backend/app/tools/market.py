"""The closing price of a Hong Kong share, from a market data service that allows it (W11, "Later").

The app never collects prices from websites: the terms of Yahoo Finance and StockAnalysis forbid it. Marketstack is a data service with an official
connection. Its free plan has closing prices of the Hong Kong exchange for non-commercial use, 100 requests a month. Without a key, or if it fails,
the person types the price, as before. Only the stock code and the dates are sent.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from ..data.net import tls
from ..rules.prices import AUTOMATIC
from ..settings import config, secrets


class NoPrice(Exception):
    """Why there is no price, in words for the person. Never the service's own text, which could repeat the key."""


@dataclass(frozen=True)
class Quote:
    price: str  # Exact decimal text
    currency: str
    day: date
    source: str = AUTOMATIC


class MarketData:
    """Keeps each answer for some hours, so looking twice at one company costs one request."""

    def __init__(self, client: httpx.Client | None = None, key: str | None = None):
        self._client, self._key = client, key
        self._kept: dict[tuple[str, date], tuple[float, Quote | NoPrice]] = {}
        self._resting_until = 0.0
        self._lock = threading.Lock()
        self.quota: tuple[int, int] | None = None  # (requests in a month, left), after the first answer

    def ready(self) -> bool:
        return bool(self._key if self._key is not None else secrets().market_data_key)

    def closing_price(self, stock_code: str, as_of: date) -> Quote:
        """The last closing price on or before this date. stock_code: such as 0700.HK. A price from after the date is never given."""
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
                answer = self._ask(number, as_of)
                rule = config()["market_data"]
                self._kept = {old: entry for old, entry in self._kept.items() if entry[0] > time.monotonic()}
                self._kept[number, as_of] = (time.monotonic() + (rule["keep_seconds"] if isinstance(answer, Quote) else rule["keep_failures_seconds"]), answer)
        if isinstance(answer, NoPrice):
            raise answer
        return answer

    def _ask(self, number: str, as_of: date) -> Quote | NoPrice:
        found = self.days(number, as_of, config()["market_data"]["look_back_days"])
        return found if isinstance(found, NoPrice) else found[-1]

    def days(self, number: str, as_of: date, back: int) -> list[Quote] | NoPrice:
        """Every traded day of one share in this stretch, oldest first. It is one request, however many days it has."""
        rule = config()["market_data"]
        if time.monotonic() < self._resting_until:
            return NoPrice("The price service has no requests left this month")
        asked = {"access_key": self._key if self._key is not None else secrets().market_data_key, "symbols": f"{number}.{rule['suffix']}", "date_from": str(as_of - timedelta(days=back)), "date_to": str(as_of), "sort": "DESC", "limit": "100"}
        try:
            client = self._client or httpx.Client(verify=tls(), timeout=httpx.Timeout(rule["timeout_seconds"]), trust_env=False)
            try:
                reply = client.get(rule["url"], params=asked)
            finally:
                if client is not self._client:
                    client.close()
            self._count(reply)
            body = reply.json()
        except (httpx.HTTPError, ValueError):
            return NoPrice("The price service didn't answer")
        if reply.status_code == 429 or (isinstance(body, dict) and "limit" in str((body.get("error") or {}).get("code", ""))):
            self._resting_until = time.monotonic() + 3600
            return NoPrice("The price service has no requests left this month")
        if reply.status_code in (401, 403):
            return NoPrice("The price service refused our key")
        if reply.status_code != 200 or not isinstance(body, dict):
            return NoPrice("The price service doesn't have this share")
        found = [quote for row in body.get("data") or [] if (quote := _read(row, number, as_of))]
        return sorted({quote.day: quote for quote in found}.values(), key=lambda quote: quote.day) or NoPrice("The price service doesn't have this share")

    def _count(self, reply: httpx.Response) -> None:
        """What the service says is left of the month's requests."""
        limit, left = reply.headers.get("x-quota-limit", ""), reply.headers.get("x-quota-remaining", "")
        if limit.isdigit() and left.isdigit():
            self.quota = int(limit), int(left)


def _read(row: Any, number: str, as_of: date) -> Quote | None:
    """One day, if it is this share, was really traded, and isn't from after the date.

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
    usual = "RMB" if len(number) == 5 and number.startswith("8") else "HKD"  # A counter from 80000 to 89999 is traded in renminbi
    currency = {"CNY": "RMB", "CNH": "RMB"}.get(str(row.get("price_currency") or "").upper(), str(row.get("price_currency") or "").upper()) or usual
    return Quote(format(price.normalize(), "f"), currency, day)
