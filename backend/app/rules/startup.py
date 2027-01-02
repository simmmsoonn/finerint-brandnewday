"""S1 to S9, M1 to M4 and round terms (Finance Reference A5.2, A5.3)."""
from __future__ import annotations

from decimal import Decimal

from ..schemas import Intake, Ratio
from .figures import D, Fig, Figures, History, plus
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

    revenue = get("revenue")
    no_revenue = revenue is not None and revenue.value == 0
    retailer = (intake.sector or "").lower() in ("retail", "retailer", "e-commerce retailer")
    before_revenue = {"result": NOT_MEANINGFUL, "notes": ("The company has no revenue yet",)}
    own_goods = {"result": NOT_MEANINGFUL, "notes": ("Doesn't apply to retailers that sell their own goods",)}

    spend, added = get("net_burn_period") or (burn * 12 if burn else None), get("new_recurring_revenue_period")
    if no_revenue or retailer:
        add("S2", None, **(before_revenue if no_revenue else own_goods))
    elif spend and added and added.value <= 0:
        add("S2", None, result=NOT_MEANINGFUL, level="high" if spend.value > 0 else None, inputs=added.facts, notes=("Recurring revenue didn't grow",))
    else:
        add("S2", spend / added if spend and added else None)

    marketing, won = get("sales_marketing_spend"), get("new_customers")
    margin, monthly, churn = get("gross_margin"), get("monthly_revenue_per_customer"), get("monthly_churn")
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
            add("S3", lifetime / cac if lifetime and cac and cac.value > 0 else None)
            payback = monthly * margin if monthly and margin else None
            add("S4", cac / payback if cac and payback and payback.value > 0 else None)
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
    ratios.extend(round_terms(figures, intake))
    return ratios


def round_terms(figures: Figures, intake: Intake) -> list[Ratio]:
    """Post-money, the new investor's share, and what an earlier 100% becomes after the round."""
    before = figures.get("pre_money_valuation") or (Fig(D(intake.pre_money_valuation)) if intake.pre_money_valuation else None)
    new = figures.get("new_investment") or (Fig(D(intake.proposed_amount)) if intake.proposed_amount else None)
    if before is None or new is None or before.value < 0 or new.value < 0 or before.value + new.value == 0:
        return []  # A valuation or an investment can't be negative, so one was misread
    pool = figures.get("option_pool_new") or (Fig(D(intake.new_option_pool)) if intake.new_option_pool else None)
    after = plus(before, new)
    share = new / after
    kept = Fig(Decimal(1)) - share - (pool or ZERO)
    make = lambda code, name, value, unit, formula: make_ratio(code, value, name=name, unit=unit, formula=formula, sets_level=False)  # noqa: E731
    return [make("POST_MONEY", "Post-money valuation", after, "currency", "Pre-money + new investment"),
            make("INVESTOR_SHARE", "New investor's share", share, "percent", "New investment / post-money"),
            make("EARLIER_HOLDERS", "Share left for earlier holders", kept, "percent", "1 - new investor share - new option pool")]


def note_conversion_price(round_price: Decimal, discount: Decimal, valuation_cap: Decimal, fully_diluted: Decimal) -> Decimal:
    return min(round_price * (1 - discount), valuation_cap / fully_diluted)


def preference_payout(preference: Decimal, share: Decimal, exit_value: Decimal, left: Decimal | None = None) -> Decimal:
    """left: the money left after debt and senior preferences. A holder never gets more than that (A5.3)."""
    payout = max(preference, share * exit_value)
    return payout if left is None else min(payout, max(ZERO, left))
