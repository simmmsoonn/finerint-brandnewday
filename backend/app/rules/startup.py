"""S1 to S9, M1 to M4 and round terms (Finance Reference A5.2, A5.3)."""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from ..schemas import Intake, Ratio
from .figures import D, Fig, Figures, History, into_accounts, is_in_sector, plus
from .levels import NOT_MEANINGFUL, grade, make_ratio

ZERO = Decimal(0)


def free_cash(figures: Figures) -> Fig | None:
    """Without restricted cash, clients' money or customers' prepaid money."""
    cash = figures.get("cash_balance") or figures.get("cash_unrestricted")
    if cash is None:
        return None
    for item in ("client_money", "customer_prepayments", *(("cash_restricted",) if "cash_balance" in figures else ())):
        if part := figures.get(item):
            cash = cash - part
    return cash


def monthly_burn(figures: Figures) -> Fig | None:
    if burn := figures.get("monthly_net_burn"):
        return burn
    cash, capex = figures.get("operating_cash_flow"), figures.get("capital_spending")
    if cash:
        used = capex - cash if capex else (cash * -1).noted("Capital spending not found, so not included")
        return used / 12
    if loss := figures.get("net_profit"):
        return (loss * -1 / 12).noted("Net loss used as burn, because cash flow wasn't found", estimate=True)
    return None


def _months(span: tuple) -> Decimal:
    return Decimal(round((span[1] - span[0]).days / Decimal("30.4375")))


def same_length(history: History, cost: Fig | None, cost_item: str, gained: Fig | None, gained_item: str) -> tuple[Fig | None, str | None]:
    """The cost over the same months as what it brought in. A year of spending beside one quarter of new sales showed 4x instead of 1x.

    Returns (the cost, None), or (None, why the two can't be compared).
    """
    one, two = history.spans.get(cost_item), history.spans.get(gained_item)
    if cost is None or gained is None or one is None or two is None or abs((one[0] - two[0]).days) <= 16 and abs((one[1] - two[1]).days) <= 16:
        return cost, None
    spent, won = _months(one), _months(two)
    inside = one[0] <= two[0] and two[1] <= one[1]
    if not inside or spent <= 0 or won <= 0:
        return None, f"{cost_item.replace('_', ' ')} covers {one[0]} to {one[1]} and {gained_item.replace('_', ' ')} covers {two[0]} to {two[1]}, so they can't be compared"
    return (cost * won / spent).noted(f"{cost_item.replace('_', ' ')} covers {spent} months and {gained_item.replace('_', ' ')} only {won}, so {won} average months of it are used", estimate=True), None


def startup_ratios(history: History, intake: Intake) -> list[Ratio]:
    figures, before = history.current, history.before or Figures()
    get, period = figures.get, figures.label
    ratios: list[Ratio] = []

    def add(code: str, value: Fig | None, **rest) -> None:
        ratios.append(make_ratio(code, value, period=period, **rest))

    cash, burn = free_cash(figures), monthly_burn(figures)
    if burn and burn.value <= 0:
        add("S1", None, result=NOT_MEANINGFUL, inputs=burn.facts, notes=("The company isn't burning cash",))
    elif cash and burn and cash.value <= 0:
        add("S1", None, result=NOT_MEANINGFUL, level="high", inputs=cash.facts + burn.facts, notes=("No freely usable cash is left, and the company burns cash",))
    else:
        add("S1", cash / burn if cash and burn else None)
        quarter = get("recent_quarter_net_burn")
        if cash and burn and quarter and quarter.value / 3 > burn.value:  # Spending is rising, so the average of the year shows too many months (A5.2)
            lately = cash / (quarter / 3)
            average = ratios.pop()
            add("S1", lately.noted(f"At the spending of the last three months. At the average of the whole period it would be {average.display}"))
            ratios.append(make_ratio("S1", cash / burn, period=period, variant="at the average of the whole period", sets_level=False))

    revenue = get("revenue")
    no_revenue = revenue is not None and revenue.value == 0
    retailer = is_in_sector(intake.sector, "retailer")
    before_revenue = {"result": NOT_MEANINGFUL, "notes": ("The company has no revenue yet",)}
    own_goods = {"result": NOT_MEANINGFUL, "notes": ("Doesn't apply to retailers that sell their own goods",)}

    added = get("new_recurring_revenue_period")
    spend, apart = same_length(history, get("net_burn_period"), "net_burn_period", added, "new_recurring_revenue_period")
    if get("net_burn_period") is None and burn:
        months = _months(history.spans["new_recurring_revenue_period"]) if "new_recurring_revenue_period" in history.spans else Decimal(12)
        spend = burn * months
    if no_revenue or retailer:
        add("S2", None, **(before_revenue if no_revenue else own_goods))
    elif spend and added and added.value <= 0:
        add("S2", None, result=NOT_MEANINGFUL, level="high" if spend.value > 0 else None, inputs=added.facts, notes=("Recurring revenue didn't grow",))
    else:
        add("S2", spend / added if spend and added else None, notes=(apart,) if apart else ())

    won = get("new_customers")
    marketing, unlike = same_length(history, get("sales_marketing_spend"), "sales_marketing_spend", won, "new_customers")
    margin, monthly, churn = get("gross_margin"), get("monthly_revenue_per_customer"), get("monthly_churn")
    if churn is None and (yearly := get("yearly_churn")) and 0 <= yearly.value < 1:
        churn = replace(yearly, value=1 - (1 - yearly.value) ** (Decimal(1) / 12)).noted(f"Worked out from {(yearly.value * 100).normalize():f}% a year")
    if margin is None and revenue and get("cost_of_sales") and revenue.value > 0:
        margin = (revenue - get("cost_of_sales")) / revenue
    cac = marketing / won if marketing and won and won.value > 0 else None
    if no_revenue:
        add("S3", None, **before_revenue)
        add("S4", None, **before_revenue)
        add("S5", None, **before_revenue)
    else:
        if margin and margin.value <= 0:  # Each customer loses money (A5.2)
            nothing_earned = {"result": NOT_MEANINGFUL, "inputs": margin.facts, "notes": ("Gross margin is zero or negative",)}
            add("S3", None, level="high", **nothing_earned)
            add("S4", None, **nothing_earned)
        else:
            lifetime = monthly * margin / churn if monthly and margin and churn and churn.value > 0 else None
            add("S3", lifetime / cac if lifetime and cac and cac.value > 0 else None, notes=(unlike,) if unlike else ())
            payback = monthly * margin if monthly and margin else None
            add("S4", cac / payback if cac and payback and payback.value > 0 else None, notes=(unlike,) if unlike else ())
        share = get("largest_customer_share") or (get("largest_customer_revenue") / revenue if get("largest_customer_revenue") and revenue and revenue.value > 0 else None)
        add("S5", share)
    committed = get("fixed_commitments")
    if committed and committed.value > 0 and cash and cash.value <= 0:
        add("S6", None, result=NOT_MEANINGFUL, level="high", inputs=committed.facts + cash.facts, notes=("No freely usable cash is left, so this counts as above 3.0x",))
    else:
        add("S6", committed / cash if committed and cash and cash.value > 0 else None)
    one_off = get("one_off_revenue")
    add("S7", get("one_off_share") or (one_off / revenue if one_off and revenue and revenue.value > 0 else None))

    # S8 reads paying customers together with gross margin.
    customers, old_customers = get("paying_customers"), before.get("paying_customers")
    old_margin = before.get("gross_margin")
    if old_margin is None and before.get("revenue") and before.get("cost_of_sales") and before.get("revenue").value > 0:
        old_margin = (before.get("revenue") - before.get("cost_of_sales")) / before.get("revenue")
    if customers and old_customers and old_customers.value > 0 and margin and old_margin:
        change = (customers - old_customers) / old_customers
        fewer, thinner = change.value < 0, margin.value < old_margin.value
        if thinner and grade("S8", change.value) == "high":
            level = "high"
        else:
            level = "warning" if fewer or thinner else "healthy"
        add("S8", change, level=level, inputs=margin.facts + old_margin.facts, notes=(f"Gross margin {'fell' if thinner else 'did not fall'}",))
    else:
        add("S8", None)

    # S9: the latest quarter against the same quarter last year. Never High.
    quarter, year_ago = get("quarter_revenue"), get("quarter_revenue_prior_year")
    if no_revenue or (quarter and year_ago and year_ago.value <= 0):
        add("S9", None, **(before_revenue if no_revenue else {"result": NOT_MEANINGFUL, "notes": ("There were no sales in the same quarter last year",)}))
    else:
        add("S9", (quarter - year_ago) / year_ago if quarter and year_ago else None)

    sales, asked, matched, bought, again = (get(name) for name in ("platform_sales_value", "requests_total", "requests_matched", "purchases_total", "purchases_repeat"))
    marketplace = any((sales, asked, bought))
    for code, top, bottom in (("M1", revenue, sales), ("M2", matched, asked), ("M3", again, bought)):
        if retailer:
            add(code, None, **own_goods)
        elif marketplace:
            add(code, None, **before_revenue) if no_revenue else add(code, top / bottom if top and bottom and bottom.value > 0 else None)
    if no_revenue:
        add("M4", None, **before_revenue)
    elif marketplace or retailer or get("margin_per_transaction"):
        add("M4", get("margin_per_transaction"))
    ratios.extend(round_terms(figures, intake, history))
    return ratios


def round_terms(figures: Figures, intake: Intake, history: History | None = None) -> list[Ratio]:
    """Post-money, the new investor's share, and what an earlier 100% becomes after the round.

    Notes from earlier rounds turn into shares at the lower of the discounted price and their cap, and make everybody's share smaller.
    """
    make = lambda code, name, value, unit, formula, **rest: make_ratio(code, value, name=name, unit=unit, formula=formula, sets_level=False, **rest)  # noqa: E731
    problems: list[str] = []

    def nothing(*why: str) -> list[Ratio]:
        return [make("INVESTOR_SHARE", "New investor's share", None, "percent", "New investment / post-money", result=NOT_MEANINGFUL if why else None, notes=why)]

    def term(item: str, given: str | None) -> Fig | None:
        """The document's figure, or else the form's, in the currency of the accounts. Two currencies are never mixed."""
        if found := figures.get(item):
            return found
        if not given:
            return None
        held = [figures.get(other) for other in ("pre_money_valuation", "new_investment", "earlier_notes", "earlier_notes_cap")]
        if history is None or not figures.currency or not any(held):
            return Fig(D(given))  # Every amount comes from the form, so they share one currency
        rate = into_accounts(history, intake.currency, None)
        if rate is None:
            problems.append(f"One amount of the round is in {figures.currency} and the other from the form, {f'in {intake.currency}, without an exchange rate' if intake.currency else 'which names no currency'}")
            return None
        return rate * D(given)

    before, new = term("pre_money_valuation", intake.pre_money_valuation), term("new_investment", intake.proposed_amount)
    if problems:
        return nothing(*dict.fromkeys(problems))
    if before is None or new is None or before.value < 0 or new.value < 0 or before.value + new.value == 0:
        return []  # A valuation or an investment can't be negative, so one was misread
    made = _price_to_sales(before, figures, history, make)
    pool = figures.get("option_pool_new") or (Fig(D(intake.new_option_pool)) if intake.new_option_pool else None)
    after, notes = plus(before, new), figures.get("earlier_notes")
    formula, kept_formula, extra = "New investment / post-money", "1 - new investor share - new option pool", []
    share, converted = new / after, Fig(ZERO)
    if notes and notes.value > 0:
        discount, cap = figures.get("earlier_notes_discount"), figures.get("earlier_notes_cap")
        if before.value == 0 or not (discount or cap):
            return [*made, make("POST_MONEY", "Post-money valuation", after, "currency", "Pre-money + new investment"),
                    *nothing("Earlier notes turn into shares in this round, and their discount or valuation cap isn't known, so the shares after the round can't be worked out")]
        prices = [before * (Decimal(1) - discount.value) if discount else None, cap]
        basis = min((price for price in prices if price), key=lambda price: price.value)  # The valuation at which the notes convert
        if basis.value <= 0:
            return nothing("The terms of the earlier notes don't make sense together")
        # Every earlier share counts as one part of the pre-money value
        new_parts, note_parts = new / before, notes / basis
        whole = new_parts + note_parts + 1
        share, converted = new_parts / whole, note_parts / whole
        after = before * whole.value
        formula, kept_formula = "New shares / all shares, with the earlier notes turned into shares", "1 - new investor share - holders of the earlier notes - new option pool"
        extra = [make("NOTE_HOLDERS", "Share of the holders of earlier notes", converted, "percent", "Shares from the notes / all shares")]
        share = share.noted("The pre-money valuation is taken as the value before the earlier notes turn into shares")
    kept = Fig(Decimal(1)) - share - converted - (pool or ZERO)
    if not 0 <= share.value <= 1 or kept.value < 0 or (pool and not 0 <= pool.value < 1):  # An option pool of 20 read as 2,000% gave the founders less than nothing
        return nothing("The shares after the round don't add up to 100%, so one of the terms was misread. Check the size of the option pool")
    return [*made, make("POST_MONEY", "Post-money valuation", after, "currency", "Pre-money + new investment" + (" + the earlier notes as shares" if extra else "")),
            make("INVESTOR_SHARE", "New investor's share", share, "percent", formula), *extra,
            make("EARLIER_HOLDERS", "Share left for earlier holders", kept, "percent", kept_formula)]


def _price_to_sales(valuation: Fig, figures: Figures, history: History | None, make) -> list[Ratio]:
    """What an investor pays for each dollar of yearly sales. A very high number isn't wrong, but it needs a reason."""
    sales, name, formula = figures.get("revenue"), "Valuation to yearly sales", "Pre-money valuation / yearly sales"
    if sales is None:
        return []
    if sales.value <= 0:
        return [make("VALUE_TO_SALES", name, None, "x", formula, result=NOT_MEANINGFUL, notes=("The company has no sales yet",))]
    span = (history.spans if history else {}).get("revenue")
    months = _months(span) if span else Decimal(12)
    if 0 < months < 11:
        sales = (sales * (Decimal(12) / months)).noted(f"Sales of {months.normalize():f} months are turned into a year", estimate=True)
    return [make("VALUE_TO_SALES", name, valuation / sales, "x", formula)]


def note_conversion_price(round_price: Decimal, discount: Decimal, valuation_cap: Decimal, fully_diluted: Decimal) -> Decimal:
    return min(round_price * (1 - discount), valuation_cap / fully_diluted)


def preference_payout(preference: Decimal, share: Decimal, exit_value: Decimal, left: Decimal | None = None) -> Decimal:
    """left: the money left after debt and senior preferences. A holder never gets more than that (A5.3)."""
    payout = max(preference, share * exit_value)
    return payout if left is None else min(payout, max(ZERO, left))
