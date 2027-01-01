"""A share price in one currency and accounts in another. They were once compared 1 to 1, which could give the wrong verdict."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.agents.checking import missing_key_figures
from app.rules.engine import Evidence, run_rules
from app.schemas import Intake
from app.tools import call_tool

from .builders import document, fact
from .conftest import make_case, make_questions
from .fakes import make_context
from .test_m2_tools import add_page

YEAR, BEFORE, TODAY = date(2025, 12, 31), date(2024, 12, 31), date(2026, 12, 29)


def rate(case, pair, value, end=TODAY, page="page_P"):
    return fact("fx_rate_closing", value, case=case, page=page, end=end, text_value=pair)


def per_share(case, item, value, currency, end=YEAR, page="page_A"):
    return fact(item, value, case=case, page=page, end=end, unit="per_share").model_copy(update={"currency": currency})


def share(accounts, *rates, kind="ordinary", price_currency="HKD", more=(), **intake):
    """A made-up company whose shares cost 20. Every amount in its accounts is in `accounts`."""
    case = make_case(goal="equity", company_type=kind, intake=Intake(cost_of_equity="0.10", **intake))
    amounts = {"revenue": "1000", "operating_cash_flow": "300", "capital_spending": "50", "short_term_debt": "0", "long_term_debt": "0", "cash_unrestricted": "100", "shares_outstanding": "100000000", "net_profit": "200", "return_on_equity": "0.12"}
    facts = [*(fact(item, value, case=case, currency=accounts, end=YEAR) for item, value in amounts.items()), fact("revenue", "950", case=case, currency=accounts, end=BEFORE), per_share(case, "book_value_per_share", "20", accounts)]
    if not intake.get("share_price"):
        facts.append(per_share(case, "share_price", "20", price_currency, TODAY, "page_P"))
    facts += [rate(case, *given) for given in rates] + [make(case) for make in more]
    return run_rules(Evidence(case, facts, {"page_A": document(), "page_P": document("C", "news", TODAY)}, make_questions("equity")))


def yearly(results) -> str:
    return f"{results.valuation.expected_return * 100:.1f}"


@pytest.mark.parametrize("accounts, rates, expected", [
    ("HKD", [], "40.5"),
    ("RMB", [("HKD/RMB", "0.90")], "45.5"), ("RMB", [("RMB/HKD", "1.1111111")], "45.5"), ("CNY", [("HKD/CNY", "0.90")], "45.5"),  # Either way round, and RMB is CNY
    ("USD", [], "178.6"),  # The peg
    ("RMB", [("USD/RMB", "7.02")], "45.5"),  # Through the US dollar
    ("RMB", [("HKD/RMB", "0.80", BEFORE), ("HKD/RMB", "0.90")], "45.5"),  # The rate closest to the price's own day
])
def test_a_price_that_the_agent_found_is_converted(accounts, rates, expected):
    results = share(accounts, *rates)
    assert yearly(results) == expected
    notes = results.ratio("RETURN").notes
    assert any("Converted from HKD" in note for note in notes) is (accounts != "HKD")


@pytest.mark.parametrize("kind", ["ordinary", "bank"])
def test_without_a_rate_the_result_is_missing_information(kind):
    results = share("RMB", kind=kind)
    assert results.valuation.expected_return is None and results.valuation.missing == ["Exchange rate from HKD to RMB at the date of the share price"]
    assert results.allowed.verdict == "hold" and results.allowed.missing_information


def test_a_price_without_a_currency_is_never_guessed():
    assert share("RMB", ("HKD/RMB", "0.90"), price_currency=None).valuation.missing == ["The currency of the share price"]
    assert share("RMB", ("HKD/RMB", "0.90"), share_price="20").valuation.missing == ["The currency of the share price"]


def test_a_price_from_the_user_uses_the_rate_that_was_found():
    assert yearly(share("RMB", ("HKD/RMB", "0.90"), share_price="20", share_price_currency="HKD")) == "45.5"
    assert yearly(share("RMB", ("HKD/RMB", "0.50"), share_price="20", share_price_currency="HKD", fx_to_reporting_currency="0.90")) == "45.5"  # Their own rate comes first


def test_user_target_prices_need_no_rate():
    targets = {name: {"price": price, "probability": chance} for name, price, chance in (("bull", "30", "0.25"), ("base", "24", "0.5"), ("bear", "20", "0.25"))}
    results = share("RMB", share_price="20", share_price_currency="HKD", targets=targets)
    assert results.valuation.source == "User target prices" and results.valuation.expected_return > 0 and any("Exchange rate" in note for note in results.valuation.notes)


def test_a_banks_book_value_is_converted_too():
    """Price-to-book ignored the currency even when the user gave a rate."""
    value = lambda results: results.valuation.methods[0].value.quantize(Decimal("0.01"))  # noqa: E731
    hkd = value(share("HKD", kind="bank"))
    assert value(share("RMB", ("HKD/RMB", "0.90"), kind="bank")) == (hkd / Decimal("0.90")).quantize(Decimal("0.01"))
    assert value(share("RMB", kind="bank", fx_to_reporting_currency="0.90")) == (hkd / Decimal("0.90")).quantize(Decimal("0.01"))


def test_dividend_cover_compares_one_currency():
    paid = [lambda case: per_share(case, "earnings_per_share", "1.80", "RMB"), lambda case: per_share(case, "dividend_per_share", "1.00", "HKD")]
    assert share("RMB", ("HKD/RMB", "0.90"), more=paid).ratio("E4").display == "2.00x"
    without = share("RMB", more=paid).ratio("E4")
    assert without.result == "not_found" and "no exchange rate" in without.notes[0]


def test_the_agent_must_give_the_currency_and_look_for_the_rate(store):
    case = store.add_case(make_case(goal="equity"))
    store.set_questions(case.id, make_questions("equity"))
    ctx = make_context(store, case)
    page = add_page(store, case, "Closing price 20.00. Revenue 1,000", tier="C", kind="news")
    price = dict(question_id="EQ-3", item="share_price", value="20.00", unit="per_share", period_end="2026-12-29", page_id=page, quote="Closing price 20.00")
    assert "currency" in call_tool(ctx, "goal", "save_fact", price)["error"]
    assert "fact_id" in call_tool(ctx, "goal", "save_fact", {**price, "currency": "HKD"})
    call_tool(ctx, "financial", "save_fact", dict(question_id="EQ-1", item="revenue", value="1,000", currency="CNY", scale="million", period_start="2025-01-01", period_end="2025-12-31", page_id=page, quote="Revenue 1,000"))
    assert not {"fx_rate_closing", "share_price"} & {name for group in missing_key_figures(ctx) for name in group}  # Code reads the official rate, and the user gives the price
