"""E1 to E9, and valuation with an expected yearly return (Finance Reference A4.3 to A4.7)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from statistics import median, quantiles
from typing import Any

from ..schemas import Intake, Ratio
from ..settings import config
from .figures import D, Fig, Figures, History, code, into_accounts, plus
from .lender import Base, clean_base, total_borrowings
from .levels import NOT_MEANINGFUL, grade, make_ratio
from .prices import price_origin

ONE, ZERO = Decimal(1), Decimal(0)


def growth(now: Fig | None, before: Fig | None) -> Fig | None:
    return (now - before) / before if now and before and before.value > 0 else None


def sales_growth(history: History) -> Fig | None:
    """The last full year against the year before. The last 12 months to a newer date would be set against a period that ended more than a year earlier."""
    return growth((history.full_year or history.current).get("revenue"), history.before.get("revenue") if history.before else None)


def average(now: Fig | None, before: Fig | None) -> Fig | None:
    if now is None:
        return None
    return (now + before) / 2 if before else now.noted("Closing balance used, because the opening balance wasn't found", estimate=True)


def tax_rate(figures: Figures) -> Fig | None:
    if rate := figures.get("tax_rate"):
        return rate
    profit, tax = pre_tax_profit(figures), figures.get("income_tax_expense")
    if profit and tax and profit.value > 0 and ZERO <= tax.value < profit.value:
        return (tax / profit).noted("Tax rate estimated as tax expense / pre-tax profit", estimate=True)
    return None


def pre_tax_profit(figures: Figures) -> Fig | None:
    """Net profit + tax where that is higher than the reported line (A13.1). Under US GAAP the line often leaves out associates' profit,
    which is inside net profit. A live run found RMB 713 million for GDS, against 1,429 million with its associates."""
    reported, net, tax = figures.get("pre_tax_profit"), figures.get("net_profit"), figures.get("income_tax_expense")
    built = net + tax if net and tax else None
    if reported is None or built is None:
        return reported or built
    if built.value <= reported.value + abs(reported.value) / 100:
        return reported
    return built.noted("Pre-tax profit worked out as net profit + tax, because the reported line leaves out part of the profit")


def cost_of_equity(history: History, intake: Intake) -> Fig | None:
    figures = history.current
    if intake.cost_of_equity:
        return Fig(D(intake.cost_of_equity), notes=("Cost of equity given by the user",))
    if supplied := figures.get("cost_of_equity"):
        return supplied
    rate, beta, premium = figures.get("risk_free_rate"), _beta(history, intake), figures.get("equity_risk_premium")
    return rate + beta * premium if rate and beta and premium else None


def _beta(history: History, intake: Intake) -> Fig | None:
    """A4.5: a stored beta. At a public offer the industry's, adjusted for the company's own debt. For an unlisted bank the median of listed local banks."""
    figures = history.current
    industry = figures.get("industry_unlevered_beta") if intake.public_offer else None
    if industry:
        price, count, rate, debt, tax = share_price(figures, intake), _count(figures), exchange(history, intake), total_borrowings(figures)[2], tax_rate(figures)
        equity = price * count * rate if price and count and rate else None
        if debt and debt.value > 0 and equity and equity.value > 0:
            industry = industry * (debt / equity * (ONE - tax.value if tax else ONE) + ONE)
        return industry.noted("Beta estimated from the average of the industry (Damodaran), adjusted for the company's own debt", estimate=True)
    if stored := figures.get("beta"):
        return stored
    peers = [values["peer_beta"] for values in history.peers.values() if "peer_beta" in values]
    return Fig(median([peer.value for peer in peers]), tuple(fact for peer in peers for fact in peer.facts), True, (f"Beta estimated as the median of {len(peers)} listed local banks",)) if peers else None


def one_off_gains_after_tax(figures: Figures) -> Fig | None:
    """Gains to leave out of ROE and a bank's profit (A4.9). One-off losses stay in."""
    if after := figures.get("one_off_gains_after_tax"):
        return after
    gains = figures.get("one_off_gains")
    if gains is None:
        return None
    rate = tax_rate(figures)
    if rate:
        return (gains * (1 - rate.value)).noted("One-off gains taken out after tax at the average tax rate", estimate=True)
    return gains.noted("One-off gains taken out in full, because the tax on them wasn't found", estimate=True)


def ordinary_equity(figures: Figures | None) -> Fig | None:
    """Equity of the ordinary shareholders: without minority interests and other equity instruments (A4.9)."""
    equity = figures.get("total_equity") if figures else None
    if equity is None:
        return None
    for part in ("minority_interests", "other_equity_instruments"):
        equity = equity - figures.get(part) if figures.get(part) else equity
    return equity if equity.value > 0 else None


def reported_roe(figures: Figures, before: Figures | None = None) -> Fig | None:
    """ROE of ordinary shareholders (A4.9). Worked out if the payments on other equity instruments and both balances are known, else as the company publishes it."""
    profit, paid, now, old = figures.get("net_profit_attributable"), figures.get("other_equity_payments"), ordinary_equity(figures), ordinary_equity(before)
    if profit and paid and paid.value > 0 and now and old:
        return ((profit - paid) / ((now + old) / 2)).noted("ROE worked out without payments to holders of other equity instruments")
    return figures.get("return_on_equity")


def without_gains(earned: Fig, figures: Figures) -> Fig | None:
    """ROE without one-off gains: scaled by the profit that is left. None if there is nothing to take out."""
    gains, profit = one_off_gains_after_tax(figures), figures.get("net_profit")
    if gains is None or gains.value <= 0:
        return None
    if profit is None or profit.value == 0:
        return earned.noted("One-off gains were reported, but profit wasn't found, so they are still inside this ROE")
    return (earned * ((profit - gains) / profit)).noted("One-off gains are left out of ROE", estimate=True)


def _count(figures: Figures) -> Fig | None:
    """The shares behind today's price: diluted, else the newest count, else the one of the accounts."""
    return figures.get("shares_diluted") or figures.values.get("shares_now") or figures.get("shares_outstanding")


def share_price(figures: Figures, intake: Intake) -> Fig | None:
    if intake.share_price:
        return Fig(D(intake.share_price), notes=(f"Share price {price_origin(intake.share_price_source)}{f', dated {intake.share_price_date}' if intake.share_price_date else ''}",))
    return figures.get("share_price")


def price_currency(history: History, intake: Intake) -> str | None:
    """The currency of the share price. None if nobody says which one it is."""
    if intake.share_price:
        return code(intake.share_price_currency) or (None if history.current.currency else "")
    return history.price_currencies.get("share_price", history.current.currency or "")


def exchange(history: History, intake: Intake) -> Fig | None:
    """Units of the accounts' currency for one unit of the share price's currency. None if that isn't known.

    A price that an agent found was once compared 1 to 1, whatever its currency. For a US dollar company with a Hong Kong price that is almost 8 times too much.
    """
    if intake.fx_to_reporting_currency and D(intake.fx_to_reporting_currency) > 0:
        return Fig(D(intake.fx_to_reporting_currency), notes=("Exchange rate given by the user",))
    currency = price_currency(history, intake)
    if currency == "":  # Neither the price nor the accounts name a currency, so there is nothing to convert
        return Fig(ONE)
    return into_accounts(history, currency, price_day(history, intake))


def price_day(history: History, intake: Intake) -> date | None:
    """The day of the share price, whoever found it."""
    return intake.share_price_date if intake.share_price else history.dates.get("share_price")


def in_price_currency(history: History, item: str, amount: Fig, price_rate: Fig | None) -> Fig | None:
    """An amount per share from the accounts, in the share price's currency. None if a rate is missing."""
    own = into_accounts(history, history.price_currencies[item], history.dates.get(item)) if history.price_currencies.get(item) else Fig(ONE)
    return amount * own / price_rate if own and price_rate else None


def missing_rate(history: History, intake: Intake) -> str:
    currency = price_currency(history, intake)
    return f"Exchange rate from {currency} to {code(history.current.currency) or 'the currency of the accounts'} at the date of the share price" if currency else "The currency of the share price"


def wacc(figures: Figures, base: Base, equity_cost: Fig | None, market_value: Fig | None) -> Fig | None:
    if supplied := figures.get("wacc"):
        return supplied
    debt = base.borrowings
    if not (equity_cost and market_value and debt):
        return None
    debt_cost, rate = figures.get("cost_of_debt"), tax_rate(figures)
    if debt_cost is None and base.interest and debt.value > 0:
        debt_cost = (base.interest / debt).noted("Cost of debt estimated as interest / total debt", estimate=True)
    if debt_cost is None:
        return equity_cost if debt.value == 0 else None
    total = market_value + debt
    after_tax = debt_cost * (ONE - rate.value) if rate else debt_cost.noted("Tax rate not found, so no tax benefit on debt is counted")
    return market_value / total * equity_cost + debt / total * after_tax


def equity_ratios(history: History, intake: Intake) -> list[Ratio]:
    figures, before = history.current, history.before or Figures()
    get, period = figures.get, figures.label
    ratios: list[Ratio] = []

    def add(code: str, value: Fig | None, **rest) -> None:
        ratios.append(make_ratio(code, value, period=period, **rest))

    # E1 is High only if it is below 1.0x in each of the last 3 years.
    cash, profit = get("operating_cash_flow"), get("net_profit")
    losing = profit is not None and profit.value <= 0
    if losing:
        add("E1", None, result=NOT_MEANINGFUL, inputs=profit.facts, notes=("Net profit is zero or negative",))
    elif cash and profit:
        quality = cash / profit
        level = grade("E1", quality.value)
        last = [quality.value]
        for year in history.earlier[:2]:
            old_cash, old_profit = year.get("operating_cash_flow"), year.get("net_profit")
            if old_cash and old_profit and old_profit.value > 0:
                last.append(old_cash.value / old_profit.value)
        if len(last) == 3 and all(value < 1 for value in last):
            level = "high"
        add("E1", quality, level=level, notes=("Below 1.0x in each of the last 3 years",) if level == "high" else ())
    else:
        add("E1", None)

    received, sold = growth(get("receivables"), before.get("receivables")), growth(get("revenue"), before.get("revenue"))
    add("E2", received - sold if received and sold else None)
    gains, before_tax = get("one_off_gains"), pre_tax_profit(figures)
    if losing or (before_tax and before_tax.value <= 0):
        add("E3", None, result=NOT_MEANINGFUL, notes=("Profit is zero or negative",))
    else:
        add("E3", gains / before_tax if gains and before_tax else None)
        if gains and cash and profit:
            losses = plus(get("impairment_losses"), get("impairment_of_intangibles"), get("one_off_losses"))
            underlying = profit - gains + losses if losses else profit - gains
            if grade("E3", (gains / before_tax).value) == "high" if before_tax else False:
                if underlying.value > 0:
                    add("E1", cash / underlying, variant="without one-offs", sets_level=False)
                else:
                    add("E1", None, result=NOT_MEANINGFUL, variant="without one-offs", sets_level=False, notes=("Without one-offs, the company made a loss",))

    earned, paid = get("earnings_per_share"), get("dividend_per_share")
    if paid and paid.value == 0:
        add("E4", None, result=NOT_MEANINGFUL, notes=("No dividend was paid",))
    elif earned and paid and (days := [history.dates.get(name) for name in ("earnings_per_share", "dividend_per_share")]) and all(days) and abs((days[0] - days[1]).days) > 300:
        # A dividend for the year is often dated a few months later. New World's last one was two years older than its loss, and gave a cover of -38.60x
        add("E4", None, notes=(f"The last dividend that was found is of {days[1]}, and the earnings are of {days[0]}, so they aren't compared",))
    elif earned and paid:
        one, two = (history.price_currencies.get(name) for name in ("earnings_per_share", "dividend_per_share"))
        if one and two and one != two:  # Many Hong Kong companies report in RMB and pay in HKD
            rates = [into_accounts(history, currency, history.dates.get(name)) for name, currency in (("earnings_per_share", one), ("dividend_per_share", two))]
            add("E4", earned * rates[0] / (paid * rates[1]) if all(rates) else None, notes=() if all(rates) else (f"Earnings are in {one} and the dividend is in {two}, and no exchange rate was found",))
        else:
            add("E4", earned / paid)
    else:
        add("E4", None)
    if (special := get("special_dividend_per_share")) and special.value > 0 and ratios[-1].code == "E4":
        ratios[-1].notes.append(f"A special dividend of {special.value.normalize():f} a share was paid as well. It isn't counted, because it may not come again")
    dividends = get("dividends_paid")
    free = cash - get("capital_spending") if cash and get("capital_spending") else None
    if dividends and dividends.value == 0:
        add("E5", None, result=NOT_MEANINGFUL, notes=("No dividend was paid",))
    else:
        add("E5", free / dividends if free and dividends else None)
    # At a public offer, preferred shares that convert count as ordinary shares, in both years (A4.3)
    ordinary = [plus(year.get("shares_outstanding"), year.get("convertible_preferred_share_count")) if intake.public_offer and year.get("shares_outstanding") else year.get("shares_outstanding") for year in (figures, before)]
    add("E6", growth(*ordinary))
    equity, goodwill = get("total_equity"), get("goodwill")
    add("E7", goodwill / equity if goodwill and equity and equity.value > 0 else None)
    held, pledged = get("controlling_holder_shares"), get("controlling_holder_pledged_shares")
    add("E8", pledged / held if held and pledged and held.value > 0 else None)

    base, old = clean_base(figures, history), clean_base(before)
    price, count = share_price(figures, intake), _count(figures)
    rate = exchange(history, intake)
    market = price * count * rate if price and count and rate else None
    capital = wacc(figures, base, cost_of_equity(history, intake), market)
    if intake.public_offer and equity and get("convertible_preferred_shares"):
        equity = equity + get("convertible_preferred_shares")
    rate = tax_rate(figures)
    if base.ebit and rate and equity and base.net_debt and capital:
        opening = before.get("total_equity") + old.net_debt if before.get("total_equity") and old.net_debt else None
        invested = average(equity + base.net_debt, opening)
        add("E9", (base.ebit * (ONE - rate.value)) / invested - capital if invested.value > 0 else None)
    else:
        add("E9", None)
    for code, name, value, unit, formula in (
        ("GROWTH", "Revenue growth", sales_growth(history), "percent", "Revenue in the last full year / revenue in the year before - 1"),
        ("FCF", "Free cash flow", free, "currency", "Operating cash flow - capital spending"),
        ("MARGIN", "EBITDA margin", base.ebitda / get("revenue") if base.ebitda and get("revenue") and get("revenue").value > 0 else None, "percent", "EBITDA / revenue"),
    ):
        if value:
            year = history.full_year.label if code == "GROWTH" and history.full_year else period
            ratios.append(make_ratio(code, value, name=name, unit=unit, formula=formula, period=year, sets_level=False))
    newest = growth(history.part_now.get("revenue"), history.part_before.get("revenue")) if history.part_now and history.part_before else None
    if newest:
        ratios.append(make_ratio("GROWTH", newest, variant="latest part-year", name="Revenue growth", unit="percent", formula="Revenue in the latest part-year / revenue in the same part of the year before - 1", period=history.part_now.label, sets_level=False))
    return ratios


# ------------------------------------------------------------------ valuation
@dataclass
class Method:
    name: str
    value: Decimal  # Per share, in the share price's currency
    facts: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    cases: dict[str, Decimal] = field(default_factory=dict)  # bear, base and bull value per share, if the method has them


@dataclass
class Valuation:
    price: Fig | None = None
    expected_return: Decimal | None = None
    bear_return: Decimal | None = None
    required_return: Decimal | None = None
    required_is_estimate: bool = False
    source: str | None = None  # Which method set the expected return
    methods: list[Method] = field(default_factory=list)
    agree: bool = False
    missing: list[str] = field(default_factory=list)
    caps_confidence: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    ratios: list[Ratio] = field(default_factory=list)
    bear_failed: str | None = None  # The bear case fails without a number, such as an ROE of 3% or less
    second_look: str | None = None  # A second result that turns a Sell into a Hold at best (A4.7, A4.9)
    hold_because: str | None = None  # Two results that give different decisions, so Hold (A4.7)
    target: dict[str, Any] | None = None  # The 12-month target price, or why there is none. It never changes the decision
    price_currency: str | None = None
    price_date: date | None = None
    price_given: bool = False  # The user gave the price, so it has no stored source
    yearly: list[dict[str, Any]] = field(default_factory=list)  # What the return means after 1, 2 and 3 years, for each method (A4.7). Display only
    unchecked: dict[str, Any] | None = None  # The leading method at a cost of equity from web pages that nobody has checked. Display only
    explained: list[str] = field(default_factory=list)  # Why two figures that look alike differ, in words for the reader
    dcf: dict[str, Decimal] = field(default_factory=dict)  # Discount rate, growth and the values at other rates, for the report


def describe_valuation(valuation: Valuation) -> dict[str, Any]:
    """The saved form for the report: decimals as text, nothing worked out again later."""
    text = lambda value: None if value is None else format(value, "f")  # noqa: E731
    price = valuation.price
    return {"currency": valuation.price_currency or None, "price": text(price.value) if price else None, "price_date": str(valuation.price_date) if valuation.price_date else None, "price_fact_ids": list(price.facts) if price else [], "price_given_by_user": valuation.price_given,
            "leading_method": valuation.source, "expected_return": text(valuation.expected_return), "required_return": text(valuation.required_return), "required_is_estimate": valuation.required_is_estimate, "bear_return": text(valuation.bear_return),
            "methods": [{"name": method.name, "value": text(method.value), "cases": {name: text(value) for name, value in method.cases.items()}, "fact_ids": list(method.facts), "notes": list(method.notes)} for method in valuation.methods],
            "methods_agree": valuation.agree, "dcf": {name: text(value) for name, value in valuation.dcf.items()}, "unchecked": valuation.unchecked, "yearly": valuation.yearly, "explained": list(dict.fromkeys(valuation.explained)), "missing": list(valuation.missing), "limits_confidence": list(valuation.caps_confidence), "notes": list(valuation.notes), "second_look": valuation.second_look or valuation.hold_because, "target": valuation.target}


def standing(value: Decimal, price: Decimal) -> str:
    """above, below or neither (A4.7). Peers and discount rates aren't exact enough to support a Buy on a gap of 5% or less."""
    rule = config()["equity"]
    left = value * (1 - rule["trading_cost"])
    return "above" if left > price * (1 + rule["above_price_by"]) else "below" if left < price else "neither"


def yearly_return(value: Decimal, price: Decimal, required: Decimal) -> Decimal:
    """A4.7: the value grows at the required return while the price takes 3 years to reach it. Trading costs come off once."""
    rule = config()["equity"]
    if value <= 0:
        return Decimal(-1)
    share = value * (1 - rule["trading_cost"]) / price
    return share ** (ONE / rule["dcf"]["years_to_value"]) * (1 + required) - 1


_WORTH = {"above": "Yes", "neither": "Too close to call", "below": "No"}


def yearly_tables(out: "Valuation", intake: Intake, required: Decimal, *, suspended: bool) -> list[dict[str, Any]]:
    """A4.7: what one share bought today could be worth after 1, 2 and 3 years in each case. One average return, not a forecast for each year, and it never changes the decision.

    None without a usable price or value, at a public offer, during a suspension, or for target prices of the user's own.
    """
    if out.price is None or intake.public_offer or suspended or intake.targets:
        return []
    price, text = out.price.value, lambda value: format(value.quantize(Decimal("0.01")), "f")
    tables = []
    disagree = len({standing(method.value, price) for method in out.methods}) > 1  # Then there is a table for each, and none is hidden
    for method in out.methods if disagree else out.methods[:1]:
        cases = {name: method.cases[name] for name in ("bear", "base", "bull") if name in method.cases} or {"base": method.value}
        rows = []
        for name, value in cases.items():
            rate = yearly_return(value, price, required)
            rows.append({"case": name, "value": text(value), "worth_more": _WORTH[standing(value, price)], "yearly_return": format(rate, "f"), "years": [text(max(ZERO, price * (1 + rate) ** year)) for year in range(1, config()["equity"]["dcf"]["years_to_value"] + 1)]})
        tables.append({"method": method.name, "rows": rows})
    return tables


def scenario_return(targets: list[tuple[Decimal, Decimal]], dividends: Decimal, price: Decimal, years: Decimal) -> Decimal:
    """Probability-weighted total return, after trading costs, turned into a yearly figure."""
    total = sum((probability * ((target + dividends) / price - 1) for target, probability in targets), ZERO)
    return annualise(total - config()["equity"]["trading_cost"], years)


def _holding_years(intake: Intake) -> Decimal | None:
    """From a month to 100 years. Anything else, such as 0, can't be turned into a yearly return."""
    years = D(intake.holding_years) if intake.holding_years else None
    return years if years and ONE / 12 <= years <= 100 else None


def annualise(total: Decimal, years: Decimal) -> Decimal:
    return Decimal(-1) if total <= -1 else (1 + total) ** (ONE / years) - 1


def firm_value(cash: Decimal, first_growth: Decimal, rate: Decimal, long_run: Decimal | None = None) -> tuple[Decimal, Decimal]:
    """The default recipe: growth fades in a straight line to 3% in year 10. Returns the value and the terminal share."""
    rule = config()["equity"]["dcf"]
    years, steady = rule["years"], rule["long_run_growth"] if long_run is None else long_run
    if rate <= steady:
        raise ValueError("the discount rate must be higher than long-run growth")
    total, flow = ZERO, cash
    for year in range(1, years + 1):
        step = first_growth + (steady - first_growth) * (year - 1) / (years - 1)
        flow = flow * (1 + step)
        total += flow / (1 + rate) ** year
    terminal = flow * (1 + steady) / (rate - steady) / (1 + rate) ** years
    return total + terminal, terminal / (total + terminal) if total + terminal else ZERO


def _free_cash(figures: Figures, *, building: bool = False) -> Fig | None:
    """Free cash flow after leases, before interest and working capital. building: spending on growth is replaced by depreciation, if that is lower (A4.7)."""
    cash, capex = figures.get("operating_cash_flow"), figures.get("capital_spending")
    if not (cash and capex):
        return None
    if building:
        worn = _depreciation(figures)
        if worn is None:
            return None
        property_bought = figures.get("investment_property_spending")
        rest = capex - property_bought if property_bought else capex
        kept = worn if worn.value < rest.value else rest
        capex = kept + property_bought if property_bought else kept
    free = cash - capex
    free = free - figures.get("lease_payments") if figures.get("lease_payments") else free.noted("Lease payments not found, so not taken off", estimate=True)
    free = free - figures.get("working_capital_change") if figures.get("working_capital_change") else free.noted("Working capital changes not found, so not taken out", estimate=True)
    rate = tax_rate(figures)
    keep = ONE - rate.value if rate else ONE
    if paid := figures.get("interest_paid"):
        free = free + paid * keep
    if got := figures.get("interest_received"):
        free = free - got * keep
    return free


def _depreciation(figures: Figures) -> Fig | None:
    """Without leased assets, whose payments are already taken off."""
    total, leased = figures.get("depreciation_amortisation"), figures.get("right_of_use_depreciation")
    return total - leased if total and leased else total


def starting_cash(history: History, *, building: bool = False, leave_out: date | None = None) -> tuple[Fig | None, bool]:
    """The cash flow that the DCF starts from, and whether it is an average. The last three FULL years are averaged if the latest result is negative or unusual."""
    rule, years = config()["equity"]["dcf"], history.full_years
    latest = _free_cash(history.current, building=building)
    if latest is None:
        return None, False
    older = years if history.current.balance_date else years[1:]  # After 12 months to a newer date comes the last full year
    before = _free_cash(older[0], building=building) if older else None
    unusual = before is not None and before.value != 0 and abs(latest.value / before.value - 1) > rule["unusual_change"]
    if latest.value > 0 and not unusual:
        return latest, False
    span = years[: rule["average_years"]]
    amounts = [_free_cash(year, building=building) for year in span if year.period_end != leave_out or leave_out is None]
    if len(span) < rule["average_years"] or any(amount is None for amount in amounts):
        return None, True
    mean = plus(*amounts) / len(amounts)
    beside = f" The last 12 months gave {latest.value.quantize(ONE):,f}" if history.current.balance_date else ""
    return mean.noted(f"The latest result was negative or changed by more than 50%, so the average of the last {len(amounts)} full years is used.{beside}"), True


def still_building(history: History) -> bool:
    """A4.7: a profit in the latest year, and three years of capital spending of at least 1.5 times depreciation. Investment property isn't counted."""
    profit, years = history.current.get("net_profit"), history.full_years[:3]
    spent = [year.get("capital_spending") for year in years]
    worn = [_depreciation(year) for year in years]
    if not (profit and profit.value > 0) or len(years) < 3 or any(amount is None for amount in [*spent, *worn]):
        return False
    bought = sum((amount.value - (year.get("investment_property_spending").value if year.get("investment_property_spending") else ZERO) for amount, year in zip(spent, years)), ZERO)
    total = sum((amount.value for amount in worn), ZERO)
    return total > 0 and bought >= total * config()["equity"]["still_building_capex_to_depreciation"]


def closed_year(history: History) -> date | None:
    """The one year, of the three that are averaged, in which the authorities closed the business and sales were less than half of the latest year's (A4.7)."""
    now, found = history.current.get("revenue"), []
    for year in history.full_years[: config()["equity"]["dcf"]["average_years"]]:
        sales = year.get("revenue")
        if any(year.period_end and abs((year.period_end - end).days) <= 3 for end in history.closed_years) and now and sales and sales.value < now.value * config()["equity"]["closed_year_sales_below"]:
            found.append(year.period_end)
    return found[0] if len(found) == 1 else None


@dataclass
class Bridge:
    """From company value to value per share. Leases are left out, because their payments are already in the cash flow."""
    net_debt: Decimal
    others: Decimal  # Minority interests + preferred shares
    shares: Decimal
    rate: Decimal  # Reporting currency per unit of the share price's currency
    bonds: Decimal = ZERO  # Convertible bonds inside net_debt
    shares_with_bonds: Decimal | None = None  # The share count if those bonds turn into shares

    def per_share(self, company: Decimal) -> Decimal:
        """Convertible bonds are debt, or they are new shares. Counting both took them off the value twice. The lower of the two values is the careful one."""
        as_debt = (company - self.net_debt - self.others) / self.shares / self.rate
        if not self.shares_with_bonds:
            return as_debt
        return min(as_debt, (company - self.net_debt + self.bonds - self.others) / self.shares_with_bonds / self.rate)


def bridge_to_shares(figures: Figures, net_debt: Decimal, others: Decimal, rate: Decimal) -> Bridge | None:
    plain, diluted = figures.values.get("shares_now") or figures.get("shares_outstanding"), figures.get("shares_diluted")
    bonds = plus(figures.get("convertible_bonds_current"), figures.get("convertible_bonds_noncurrent"))
    if bonds and bonds.value > 0 and plain and diluted and diluted.value > plain.value:
        return Bridge(net_debt, others, plain.value, rate, bonds.value, diluted.value)
    count = diluted or plain
    return Bridge(net_debt, others, count.value, rate) if count and count.value > 0 else None


CONVERTIBLES_ONCE = "Convertible bonds are counted as debt or as new shares, never as both. The lower value is used"


def dcf_method(history: History, intake: Intake, base: Base, price: Fig, equity_cost: Fig | None, required: Decimal, out: Valuation) -> tuple[Method, Decimal, Decimal] | None:
    """Returns the method with its expected and bear-case yearly returns."""
    figures, rule = history.current, config()["equity"]
    recipe, floor = rule["dcf"], rule["minimum_rate"]
    (cash, averaged), rate = starting_cash(history), exchange(history, intake)
    cash = cash if cash and cash.value > 0 else None
    shares = _count(figures)
    sold = sales_growth(history)
    if not (cash and shares and rate and base.borrowings and base.cash and sold) or shares.value <= 0:
        out.notes.append("The default DCF recipe can't be used: positive cash flow, growth, debt, cash, share count or exchange rate is missing")
        return None
    net_debt = base.borrowings - base.cash
    others = plus(figures.get("minority_interests"), figures.get("preferred_shares"))
    if net_debt.value > 0:
        capital = wacc(figures, base, equity_cost, price * shares * rate)
        discount = max(capital.value, floor) if capital else required
    else:
        discount = required
    bridge = bridge_to_shares(figures, net_debt.value, others.value if others else ZERO, rate.value)
    if bridge.shares_with_bonds:
        out.notes.append(CONVERTIBLES_ONCE)
    if net_debt.value > 0 and (stated := figures.get("net_cash_stated")) and stated.value > 0:
        size = lambda amount: f"{figures.currency or ''} {(amount / 10**6).quantize(Decimal('0.1')):,} million".strip()  # noqa: E731
        out.explained.append(f"The company states net cash of {size(stated.value)}, because its own measure also counts deposits and other investments that it can sell. The valuation takes off net debt of {size(net_debt.value)}: all borrowings, less only the cash that can be used at once")

    def value(first: Decimal, at: Decimal = discount, start: Decimal = cash.value) -> Decimal:
        return bridge.per_share(firm_value(start, first, at)[0])

    step, weights = recipe["bear_bull_points"], recipe["weights"]

    def weigh(start: Decimal, *, flat: bool = False) -> tuple[Decimal, dict[str, Decimal]]:
        firsts = {name: recipe["long_run_growth"] for name in weights} if flat else {"bear": sold.value - step, "base": sold.value, "bull": sold.value + step}
        made = {name: value(first, start=start) for name, first in firsts.items()}
        return sum((weights[name] * made[name] for name in made), ZERO), made

    weighted, cases = weigh(cash.value)
    expected, bear = yearly_return(weighted, price.value, required), yearly_return(cases["bear"], price.value, required)
    facts = tuple(dict.fromkeys([*cash.facts, *net_debt.facts, *(others.facts if others else ()), *shares.facts, *sold.facts, *rate.facts]))
    notes = [*rate.notes, *cash.notes, "Default DCF recipe (A4.7). All of it is our own judgement", f"Discount rate {(discount * 100).quantize(Decimal('0.1'))}%"]
    if firm_value(cash.value, sold.value, discount)[1] > recipe["terminal_share_flag"]:
        notes.append("More than 75% of the value comes after year 10")

    def line(code: str, name: str, amount: Decimal, unit: str, formula: str, **rest) -> None:
        out.ratios.append(make_ratio(code, Fig(amount, facts, cash.estimate), name=name, unit=unit, formula=formula, sets_level=False, period=figures.label, **rest))

    for name, amount in cases.items():
        line("DCF", "DCF value per share", amount, "currency", "Default DCF recipe", variant=f"{name} case")
    step_rate = recipe["rate_grid_points"]
    out.dcf = {"discount_rate": discount, "last_growth": sold.value, "higher_rate": discount + step_rate, "value_at_higher_rate": value(sold.value, discount + step_rate), "value_without_growth": value(ZERO)}
    if discount - step_rate > recipe["long_run_growth"]:
        out.dcf |= {"lower_rate": discount - step_rate, "value_at_lower_rate": value(sold.value, discount - step_rate)}
        line("DCF", "DCF value per share", value(sold.value, discount - recipe["rate_grid_points"]), "currency", "Default DCF recipe", variant="discount rate 1 point lower")
    line("DCF", "DCF value per share", value(sold.value, discount + recipe["rate_grid_points"]), "currency", "Default DCF recipe", variant="discount rate 1 point higher")
    if (implied := reverse_dcf(value, price.value)) is not None:
        out.dcf["growth_the_price_needs"] = implied
        line("REVERSE_DCF", "First-year growth that today's price needs", implied, "percent", "Growth at which the DCF value equals the price", notes=(f"Last year's actual growth was {(sold.value * 100).quantize(Decimal('0.1'))}%",))
    if abs(sold.value) > recipe["big_sales_change"]:
        flat = yearly_return(value(ZERO), price.value, required)
        line("DCF", "DCF value per share", value(ZERO), "currency", "Default DCF recipe", variant="first-year growth of 0%")
        if band(flat, required) != band(expected, required):
            out.caps_confidence.append("Sales changed by more than 10%, and a DCF with 0% first-year growth gives a different decision")
    _second_results(history, out, averaged, expected, required, line, lambda start, flat=False: (amount := weigh(start, flat=flat)[0], yearly_return(amount, price.value, required)), sold.value)
    if (pay := figures.get("share_based_pay")) and pay.value > 0:  # Pay in shares is a cost too (A4.7)
        after_pay = weigh(cash.value - pay.value)[0]
        line("DCF", "DCF value per share", after_pay, "currency", "Default DCF recipe", variant="with pay in shares taken off")
        out.dcf["value_after_share_pay"] = after_pay
        if band(yearly_return(after_pay, price.value, required), required) != band(expected, required):
            out.caps_confidence.append("Taking pay in shares off the cash flow gives a different decision")
    if associates := figures.get("associates"):
        out.dcf["value_with_other_stakes"] = weighted + associates.value / shares.value / rate.value
        line("DCF", "DCF value per share", out.dcf["value_with_other_stakes"], "currency", "Default DCF recipe", variant="with stakes in other companies")
    if min(weighted, *cases.values()) < 0:  # The returns above already count it as a total loss. A share itself is never worth less than nothing
        nothing = "The debt is larger than our value of the business, so nothing is left for the shares"
        if weighted < 0:
            notes.insert(0, nothing)
            out.explained.append(nothing)
        weighted, cases = max(weighted, ZERO), {name: max(amount, ZERO) for name, amount in cases.items()}
        out.dcf = {name: max(amount, ZERO) if name.startswith("value_") else amount for name, amount in out.dcf.items()}
        out.ratios[:] = [ratio.model_copy(update={"value": "0", "display": re.sub(r"[-−]?[\d,.]+", "0.00", ratio.display, count=1)}) if ratio.code == "DCF" and ratio.value is not None and D(ratio.value) < 0 else ratio for ratio in out.ratios]
    return Method("Discounted cash flow", weighted, facts, tuple(notes), cases), expected, bear


def _second_results(history: History, out: Valuation, averaged: bool, expected: Decimal, required: Decimal, line, weigh, sold: Decimal) -> None:
    """Two second results of A4.7. Neither ever gives a Buy, a target price or a method that agrees."""
    percent = lambda rate: f"{(rate * 100).quantize(Decimal('0.1'))}%"  # noqa: E731
    if averaged and (closed := closed_year(history)):
        left, _ = starting_cash(history, leave_out=closed)
        if left and left.value > 0:
            amount, result = weigh(left.value)
            line("DCF", "DCF value per share", amount, "currency", "Default DCF recipe", variant=f"without {closed.year}, when the authorities closed the business")
        other = band(result, required) if left and left.value > 0 else "watch"  # An average that can't be used counts as Hold
        if other != band(expected, required):
            out.hold_because = f"The authorities closed the business in {closed.year}. With that year the return is {percent(expected)} a year, and without it {percent(result) if left and left.value > 0 else 'it cannot be worked out'}. The two give different decisions"
    if expected < config()["equity"]["sell_below"] and still_building(history):
        start, _ = starting_cash(history, building=True)
        if start is None or start.value <= 0:
            return
        # A company that only replaces what wears out can't also grow fast. A shrinking one never gets more growth here
        amount, result = weigh(start.value, sold >= config()["equity"]["dcf"]["long_run_growth"])
        line("DCF", "DCF value per share", amount, "currency", "Second look for a company that is still building", variant="spending on growth replaced by depreciation")
        line("SECOND_RETURN", "Expected yearly return, second look", result, "percent", "Second look for a company that is still building")
        out.dcf["second_look_value"], out.dcf["second_look_return"] = amount, result
        if result >= config()["equity"]["sell_below"]:
            out.second_look = f"The company is still building. The main result is {percent(expected)} a year. With spending on growth replaced by depreciation it is {percent(result)}, so the core test isn't failed, and the best decision is Hold"


def reverse_dcf(value, price: Decimal) -> Decimal | None:
    low, high = Decimal("-0.5"), Decimal("1.5")
    if value(low) > price or value(high) < price:
        return None
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if value(middle) < price else (low, middle)
    return (low + high) / 2


def band(result: Decimal, required: Decimal) -> str:
    if result < config()["equity"]["sell_below"]:
        return "fail"
    return "pass" if result >= required else "watch"


def _usable_peers(history: History, item: str) -> dict[str, Fig]:
    """Leaves out peers that made a loss or whose profit fell by more than half (A4.4)."""
    fall = -config()["equity"]["collapsed_profit_fall"]
    return {peer: values[item] for peer, values in history.peers.items() if item in values and values[item].value > 0
            and not ("peer_net_profit_growth" in values and values["peer_net_profit_growth"].value < fall)}


def _quartiles(numbers: list[Decimal]) -> dict[str, Decimal]:
    lower, middle, upper = quantiles(numbers, n=4, method="inclusive")
    return {"bear": lower, "base": middle, "bull": upper}


def peer_method(history: History, intake: Intake, base: Base, price: Fig, out: Valuation) -> Method | None:
    """P/E and EV/EBITDA together count as one method, at the lower of the two values. If they point in opposite directions, the methods disagree (A4.4)."""
    figures, enough = history.current, config()["equity"]["minimum_peers"]
    rate = exchange(history, intake)
    values: list[tuple[Decimal, dict[str, Decimal]]] = []
    facts: list[str] = []
    earned = figures.get("earnings_per_share")
    earned = in_price_currency(history, "earnings_per_share", earned, rate) if earned else None
    ratios = _usable_peers(history, "peer_pe")
    if len(ratios) >= enough and earned and earned.value > 0:
        marks = _quartiles([peer.value for peer in ratios.values()])
        values.append((marks["base"] * earned.value, {name: mark * earned.value for name, mark in marks.items()}))
        facts += [fact for peer in ratios.values() for fact in peer.facts] + list(earned.facts)
        out.ratios.append(make_ratio("PE", Fig(price.value / earned.value, earned.facts), name="P/E", formula="Price / diluted EPS", sets_level=False, notes=(f"Median of {len(ratios)} peers: {marks['base'].quantize(Decimal('0.1'))}x",)))
    shares, ebitda = _count(figures), base.leverage_ebitda
    ratios = _usable_peers(history, "peer_ev_ebitda")
    if len(ratios) >= enough and ebitda and ebitda.value > 0 and base.net_debt and shares and rate:
        marks = _quartiles([peer.value for peer in ratios.values()])
        others = plus(figures.get("minority_interests"), figures.get("preferred_shares"))
        between = base.net_debt.value + (others.value if others else ZERO) - (figures.get("associates").value if figures.get("associates") else ZERO)
        bridge = bridge_to_shares(figures, between, ZERO, rate.value)
        each = {name: bridge.per_share(mark * ebitda.value) for name, mark in marks.items()}
        values.append((each["base"], each))
        if bridge.shares_with_bonds and CONVERTIBLES_ONCE not in out.notes:
            out.notes.append(CONVERTIBLES_ONCE)
        lost = history.part_year_loss
        if lost and lost.value > 0 and base.basis == "unadjusted":  # The careful value decides, unless a source shows that the loss won't repeat
            other = bridge.per_share(marks["base"] * (ebitda.value + lost.value))
            out.ratios.append(make_ratio("VALUE", Fig(other, ebitda.facts + lost.facts), name="Value per share: EV/EBITDA with the non-cash loss added back", unit="currency", formula="Median EV/EBITDA of the peers x (EBITDA + the loss), less net debt, per share", variant="with the non-cash loss added back", sets_level=False,
                                         notes=("No source shows that this loss won't repeat, so the value without it added back decides",)))
        facts += [fact for peer in ratios.values() for fact in peer.facts] + list(ebitda.facts + base.net_debt.facts)
        own = (price.value * shares.value * rate.value + between) / ebitda.value
        out.ratios.append(make_ratio("EV_EBITDA", Fig(own, ebitda.facts + base.net_debt.facts), name="EV/EBITDA", formula="(Market cap + net debt + minority interests + preferred shares - associates) / EBITDA",
                                     sets_level=False, notes=(f"Median of {len(ratios)} peers: {marks['base'].quantize(Decimal('0.1'))}x",)))
    if not values:
        out.notes.append(f"Peer multiples can't be used: at least {enough} comparable peers are needed")
        return None
    if {standing(value, price.value) for value, _ in values} >= {"above", "below"}:
        out.caps_confidence.append("P/E and EV/EBITDA point in opposite directions")
        out.agree = False
    lower, cases = min(values, key=lambda pair: pair[0])
    if len(values) == 2 and abs(values[0][0] - values[1][0]) > lower.copy_abs() * config()["equity"]["above_price_by"]:
        money, two = out.price_currency or "", [f"{value.quantize(Decimal('0.01')):,}" for value, _ in values]
        out.explained.append(f"The P/E of the peers gives {money} {two[0]} a share, and their EV / EBITDA gives {money} {two[1]}. Both compare with the same companies, so they count as one method, and the lower value is used. "
                             "They differ because P/E starts from the profit after interest, tax and income from stakes in other companies, and EV / EBITDA from earnings before all of that, less net debt")
    return Method("Peer multiples", lower, tuple(dict.fromkeys(facts)), ("The lower of the values from P/E and EV/EBITDA is used",) if len(values) == 2 else (), cases)


def fair_price_to_book(history: History, intake: Intake, equity_cost: Fig | None, price: Fig, required: Decimal, out: Valuation) -> tuple[Method, Decimal, Decimal | None] | None:
    """Banks and insurers (A4.9): (ROE - g) / (cost of equity - g) x book value per share, with a 3-year average ROE without one-off gains, and a cost of equity of at least 8%."""
    rule = config()["equity"]
    steady, step = rule["fair_pb_growth"], rule["fair_pb_bear_bull_points"]
    years = history.full_years[:4]
    pairs = [(found, year) for index, year in enumerate(years[:3]) if (found := reported_roe(year, years[index + 1] if index + 1 < len(years) else None))]
    if not pairs and history.current.get("return_on_equity"):
        pairs = [(history.current.get("return_on_equity"), history.current)]
    reported, returns = [value for value, _ in pairs], [without_gains(value, year) or value for value, year in pairs]
    book = history.current.get("book_value_per_share")
    book = in_price_currency(history, "book_value_per_share", book, exchange(history, intake)) if book else None
    if not (returns and book and equity_cost):
        return None
    cost = max(equity_cost.value, rule["minimum_rate"])
    average = lambda values: sum((value.value for value in values), ZERO) / len(values)  # noqa: E731
    worth = lambda earned: (earned - steady) / (cost - steady) * book.value  # noqa: E731
    mean = average(returns)
    if mean <= steady:
        out.notes.append("Fair price-to-book can't be used, because ROE is 3% or less")
        return None
    facts = tuple(dict.fromkeys([*(fact for value in returns for fact in value.facts), *book.facts]))
    notes = (*book.notes, *dict.fromkeys(note for value in returns for note in value.notes), *(() if len(returns) == 3 else ("Fewer than three years of ROE were found",)), *(("The cost of equity is set to the 8% floor",) if cost > equity_cost.value else ()))
    cases = {"base": worth(mean), "bull": worth(mean + step)}
    bear = None
    if mean - step > steady:
        cases = {"bear": worth(mean - step), **cases}
        bear = yearly_return(cases["bear"], price.value, required)
    else:
        out.bear_failed = f"The bear case fails: with ROE 3 points lower, at {((mean - step) * 100).quantize(Decimal('0.1'))}%, fair price-to-book can't be worked out"
    if average(reported) != mean:
        out.ratios.append(make_ratio("VALUE", Fig(worth(average(reported)), facts), name="Value per share: fair price-to-book", unit="currency", formula="Fair price-to-book", variant="on reported ROE, with one-off gains", sets_level=False))
    method = Method("Fair price-to-book", worth(mean), facts, notes, cases)
    expected = yearly_return(method.value, price.value, required)
    if expected < rule["sell_below"] and history.said_yes("life_insurer"):
        _second_look_at_a_life_insurer(history, out, expected, price, required, lambda earned: worth(earned) if earned > steady else None)
    if embedded := history.current.get("embedded_value_per_share"):
        embedded = in_price_currency(history, "embedded_value_per_share", embedded, exchange(history, intake))
        if embedded and embedded.value > 0:
            out.ratios.append(make_ratio("PEV", Fig(price.value / embedded.value, embedded.facts, notes=embedded.notes), name="Price / embedded value", formula="Share price / embedded value per share", sets_level=False))
    return method, expected, bear


def _second_look_at_a_life_insurer(history: History, out: Valuation, expected: Decimal, price: Fig, required: Decimal, worth) -> None:
    """A4.9: the accounts leave most future profit on policies out of ROE. So the operating return that the insurer publishes is tried before a Sell. Hold at best."""
    years, earned = history.full_years[:4], []
    for index, year in enumerate(years[:3]):
        profit, now, before = year.get("insurer_operating_profit_after_tax"), ordinary_equity(year), ordinary_equity(years[index + 1]) if index + 1 < len(years) else None
        if profit and now:
            earned.append(profit / ((now + before) / 2 if before else now.noted("Closing equity used, because the opening balance wasn't found", estimate=True)))
        elif published := year.get("insurer_operating_return_on_equity"):
            earned.append(published.noted("The insurer's own published operating return on equity"))
    if len(earned) < 3:
        out.notes.append("The second look for a life insurer couldn't be run: three years of operating profit for ordinary shareholders weren't found")
        return
    mean = plus(*earned) / 3
    value = worth(mean.value)
    if value is None:
        return
    result = yearly_return(value, price.value, required)
    percent = lambda rate: f"{(rate * 100).quantize(Decimal('0.1'))}%"  # noqa: E731
    out.ratios += [make_ratio("VALUE", Fig(value, mean.facts, mean.estimate, mean.notes), name="Value per share: fair price-to-book", unit="currency", formula="Fair price-to-book", variant="on operating return on equity", sets_level=False),
                   make_ratio("SECOND_RETURN", Fig(result, mean.facts, mean.estimate), name="Expected yearly return, second look", unit="percent", formula="Fair price-to-book on operating return on equity", sets_level=False)]
    if result >= config()["equity"]["sell_below"]:
        out.second_look = f"This is a life insurer. On reported return on equity the result is {percent(expected)} a year. On its operating return on equity of {percent(mean.value)} it is {percent(result)}, so the core test isn't failed, and the best decision is Hold"
        out.caps_confidence.append("The decision rests on the second look for life insurers")


def peer_book_method(history: History, intake: Intake) -> Method | None:
    peers, book = _usable_peers(history, "peer_price_to_book"), history.current.get("book_value_per_share")
    book = in_price_currency(history, "book_value_per_share", book, exchange(history, intake)) if book else None
    if len(peers) < config()["equity"]["minimum_peers"] or book is None:
        return None
    marks = _quartiles([peer.value for peer in peers.values()])
    return Method("Peer price-to-book", marks["base"] * book.value, tuple(fact for peer in peers.values() for fact in peer.facts) + book.facts, book.notes, {name: mark * book.value for name, mark in marks.items()})


def target_price(history: History, intake: Intake, out: Valuation, returns: dict[str, Decimal], required: Decimal, *, suspended: bool) -> dict[str, Any]:
    """The 12-month target price of A4.7, or the reason why there is none. It never changes the decision."""
    text = lambda value: format(value.quantize(Decimal("0.01")), "f")  # noqa: E731
    why = "At a public offer, the value is shown against the offer price instead" if intake.public_offer else "Trading is suspended" if suspended else "Fewer than two valuation methods could be used" if len(out.methods) < config()["equity"]["minimum_methods"] else None
    if why:
        return {"kind": "none", "reason": why}
    price = out.price.value
    dividend = Fig(D(intake.expected_dividends)) if intake.expected_dividends else None
    if dividend is None and (stored := history.current.get("dividend_per_share")):
        dividend = in_price_currency(history, "dividend_per_share", stored, exchange(history, intake))
    paid = dividend.value if dividend else ZERO

    def target(method: Method, value: Decimal | None = None) -> Decimal:
        result = returns[method.name] if value is None else yearly_return(value, price, required)
        return max(ZERO, price * (1 + result) - paid)

    stands = {method.name: standing(method.value, price) == "above" for method in out.methods}
    leading = next((method for method in out.methods if method.name == out.source), out.methods[0])
    if any(stands.values()) and not all(stands.values()):
        ends = sorted(target(method) for method in out.methods)
        found = {"kind": "range", "low": text(ends[0]), "high": text(ends[-1]), "reason": "One method gives a value above today's price and another doesn't, so there is no single target"}
        points = [ends[0], ends[-1]]
    else:
        chosen = min(out.methods, key=lambda method: method.value) if all(stands.values()) else leading
        points = [target(chosen)]
        found = {"kind": "single", "price": text(points[0]), "method": chosen.name, "cases": {name: text(target(chosen, value)) for name, value in ({**chosen.cases, "base": chosen.value} if chosen.cases else {}).items() if name in ("bear", "base", "bull")}}
    return {**found, "currency": out.price_currency or None, "price_date": str(out.price_date) if out.price_date else None, "difference": [format((point / price - 1).quantize(Decimal("0.0001")), "f") for point in points],
            "dividends": text(paid) if dividend else None, "note": "An estimate, not a proven forecast" + ("" if dividend else ". Dividends weren't found, so none are taken off")}


def _at_unchecked_rate(history: History, intake: Intake, base: Base, price: Fig, rate: Decimal, out: Valuation, *, financial: bool) -> None:
    """The same method at the cost of equity that stands only on web pages. The 8% floor can make a share look too cheap, so the reader sees both. It never counts."""
    cost, apart = Fig(rate, (), True), Valuation()
    required = max(rate, config()["equity"]["minimum_rate"])
    found = fair_price_to_book(history, intake, cost, price, required, apart) if financial else dcf_method(history, intake, base, price, cost, required, apart)
    if found is None:
        return
    method = found[0]
    out.unchecked = {"method": method.name, "cost_of_equity": format(rate, "f"), "value": format(method.value, "f"), "yearly_return": format(found[1], "f")}
    _add_value(out, make_ratio("VALUE", Fig(method.value, method.facts, True), name=f"Value per share: {method.name.lower()}", unit="currency", formula=method.name, variant="at an unchecked cost of equity", sets_level=False,
                               notes=(f"At a cost of equity of {(rate * 100).quantize(Decimal('0.1'))}%, from web pages that nobody has checked. It is only shown, and it never counts in the result",)))


def _why_no_value(history: History, intake: Intake, base: Base, equity_cost: Fig | None, *, financial: bool) -> str:
    """Which figures the valuation still needs, in one sentence for the first line of a report."""
    get = history.current.get
    if financial:
        needed = {"its return on equity": get("return_on_equity") or any(year.get("return_on_equity") for year in history.full_years), "its book value per share": get("book_value_per_share"), "the cost of equity": equity_cost}
    else:
        needed = {"a cash flow to start from": starting_cash(history)[0] or _free_cash(history.current), "the number of shares": get("shares_diluted") or get("shares_outstanding"), "the company's debt": base.borrowings, "its cash": base.cash,
                  "its sales of two years": get("revenue") and history.before and history.before.get("revenue")}
    missing = [name for name, found in needed.items() if not found]
    if not missing:
        cash = None if financial else starting_cash(history)[0]
        why = "its return on equity is 3% or less" if financial else "its cash flow is negative" if cash is None or cash.value <= 0 else "its figures don't fit our recipe"
        return f"The shares can't be valued with our method, because {why}"
    listed = missing[0] if len(missing) == 1 else f"{', '.join(missing[:-1])} and {missing[-1]}"
    return f"The shares can't be valued, because {listed} {'was' if len(missing) == 1 else 'were'}n't found"


def value_shares(history: History, intake: Intake, *, financial: bool = False, suspended: bool = False, unchecked_rate: Decimal | None = None) -> Valuation:
    figures, rule = history.current, config()["equity"]
    out = Valuation(price=share_price(figures, intake), agree=True, price_currency=price_currency(history, intake), price_date=price_day(history, intake), price_given=bool(intake.share_price))
    if out.price is None or out.price.value <= 0:
        out.missing.append("Share price at the cut-off date")
        out.price, out.agree = None, False
        out.target = {"kind": "none", "reason": "No usable share price was found"}
        return out
    price, base, equity_cost = out.price, clean_base(figures, history), cost_of_equity(history, intake)
    floor = rule["minimum_rate"]
    out.required_return = max(equity_cost.value, floor) if equity_cost else floor
    out.required_is_estimate = equity_cost is None
    if equity_cost is None:
        out.notes.append(f"Cost of equity not found, so the {(floor * 100).normalize():f}% floor is used as an estimate")
    required = out.required_return

    candidates: list[tuple[Method, Decimal, Decimal | None]] = []
    if intake.targets:
        cases = {name: getattr(intake.targets, name) for name in ("bull", "base", "bear")}
        pairs = [(D(case.price), D(case.probability)) for case in cases.values()]
        dividends, years = D(intake.expected_dividends or "0"), _holding_years(intake) or ONE
        expected = scenario_return(pairs, dividends, price.value, years)
        bear = annualise((D(cases["bear"].price) + dividends) / price.value - 1 - rule["trading_cost"], years)
        weighted = sum((target * chance for target, chance in pairs), ZERO)
        notes = ["Target prices and probabilities are the user's own judgement"]
        if intake.expected_dividends is None:
            notes.append("No expected dividends were given, so none are included")
        if _holding_years(intake) is None:
            notes.append("No holding period was given, so one year is assumed" if intake.holding_years is None else f"A holding period of {intake.holding_years} years can't be used, so one year is assumed")
        candidates.append((Method("User target prices", weighted, price.facts, tuple(notes), {name: D(cases[name].price) for name in ("bear", "base", "bull")}), expected, bear))
    if financial:
        if found := fair_price_to_book(history, intake, equity_cost, price, required, out):
            candidates.append(found)
        if peers := peer_book_method(history, intake):
            candidates.append((peers, yearly_return(peers.value, price.value, required), None))
    else:
        if found := dcf_method(history, intake, base, price, equity_cost, required, out):
            candidates.append(found)
        if peers := peer_method(history, intake, base, price, out):
            candidates.append((peers, yearly_return(peers.value, price.value, required), None))

    if equity_cost is None and unchecked_rate:
        _at_unchecked_rate(history, intake, base, price, unchecked_rate, out, financial=financial)
    unknown_rate = exchange(history, intake) is None
    if unknown_rate:
        out.notes.append(f"Not found: {missing_rate(history, intake)}. The accounts can't be compared with the share price without it")
    out.methods = [method for method, _, _ in candidates]
    out.yearly = [] if unknown_rate else yearly_tables(out, intake, required, suspended=suspended)
    out.target = target_price(history, intake, out, {method.name: result for method, result, _ in candidates}, required, suspended=suspended)
    # Peer multiples are only ever the second check. They don't set the expected return by themselves.
    leading = next((candidate for candidate in candidates if candidate[0].name in ("User target prices", "Discounted cash flow", "Fair price-to-book")), None)
    if leading is None:
        out.agree = False
        if unknown_rate:
            out.missing.append(missing_rate(history, intake))
            return out
        if out.methods:  # Peers alone never fail the core test. The row for fewer than two methods applies (A4.7)
            out.notes.append("Only peer multiples could be used, so the expected return can't be worked out")
            _list_values(out)
            return out
        out.missing.append(_why_no_value(history, intake, base, equity_cost, financial=financial))
        return out
    out.source, out.expected_return, out.bear_return = leading[0].name, leading[1], leading[2]
    out.target = target_price(history, intake, out, {method.name: result for method, result, _ in candidates}, required, suspended=suspended)
    stands = {standing(method.value, price.value) for method in out.methods}
    if stands != {"above"}:  # Only methods that are all above the price agree
        out.agree = False
    if stands >= {"above", "below"}:
        out.caps_confidence.append("The valuation methods disagree on whether the share is worth more than today's price")
    if len(out.methods) < rule["minimum_methods"]:
        out.agree = False
    _list_values(out)
    out.ratios.append(make_ratio("RETURN", Fig(out.expected_return, leading[0].facts, False, leading[0].notes), name="Expected yearly return after trading costs", unit="percent", formula=f"{leading[0].name}, less 0.217% for buying and selling", sets_level=False))
    out.ratios.append(make_ratio("REQUIRED_RETURN", Fig(required, equity_cost.facts if equity_cost else (), equity_cost is None, equity_cost.notes if equity_cost else ()), name="Required yearly return", unit="percent", formula="Cost of equity, never below 8%", sets_level=False))
    if out.bear_return is not None:
        out.ratios.append(make_ratio("BEAR_RETURN", Fig(out.bear_return, leading[0].facts), name="Bear-case yearly return", unit="percent", formula=leading[0].name, sets_level=False))
    return out


def _add_value(out: Valuation, made: Ratio) -> None:
    """Like the price, not like the accounts. A live report called a value in Hong Kong dollars "RMB 864.40"."""
    out.ratios.append(made.model_copy(update={"display": f"{out.price_currency} {made.display}", "notes": [f"In {out.price_currency} a share, like the share price", *made.notes]}) if out.price_currency else made)


def _list_values(out: Valuation) -> None:
    for method in out.methods:
        _add_value(out, make_ratio("VALUE", Fig(method.value, method.facts, False, method.notes), name=f"Value per share: {method.name.lower()}", unit="currency", formula=method.name, variant=method.name, sets_level=False))
