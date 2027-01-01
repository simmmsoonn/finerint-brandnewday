"""The calculation fixes of the overnight plan. Every company here is invented."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.rules.figures import D, Fig, Figures, History, SourceInfo, build_history
from app.rules.startup import round_terms, startup_ratios
from app.schemas import Fact, Intake

NAME = "Harbour Mills Holdings Limited"
YEAR, LAST = (date(2025, 1, 1), date(2025, 12, 31)), (date(2024, 1, 1), date(2024, 12, 31))


def young(values: dict[str, str], spans: dict[str, tuple[date, date]] | None = None, currency: str | None = "USD") -> History:
    return History(Figures.of(values, currency=currency), spans=spans or {})


def ratio(history: History, code: str, variant: str = "main", intake: Intake | None = None):
    return next(found for found in startup_ratios(history, intake or Intake()) if (found.code, found.variant) == (code, variant))


# ------------------------------------------------------------------ C30, C31: one length of time
def test_a_year_of_spending_isnt_put_beside_one_quarter_of_new_sales():
    spans = {"net_burn_period": YEAR, "new_recurring_revenue_period": (date(2025, 10, 1), date(2025, 12, 31))}
    found = ratio(young({"net_burn_period": "1200", "new_recurring_revenue_period": "300"}, spans), "S2")
    assert found.display == "1.00x" and found.estimate and any("only 3" in note for note in found.notes)
    assert ratio(young({"net_burn_period": "1200", "new_recurring_revenue_period": "300"}, {"net_burn_period": YEAR, "new_recurring_revenue_period": YEAR}), "S2").display == "4.00x"


def test_two_periods_that_dont_overlap_give_no_ratio():
    found = ratio(young({"net_burn_period": "1200", "new_recurring_revenue_period": "300"}, {"net_burn_period": LAST, "new_recurring_revenue_period": YEAR}), "S2")
    assert found.value is None and any("can't be compared" in note for note in found.notes)


CUSTOMERS = {"revenue": "1000", "gross_margin": "0.5", "monthly_revenue_per_customer": "100", "monthly_churn": "0.05", "sales_marketing_spend": "40000", "new_customers": "25"}


def test_marketing_and_new_customers_cover_the_same_months():
    spans = {"sales_marketing_spend": YEAR, "new_customers": (date(2025, 10, 1), date(2025, 12, 31))}
    assert ratio(young(CUSTOMERS, {"sales_marketing_spend": YEAR, "new_customers": YEAR}), "S3").display == "0.63x"
    assert ratio(young(CUSTOMERS, spans), "S3").display == "2.50x"


# ------------------------------------------------------------------ C32: a yearly rate isn't a monthly one
def test_yearly_customer_loss_is_turned_into_a_monthly_rate():
    values = {**{name: value for name, value in CUSTOMERS.items() if name != "monthly_churn"}, "yearly_churn": "0.4596"}
    found = ratio(young(values), "S3")
    assert found.display == "0.63x" and any("a year" in note for note in found.notes)  # 5% a month is about 46% a year


def test_a_yearly_rate_cant_be_saved_as_monthly(store):
    from .test_structured_data import case_with, save
    _, ctx, (page,) = case_with(store, "Annual churn 24%\nMonthly churn 2%", goal="startup")
    give = lambda item, value, quote: save(ctx, page, question_id="STA-3", item=item, value=value, quote=quote, currency=None, scale="one")  # noqa: E731
    assert "yearly_churn" in give("monthly_churn", "24", "Annual churn 24%")["error"]
    assert "fact_id" in give("yearly_churn", "24", "Annual churn 24%") and "fact_id" in give("monthly_churn", "2", "Monthly churn 2%")


# ------------------------------------------------------------------ C29: spending that is rising
def test_the_last_three_months_decide_if_spending_rose():
    values = {"cash_balance": "1200", "monthly_net_burn": "100", "recent_quarter_net_burn": "600"}
    history = young(values)
    assert ratio(history, "S1").display.startswith("6.0") and any("12.0" in note for note in ratio(history, "S1").notes)
    shown = ratio(history, "S1", "at the average of the whole period")
    assert shown.display.startswith("12.0") and not shown.sets_level
    assert ratio(young({**values, "recent_quarter_net_burn": "240"}), "S1").display.startswith("12.0")


# ------------------------------------------------------------------ C33 to C35: the terms of a round
def terms(values: dict[str, str], intake: Intake | None = None, history: History | None = None) -> dict:
    figures = history.current if history else Figures.of(values, currency="USD")
    return {found.code: found for found in round_terms(figures, intake or Intake(), history or History(figures))}


def test_two_currencies_are_never_mixed():
    form = Intake(proposed_amount="7800000", currency="HKD")
    history = young({"pre_money_valuation": "4000000"})
    assert terms({}, form, history)["INVESTOR_SHARE"].display == "20.0%"  # HK$7.8 million is US$1 million
    unknown = terms({}, Intake(proposed_amount="7800000"), history)["INVESTOR_SHARE"]
    assert unknown.value is None and "names no currency" in unknown.notes[0]
    assert terms({}, Intake(proposed_amount="2000", pre_money_valuation="8000"), young({}))["INVESTOR_SHARE"].display == "20.0%"  # Both from the form


def test_earlier_notes_take_their_share():
    found = terms({"pre_money_valuation": "8000", "new_investment": "2000", "earlier_notes": "1000", "earlier_notes_cap": "5000"})
    # 1 part for the earlier holders, 2000/8000 for the new investor and 1000/5000 for the notes
    assert [round(Decimal(found[code].value), 4) for code in ("INVESTOR_SHARE", "NOTE_HOLDERS", "EARLIER_HOLDERS")] == [Decimal("0.1724"), Decimal("0.1379"), Decimal("0.6897")]
    missing = terms({"pre_money_valuation": "8000", "new_investment": "2000", "earlier_notes": "1000"})
    assert missing["INVESTOR_SHARE"].value is None and "can't be worked out" in missing["INVESTOR_SHARE"].notes[0]
    assert terms({"pre_money_valuation": "8000", "new_investment": "2000", "earlier_notes": "0"})["INVESTOR_SHARE"].display == "20.0%"


def test_shares_of_more_than_everything_are_refused():
    figures = Figures(values={"pre_money_valuation": Fig(D(8000)), "new_investment": Fig(D(2000)), "option_pool_new": Fig(D(20))}, currency="USD")
    found = {item.code: item for item in round_terms(figures, Intake(), History(figures))}
    assert "EARLIER_HOLDERS" not in found and "option pool" in found["INVESTOR_SHARE"].notes[0]


def fact(item, value, start, end, **rest) -> Fact:
    return Fact(id=f"fact_{item}_{value}", case_id="c", question_id="STA-3", company=NAME, item=item, value=value, unit=rest.pop("unit", "currency"), currency=rest.pop("currency", "USD"), period_start=start, period_end=end, page_id="p", quote="as printed", saved_by="code", **rest)


def test_the_period_of_each_figure_reaches_the_calculation():
    facts = [fact("net_burn_period", "1200", *YEAR), fact("new_recurring_revenue_period", "300", *YEAR)]
    assert build_history(facts, {one.id: SourceInfo("A") for one in facts}, NAME).spans == {"net_burn_period": YEAR, "new_recurring_revenue_period": YEAR}
