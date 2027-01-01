"""The market bar on "My cases": real closing prices of the ten largest Hong Kong shares, with their last weeks as a line.

They come from the same data service as a case's share price. It has closing prices, not prices of this minute: showing those needs a paid licence of the
exchange. The bar looks for a new trading day by itself when somebody opens the page, keeps what it found in a file, and never uses up the month's requests.
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from ..rules.prices import last_trading_day
from ..settings import config
from .market import MarketData, NoPrice

log = logging.getLogger("finerint")
HONG_KONG = timedelta(hours=8)


def newest_close(now: datetime) -> date:
    """The last trading day whose closing prices can be out: today's from the evening in Hong Kong."""
    here = now.astimezone(UTC) + HONG_KONG
    return last_trading_day(here.date() if here.hour >= 19 else here.date() - timedelta(days=1))


class Board:
    def __init__(self, market: MarketData, folder: Path, clock: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self._market, self._file, self._clock = market, folder / "market-bar.json", clock
        self._lock, self._busy = threading.Lock(), False
        self._kept: dict[str, Any] = self._read()

    # -------------------------------------------------------------- what the page shows
    def view(self) -> dict[str, Any]:
        """What is known now, at once. If a newer day can be out, it is fetched in the background."""
        updating = self._start() if self._due() else self._busy
        shares = [{**rule, **self._kept["shares"][rule["code"]]} for rule in config()["market_board"]["shares"] if rule["code"] in self._kept["shares"]]
        return {"shares": [self._shown(share) for share in shares], "updating": updating, "day": max((date.fromisoformat(share["days"][-1][0]) for share in shares), default=None)}

    @staticmethod
    def _shown(share: dict[str, Any]) -> dict[str, Any]:
        days = [(date.fromisoformat(day), Decimal(price)) for day, price in share["days"]]
        (now, price), before = days[-1], days[-2] if len(days) > 1 else None
        # Only against the trading day right before. The service leaves out some half days, and a change over two days isn't "today's"
        known = before is not None and before[0] == last_trading_day(now - timedelta(days=1))
        return {"code": share["code"], "name": share["name"], "sector": share["sector"], "day": now, "price": f"{price:,.2f}", "currency": share["currency"],
                "change": float(((price / before[1] - 1) * 100).quantize(Decimal("0.01"))) if known else None, "history": [float(value) for _, value in days]}

    # -------------------------------------------------------------- when to ask again
    def _due(self) -> bool:
        rule, now = config()["market_board"], self._clock()
        if self._busy or not self._market.ready():
            return False
        tried = self._kept.get("tried_at")
        if tried and now - datetime.fromisoformat(tried) < timedelta(hours=rule["retry_hours"]):
            return False
        held = [self._kept["shares"][share["code"]]["days"][-1][0] for share in rule["shares"] if share["code"] in self._kept["shares"]]
        if len(held) == len(rule["shares"]) and min(held) >= str(newest_close(now)):
            return False
        return self._used(now) + len(rule["shares"]) <= self._allowed(now)  # Room for all of them, if there is a newer day

    def _used(self, now: datetime) -> int:
        return self._kept["used"] if self._kept.get("month") == f"{now:%Y-%m}" else 0

    def _allowed(self, now: datetime) -> int:
        """The bar's part of the month's requests up to today. With a larger plan it is enough for every trading day."""
        rule, limit = config()["market_board"], self._kept.get("limit") or 100
        return int(limit * (rule["at_once"] + rule["over_the_month"] * (now.day - 1) / 30))

    def _start(self) -> bool:
        with self._lock:
            if self._busy:
                return True
            self._busy = True
        threading.Thread(target=self._refresh, name="market-bar", daemon=True).start()
        return True

    def _refresh(self) -> None:
        try:
            self.refresh()
        except Exception as error:  # The bar is only a help. The page works without it
            log.warning("The market bar couldn't be refreshed: %s", type(error).__name__)
        finally:
            self._busy = False

    def refresh(self) -> None:
        rule, now = config()["market_board"], self._clock()
        shares, used = dict(self._kept["shares"]), self._used(now)
        whole = all(share["code"] in shares for share in rule["shares"])
        for place, share in enumerate(rule["shares"]):
            if self._market.quota and self._market.quota[1] <= self._market.quota[0] * rule["keep_for_cases"]:
                break
            found = self._market.days(share["code"], (now.astimezone(UTC) + HONG_KONG).date(), rule["history_days"])
            used += 1
            if isinstance(found, NoPrice):
                if "no requests" in str(found) or "refused" in str(found):
                    break  # The next ones would fail too
                continue  # Its older price stays, with its own date
            if place == 0 and whole and str(found[-1].day) <= shares[share["code"]]["days"][-1][0]:
                break  # No newer day yet, so the others weren't asked. Some half days never come
            shares[share["code"]] = {"currency": found[-1].currency, "days": [[str(quote.day), quote.price] for quote in found]}
        self._kept = {"shares": shares, "month": f"{now:%Y-%m}", "used": used, "tried_at": now.isoformat(), "limit": self._market.quota[0] if self._market.quota else self._kept.get("limit")}
        self._file.parent.mkdir(parents=True, exist_ok=True)
        half = self._file.with_suffix(".tmp")
        half.write_text(json.dumps(self._kept), encoding="utf-8")  # Public prices only. Nothing about a person or a case
        half.replace(self._file)

    def _read(self) -> dict[str, Any]:
        try:
            kept = json.loads(self._file.read_text(encoding="utf-8"))
            return kept if isinstance(kept.get("shares"), dict) else {"shares": {}}
        except (OSError, ValueError, AttributeError):
            return {"shares": {}}
