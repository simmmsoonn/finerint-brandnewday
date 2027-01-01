"""Whether a share price is current, by its date. Code decides it, never an agent."""
from __future__ import annotations

from datetime import date, timedelta

from ..settings import config

YAHOO, MARKETSTACK = "Yahoo Finance, found automatically", "Marketstack closing price"
AUTOMATIC = {YAHOO: "Yahoo Finance", MARKETSTACK: "the market data service Marketstack"}  # The sources of a price that code fetched. Any other source was written by a person


def price_origin(source: str | None) -> str:
    """Who gave the price, in words: fetched by code, or entered by the user."""
    if source in AUTOMATIC:
        return f"fetched automatically from {AUTOMATIC[source]}"
    return f"entered by the user{f' from {source}' if source else ''}"


def last_trading_day(day: date) -> date:
    """The last day on or before this one on which Hong Kong shares were traded. Public holidays are in settings.yaml."""
    closed = set(config()["hk_holidays"])
    while day.weekday() >= 5 or day in closed:
        day -= timedelta(days=1)
    return day


def newest_expected(as_of: date, today: date | None = None) -> date:
    """The day whose price should be known. On a trading day that isn't over, yesterday's closing price is still fine."""
    today = today or date.today()
    return last_trading_day(as_of - timedelta(days=1)) if as_of >= today else last_trading_day(as_of)


def price_problem(price_date: date | None, as_of: date, today: date | None = None) -> str | None:
    """Why a price isn't current, in plain words. None if it is."""
    if price_date is None:
        return "The share price has no date, so nobody can tell if it is current"
    if price_date > as_of:
        return f"The share price is from {say(price_date)}, after the cut-off date of {say(as_of)}"
    expected = newest_expected(as_of, today)
    if price_date < expected:
        return f"The share price is from {say(price_date)}, and the last trading day was {say(last_trading_day(as_of))}"
    return None


def say(day: date) -> str:
    return f"{day.day} {day:%B %Y}"
