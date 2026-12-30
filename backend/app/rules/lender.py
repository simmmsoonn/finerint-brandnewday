"""L1 to L18, the stress test and loan covenants (Finance Reference A3.2 to A3.5, A13.4)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from ..schemas import Ratio
from ..settings import config
from .figures import Fig, Figures, History, lowest, plus
from .levels import NOT_MEANINGFUL, cap, grade, make_ratio

ZERO = Decimal(0)
ON_DEMAND = "if the bank asks for everything"  # The second L17 of A3.3


@dataclass
class Base:
    """The clean base figures of A3.2, with their estimates labelled."""
    ebitda: Fig | None = None
    basis: str = "unadjusted"
    other_ebitda: Fig | None = None  # The basis that doesn't set the level, shown beside it
    ebit: Fig | None = None
    interest: Fig | None = None
    tax: Fig | None = None
    maintenance: Fig | None = None
    principal: Fig | None = None
    borrowings: Fig | None = None
    total_debt: Fig | None = None  # With leases
    net_debt: Fig | None = None  # With leases
    debt_due: Fig | None = None  # On the agreed schedule, with leases due in 12 months
    on_demand: Fig | None = None  # What a bank could also call back at once, on top of debt_due
    cash: Fig | None = None
    lines: Fig | None = None
    unproven_lines: Fig | None = None
    capex: Fig | None = None
    payouts: Fig | None = None
    cash_for_debt: Fig | None = None  # SME bank-statement estimate (A3.11)
    floating: Fig | None = None
    customer_profit: Fig | None = None
    notes: list[str] = field(default_factory=list)


def total_borrowings(figures: Figures) -> tuple[Fig | None, Fig | None, Fig | None]:
    """Short-term, long-term and total debt. The stated totals are checked against their parts and against the company's own total.

    A balance sheet line for borrowings alone leaves out finance leases and convertible bonds, which would hide debt. So the
    larger figure wins, and the note says why.
    """
    def side(total: str, line: str, *others: str) -> Fig | None:
        stated, main = figures.get(total), figures.get(line)
        parts = [figures.get(name) for name in others if figures.get(name)]
        built = plus(main or stated, *parts) if parts and (main or stated) else main
        if stated is None:
            return built.noted(f"{total.replace('_', ' ').capitalize()} added up from its balance sheet lines") if built else None
        # A stated total already holds its parts. If it is the same as the borrowings line alone, it doesn't.
        alone = main is not None and stated.value == main.value
        if built and parts and main is not None and (alone or stated.value < built.value * (1 - _ROUNDING)):
            return built.noted(f"{total.replace('_', ' ').capitalize()} leaves out leases or bonds, so its parts are added up instead")
        return stated

    def holds_everything(total: str, line: str, *others: str) -> bool:
        """False if a "total" is no more than the borrowings line, although there are leases or bonds as well."""
        stated, main = figures.get(total), figures.get(line)
        extras = any(figures.get(name) and figures.get(name).value > 0 for name in others)
        return stated is not None and (main is None or stated.value > main.value or (not extras and stated.value == main.value))

    now = ("short_term_debt", "short_term_borrowings", "finance_leases_current", "convertible_bonds_current")
    later = ("long_term_debt", "long_term_borrowings", "finance_leases_noncurrent", "convertible_bonds_noncurrent")
    reported = figures.get("total_debt_reported")
    if reported and holds_everything(*now) and holds_everything(*later):
        stated = figures.get("short_term_debt") + figures.get("long_term_debt")
        if abs(stated.value - reported.value) <= reported.value * _ROUNDING:
            # Three of the company's own totals agree, so nothing is missing and nothing is counted twice.
            return figures.get("short_term_debt"), figures.get("long_term_debt"), stated
    short, long = side(*now), side(*later)
    total = plus(short, long) if short and long else None
    if reported and total and total.value > reported.value * (1 + _ROUNDING):
        total = total.noted("The parts add up to more than the company's own total debt. Either that total leaves something out, or a part is counted twice")
    if reported and (total is None or total.value < reported.value * (1 - _ROUNDING)):
        return short, long, reported.noted("The company's own total debt is used, because the parts that were found add up to less" if total else "The company's own total debt is used")
    return short, long, total


# 46,210.5 against 46,210.4 is rounding. Anything above 0.1% is a missing part.
_ROUNDING = config()["compare"]["debt_parts_tolerance"]


def agreed_schedule(figures: Figures, short: Fig | None, *, broken: bool) -> tuple[Fig | None, Fig | None]:
    """Debt due in 12 months on the agreed schedule, and what the bank could also call back at once (A3.3).

    Accounts show the whole of a loan with a "repayable on demand" clause as due now. The full amount counts only if its
    schedule isn't known, or if the borrower has missed a payment or broken a loan condition.
    """
    loans, later, scheduled = figures.get("debt_repayable_on_demand"), figures.get("on_demand_due_after_12m"), figures.get("principal_due_12m")
    if short is None or (loans is None and later is None):
        return short, None
    if broken:
        return short.noted("Loans that the bank can call back at any time count in full, because a payment was missed or a loan condition was broken"), None
    if later is None and scheduled:
        later = short - scheduled  # The schedule for all debt is known, so the rest is there only because of the clause
    if later is None:
        return short.noted("Loans that the bank can call back at any time count in full, because their repayment schedule isn't known"), None
    moved = lowest(lowest(later, loans) if loans else later, short)
    if moved.value <= 0:
        return short, None
    return (short - moved).noted("Loans that the bank can call back at any time are counted on their agreed schedule"), moved


def clean_base(figures: Figures, history: History | None = None, *, seasonal: bool = False, stopped: bool = False, broken: bool = False) -> Base:
    get = figures.get
    base = Base()

    # EBITDA (A3.2, TECH_SPEC 7.1): adjusted sets the level only if its adjustments are published.
    operating = figures.first("operating_profit", "ebit")
    base.ebit = figures.first("ebit", "operating_profit")
    unadjusted = operating + get("depreciation_amortisation") if operating and get("depreciation_amortisation") else None
    if unadjusted and (income := get("interest_income")):
        unadjusted = (unadjusted - income).noted("Interest income taken out of EBITDA")
        base.ebit = base.ebit - income
    adjusted = get("adjusted_ebitda")
    if lease_cost := get("operating_lease_cost_in_ebitda"):
        note = "Operating lease cost added back, because lease liabilities are counted as debt (US GAAP)"
        adjusted = (adjusted + lease_cost).noted(note) if adjusted else None
        unadjusted = (unadjusted + lease_cost).noted(note) if unadjusted else None
    published = history is not None and history.said_yes("ebitda_adjustments_published")
    if adjusted and (published or unadjusted is None):
        base.ebitda, base.basis, base.other_ebitda = adjusted, "adjusted", unadjusted
        if not published:
            base.ebitda = adjusted.noted("Adjusted EBITDA is used because operating profit wasn't found. Its adjustments weren't checked")
    else:
        base.ebitda, base.basis, base.other_ebitda = unadjusted, "unadjusted", adjusted
    if stopped:
        base.ebitda = Fig(ZERO, (), True, ("The business was stopped after the accounts and no current figure was found, so EBITDA is set to zero",))
        base.other_ebitda = None

    if interest := get("interest_expense"):
        capitalised = get("interest_capitalised")
        base.interest = interest + capitalised if capitalised else interest.noted("Capitalised interest not found, so not included")
    base.tax, expense = get("cash_tax"), get("income_tax_expense")
    if base.tax is None and expense:
        base.tax = expense.noted("Tax expense used, because tax paid wasn't found", estimate=True)
        if expense.value < 0:  # Not cash that can repay a loan
            base.tax = replace(base.tax, value=ZERO).noted("The company booked a tax credit. It isn't counted as cash, so tax is zero")
    capex, depreciation = get("capital_spending"), get("depreciation_amortisation")
    base.maintenance = get("maintenance_capex")
    if base.maintenance is None and depreciation:  # Total capex alone isn't an estimate of maintenance (A2.1 #13)
        guess = lowest(depreciation, capex) if capex else depreciation
        base.maintenance = guess.noted("Maintenance capex estimated as depreciation, but never more than total capital spending", estimate=True)

    short, long, borrowings = total_borrowings(figures)
    scheduled, base.on_demand = agreed_schedule(figures, short, broken=broken)
    in_full = broken and (get("debt_repayable_on_demand") or get("on_demand_due_after_12m")) is not None
    base.principal = (None if in_full else get("principal_due_12m")) or (scheduled.noted("Total short-term debt used as principal due. Some of it may be rolled over", estimate=True) if scheduled else None)
    raised = get("funds_raised_after_year_end")
    raised = raised.noted("Money raised after the balance sheet date is counted as cash and as debt") if raised else None
    base.borrowings = plus(borrowings, raised) if borrowings else None
    leases_now, leases_later = get("lease_liabilities_due_12m"), get("lease_liabilities_noncurrent")
    leases = plus(leases_now, leases_later) or get("lease_liabilities")
    cash = get("cash_unrestricted")
    if cash and get("cash_restricted") is None:
        cash = cash.noted("Restricted cash wasn't reported separately")
    base.cash = plus(cash, raised) if cash else None
    if base.borrowings:
        base.total_debt = base.borrowings + leases if leases else base.borrowings.noted("Lease liabilities not found, so not included")
        base.net_debt = base.total_debt - base.cash if base.cash else None
    due = scheduled or get("principal_due_12m")
    if due:
        base.debt_due = due + leases_now if leases_now else due.noted("Lease payments due in 12 months not found, so not included")
    base.lines, base.unproven_lines = get("undrawn_committed_lines"), get("undrawn_lines_unconfirmed")
    guidance = get("capex_next_12m")
    base.capex = guidance or (capex.noted("Last year's capital spending used, because no guidance was found", estimate=True) if capex else None)
    base.payouts = get("dividends_and_distributions") or get("dividends_paid")
    base.floating = get("floating_rate_debt")

    share = get("largest_customer_share")
    revenue, cost = get("revenue"), get("cost_of_sales")
    if share is None and get("largest_customer_revenue") and revenue and revenue.value > 0:
        share = get("largest_customer_revenue") / revenue
    if share and revenue and cost:
        base.customer_profit = (revenue - cost) * share

    # SME with bank statements but no accounts (A3.11).
    receipts, payments = get("bank_receipts_6m"), get("bank_payments_6m")
    if base.ebitda is None and receipts and payments:
        yearly = (receipts - payments) if seasonal else (receipts - payments) * 2
        note = "Yearly cash estimated from 12 months of bank statements" if seasonal else "Yearly cash estimated as 2 x (6 months of business receipts - payments)"
        if get("bank_statement_tax_paid") is None and base.tax:
            yearly = (yearly - base.tax).noted("The latest yearly tax bill is taken off, because no tax was paid in the statements")
        base.cash_for_debt = yearly.noted(note, estimate=True)
        base.basis = "bank_statements"
    return base


@dataclass(frozen=True)
class Strain:
    """What changes in one stress case (A3.5)."""
    ebitda: Fig | None
    interest: Fig | None
    before_debt: Fig | None  # EBITDA - cash tax - maintenance capex, or the bank-statement estimate
    after_interest: Fig | None


def strain(base: Base, case: str) -> Strain:
    rule = config()["stress"][case]
    factor, grows = 1 + Decimal(rule["ebitda_change"]), config()["stress"]["losses_grow"]
    interest = base.interest
    if interest and rule["rate_points"]:
        debt = base.floating or (base.borrowings.noted("Floating-rate debt not found, so the higher rate is applied to all debt", estimate=True) if base.borrowings else None)
        interest = interest + debt * rule["rate_points"] if debt else interest.noted("Total debt not found, so the higher rate isn't applied", estimate=True)
    lost, note = None, ()
    if rule["lose_largest_customer"]:
        lost = base.customer_profit
        note = () if lost else ("The largest customer's gross profit isn't known, so losing it isn't included",)

    def stressed(amount: Fig | None) -> Fig | None:
        if amount is None:
            return None
        changed = amount * (2 - factor if amount.value < 0 and grows else factor)
        fault = ("EBITDA is negative, and rule version 6 makes the loss smaller under stress. This is a known fault (A14, item 68)",) if amount.value < 0 and factor != 1 and not grows else ()
        return (changed - lost if lost else changed).noted(*note, *fault)

    if base.cash_for_debt:
        cash = stressed(base.cash_for_debt)
        return Strain(None, interest, cash, cash - interest if cash and interest else None)
    ebitda = stressed(base.ebitda)
    before = ebitda - base.tax - base.maintenance if ebitda and base.tax and base.maintenance else None
    after = ebitda - base.tax - interest if ebitda and base.tax and interest else None
    return Strain(ebitda, interest, before, after)


def debt_service_cover(base: Base, now: Strain) -> Fig | None:  # L1
    if not (now.before_debt and now.interest and base.principal):
        return None
    due = now.interest + base.principal
    return now.before_debt / due if due.value > 0 else None


def interest_only_cover(now: Strain) -> Fig | None:  # L16
    return now.before_debt / now.interest if now.before_debt and now.interest and now.interest.value > 0 else None


def cash_cover(base: Base, now: Strain, *, unproven: bool = True) -> Fig | None:  # L17
    needed = [base.cash, base.debt_due, now.after_interest]
    if any(part is None for part in needed) or (base.capex is None and base.cash_for_debt is None):
        return None
    left = now.after_interest
    lines = plus(base.lines, base.unproven_lines if unproven else None)
    sources = plus(base.cash, lines, left if left.value > 0 else None)
    if lines is None:
        sources = sources.noted("No undrawn credit lines found, so cash only")
    uses = plus(base.debt_due, base.capex, base.payouts, left * -1 if left.value < 0 else None)
    if base.payouts is None:
        uses = uses.noted("No dividends or distributions found, so none are included")
    if base.capex is None:
        uses = uses.noted("Capital spending not found, so not included")
    return sources / uses if uses.value > 0 else None


def cash_before_interest(figures: Figures | None) -> tuple[Fig | None, bool]:
    """L18's amount for one year, and whether its sign is certain. It isn't if interest was paid and the amount wasn't found."""
    cash = figures.get("operating_cash_flow") if figures else None
    if cash is None:
        return None, False
    paid, got, expense = figures.get("interest_paid"), figures.get("interest_received"), figures.get("interest_expense")
    value = cash + paid if paid else cash
    value = value - got if got else value
    if paid:
        return value, True
    # Without the interest paid, a negative figure is certain only if the whole interest expense couldn't turn it positive.
    certain = value.value >= 0 or bool(expense and value.value + expense.value < 0)
    return value.noted("Interest paid wasn't found, so it isn't added back"), certain


def operating_cash_ratio(history: History, base: Base, period: str) -> Ratio:
    """L18 (A3.3). Below zero is a Warning, and High only if both of the last two years are below zero."""
    if base.basis == "bank_statements":
        return make_ratio("L18", None, period=period, notes=("Not available from bank statements",))
    old = history.before
    if old and old.period_end and history.current.period_end and (history.current.period_end - old.period_end).days > 380:
        old = None  # A year is missing in between, so these aren't the last two years
    (now, certain), (before, certain_before) = cash_before_interest(history.current), cash_before_interest(old)
    if now is None:
        return make_ratio("L18", None, period=period)
    notes = [f"In {history.current.currency}"] if history.current.currency else []
    level = grade("L18", now.value)
    if level == "warning":
        if before is None:
            notes.append("Only one year was found, so it can't be High")
        elif before.value < 0 and certain and certain_before:
            level = "high"
            notes.append("Below zero in each of the last 2 years")
        elif before.value < 0:
            notes.append("Below zero in 2 years, but not High, because adding back the interest paid could change that")
    return make_ratio("L18", now, level=level, notes=tuple(notes), inputs=before.facts if before else (), period=period)


def debt_free(base: Base) -> bool:
    return base.interest is not None and base.interest.value == 0


def lender_ratios(history: History, *, sector: str | None = None, loan: Fig | None = None, seasonal: bool = False, stopped: bool = False, broken: bool = False) -> tuple[list[Ratio], Base]:
    """All lender ratios. broken: a payment was missed or a loan condition broken, so loans repayable on demand count in full."""
    ratios, base = _lender_ratios(history, sector=sector, loan=loan, seasonal=seasonal, stopped=stopped, broken=broken)
    if base.on_demand and any(note.startswith("Covenant breached") for ratio in ratios for note in ratio.notes):
        return _lender_ratios(history, sector=sector, loan=loan, seasonal=seasonal, stopped=stopped, broken=True)
    return ratios, base


def _lender_ratios(history: History, *, sector: str | None, loan: Fig | None, seasonal: bool, stopped: bool, broken: bool) -> tuple[list[Ratio], Base]:
    figures = history.current
    get = figures.get
    base = clean_base(figures, history, seasonal=seasonal, stopped=stopped, broken=broken)
    period = figures.label
    ratios: list[Ratio] = []

    def add(code: str, value: Fig | None, **rest) -> None:
        ratios.append(make_ratio(code, value, sector=sector, period=period, **{"basis": None, **rest}))

    def leverage(code: str, debt: Fig | None, ebitda: Fig | None, basis: str, **rest) -> None:
        """EBITDA of zero or less has no meaning in a ratio (A2.1 #8). With debt outstanding it is still the worst level."""
        if debt is None or ebitda is None:
            return add(code, None, basis=basis, **rest)
        if ebitda.value <= 0:
            level = "high" if debt.value > 0 else "healthy"
            return add(code, None, result=NOT_MEANINGFUL, level=level, basis=basis, inputs=debt.facts + ebitda.facts, notes=("EBITDA is zero or negative",), **rest)
        add(code, debt / ebitda, basis=basis, **rest)

    base_now = strain(base, "base")
    for case in ("base", "downside", "severe"):
        now = base_now if case == "base" else strain(base, case)
        free = {"result": NOT_MEANINGFUL, "level": "healthy" if case == "base" else None, "notes": ("The company has no interest to pay",)} if debt_free(base) else {}
        shown = {} if case == "base" else {"level": None}
        add("L1", debt_service_cover(base, now), case=case, basis=base.basis, **shown)
        add("L16", interest_only_cover(now), case=case, basis=base.basis, **{**shown, **free})
        add("L17", cash_cover(base, now), case=case, basis=base.basis, **shown)
    if base.unproven_lines:
        add("L17", cash_cover(base, base_now, unproven=False), variant="without unproven lines", basis=base.basis, sets_level=False)
    if base.on_demand and base.debt_due:
        add("L17", cash_cover(replace(base, debt_due=base.debt_due + base.on_demand), base_now), variant=ON_DEMAND, basis=base.basis, sets_level=False)
    if base.maintenance and base.maintenance.estimate and base_now.ebitda and base.tax and base.interest and base.principal and (base.interest + base.principal).value > 0:
        add("L1", (base_now.ebitda - base.tax) / (base.interest + base.principal), variant="without the maintenance capex estimate", basis=base.basis, sets_level=False)

    # L2: an operating loss is "not meaningful", and High.
    interest_free = {"result": NOT_MEANINGFUL, "level": "healthy", "notes": ("The company has no interest to pay",)}
    if debt_free(base):
        add("L2", None, **interest_free)
        add("L13", None, **interest_free)
    else:
        if base.ebit and base.ebit.value < 0:
            add("L2", None, result=NOT_MEANINGFUL, level="high", inputs=base.ebit.facts, notes=("Operating loss",))
        else:
            add("L2", base.ebit / base.interest if base.ebit and base.interest else None)
        if base.ebit and base.interest and get("impairment_losses"):
            add("L2", (base.ebit + get("impairment_losses")) / base.interest, variant="before impairment", sets_level=False)
        if base.ebitda and base.ebitda.value <= 0:
            add("L13", None, result=NOT_MEANINGFUL, level="high", basis=base.basis, inputs=base.ebitda.facts, notes=("EBITDA is zero or negative",))
        else:
            add("L13", base.ebitda / base.interest if base.ebitda and base.interest else None, basis=base.basis)

    leverage("L3", base.net_debt, base.ebitda, base.basis)
    leverage("L4", base.total_debt, base.ebitda, base.basis)
    if base.other_ebitda:
        other = "unadjusted" if base.basis == "adjusted" else "adjusted"
        leverage("L3", base.net_debt, base.other_ebitda, other, variant=other, sets_level=False)
        leverage("L4", base.total_debt, base.other_ebitda, other, variant=other, sets_level=False)
    if (write_downs := get("inventory_write_downs")) and base.ebitda:
        leverage("L3", base.net_debt, base.ebitda + write_downs, base.basis, variant="inventory write-downs added back", sets_level=False)

    if base.debt_due and base.debt_due.value == 0:
        add("L5", None, result=NOT_MEANINGFUL, level="healthy", notes=("No debt is due in 12 months",))
    else:
        lines = plus(base.lines, base.unproven_lines)
        sources = plus(base.cash, lines) if base.cash else None
        if sources and lines is None:
            sources = sources.noted("No undrawn credit lines found, so cash only")
        add("L5", sources / base.debt_due if sources and base.debt_due else None)
        if base.unproven_lines and base.cash:
            add("L5", plus(base.cash, base.lines) / base.debt_due if base.debt_due else None, variant="without unproven lines", sets_level=False)
    current, liabilities = get("current_assets"), get("current_liabilities")
    has_current = current and liabilities and liabilities.value > 0
    add("L6", current / liabilities if has_current else None)
    add("L7", (current - get("inventory")) / liabilities if has_current and get("inventory") else None)

    # L8: perpetual securities count in full as debt (A2.1 #15).
    equity, perpetual = get("total_equity"), get("perpetual_securities")
    if base.net_debt and equity:
        def gearing(share: Decimal) -> Fig | None:
            part = perpetual * share if perpetual else None
            top, bottom = (base.net_debt + part, equity - part) if part else (base.net_debt, equity)
            return top / bottom if bottom.value > 0 else None
        main = gearing(Decimal(1))
        if main is None:
            add("L8", None, result=NOT_MEANINGFUL, level="high" if base.net_debt.value > 0 else "healthy", inputs=equity.facts, notes=("Equity is zero or negative",))
        else:
            add("L8", main)
        if perpetual:
            add("L8", gearing(ZERO), variant="as reported", sets_level=False)
            add("L8", gearing(Decimal("0.5")), variant="half of perpetuals as debt", sets_level=False)
    else:
        add("L8", None)
    assets, owed = get("total_assets"), get("total_liabilities")
    if owed is None and assets and equity:
        owed = (assets - equity).noted("Total liabilities worked out as total assets - total equity")
    add("L9", owed / assets if assets and owed and assets.value > 0 else None)

    if loan and get("collateral_value") and get("collateral_value").value > 0:
        prior = get("prior_ranking_debt")
        top = loan + prior if prior else loan.noted("No prior-ranking debt was found on the asset")
        add("L10", top / get("collateral_value"))
    add("L11", largest_customer(figures))
    add("L12", working_capital_change(history))
    ratios.append(operating_cash_ratio(history, base, period))
    ratios.append(_currency_mismatch(base, base_now, get("unhedged_foreign_debt"), sector, period))
    ratios.append(_hidden_debt(base, get("guarantees_given"), get("loans_to_outside_parties"), assets, sector, period))
    _replace_with_covenants(ratios, history, base, base_now, equity)
    return ratios, base


def largest_customer(figures: Figures) -> Fig | None:
    share, customer, revenue = figures.get("largest_customer_share"), figures.get("largest_customer_revenue"), figures.get("revenue")
    return share or (customer / revenue if customer and revenue and revenue.value > 0 else None)


def cash_conversion_days(figures: Figures | None) -> Fig | None:
    if figures is None:
        return None
    parts = [figures.get(name) for name in ("inventory", "cost_of_sales", "receivables", "revenue", "payables")]
    if any(part is None for part in parts) or parts[1].value <= 0 or parts[3].value <= 0:
        return None
    inventory, cost, receivables, revenue, payables = parts
    return (inventory / cost + receivables / revenue - payables / cost) * 365


def working_capital_change(history: History) -> Fig | None:
    now, before = cash_conversion_days(history.current), cash_conversion_days(history.before)
    if now is None or before is None or before.value <= 0:
        return None
    return (now - before) / before


def _currency_mismatch(base: Base, now: Strain, foreign: Fig | None, sector: str | None, period: str) -> Ratio:
    """L14 is High only if a 10% currency move also pushes L1 below 1.00x or L3 into High."""
    if foreign is None or base.borrowings is None or base.borrowings.value <= 0:
        return make_ratio("L14", None, period=period)
    share = foreign / base.borrowings
    level = grade("L14", share.value)
    notes = ["The Hong Kong dollar and US dollar are treated as one currency, which assumes the peg holds"]
    if level == "warning":
        shock = Decimal(config()["currency_shock"])
        extra = foreign * shock
        part = 1 + share.value * shock
        cover = debt_service_cover(base, now)
        shocked = now.before_debt / ((now.interest + base.principal) * part) if cover else None
        pushed_l1 = bool(cover and shocked and cover.value >= 1 and shocked.value < 1)
        pushed_l3 = False
        if base.net_debt and base.ebitda and base.ebitda.value > 0:
            before, after = base.net_debt / base.ebitda, (base.net_debt + extra) / base.ebitda
            pushed_l3 = grade("L3", before.value) != "high" and grade("L3", after.value) == "high"
        if pushed_l1 or pushed_l3:
            level = "high"
            notes.append("A 10% currency move pushes " + ("L1 below 1.00x" if pushed_l1 else "L3 into High"))
    return make_ratio("L14", share, level=level, notes=tuple(notes), period=period)


def _hidden_debt(base: Base, guarantees: Fig | None, loans: Fig | None, assets: Fig | None, sector: str | None, period: str) -> Ratio:
    """L15 is High only if adding the guarantees to debt also pushes L3 or L4 into High."""
    outside = plus(guarantees, loans)
    if outside is None or assets is None or assets.value <= 0:
        return make_ratio("L15", None, period=period)
    share = outside / assets
    level, notes = grade("L15", share.value), []
    if level == "warning" and guarantees and base.ebitda and base.ebitda.value > 0:
        for code, debt in (("L3", base.net_debt), ("L4", base.total_debt)):
            if debt and grade(code, (debt / base.ebitda).value) != "high" and grade(code, ((debt + guarantees) / base.ebitda).value) == "high":
                level = "high"
                notes.append(f"Adding the guarantees to debt pushes {code} into High")
    return make_ratio("L15", share, level=level, notes=tuple(notes), period=period)


# ------------------------------------------------------------------ covenants (A2.2, A13.4)
@dataclass(frozen=True)
class Covenant:
    """One loan condition. Limits can change over time, so each has the date it applies from."""
    code: str  # The default level it replaces
    name: str
    kind: str  # "min" or "max"
    steps: tuple[tuple[date | None, Fig], ...]

    def limit_on(self, day: date | None) -> Fig | None:
        active = [(start, limit) for start, limit in self.steps if start is None or day is None or start <= day]
        return max(active, key=lambda step: step[0] or date.min)[1] if active else None


@dataclass(frozen=True)
class CovenantResult:
    covenant: Covenant
    value: Fig
    limit: Fig
    level: str  # healthy, warning, or breached

    @property
    def headroom(self) -> Decimal:
        change = (self.value.value - self.limit.value) / self.limit.value
        return change if self.covenant.kind == "min" else -change


COVENANT_ITEMS = {
    "covenant_min_debt_service_cover": ("L1", "Debt service cover", "min"),
    "covenant_max_net_leverage": ("L3", "Net debt / EBITDA", "max"),
    "covenant_max_gross_leverage": ("L4", "Gross leverage", "max"),
    "covenant_min_interest_cover": ("L2", "Interest cover", "min"),
    "covenant_max_debt_to_equity": ("L8", "Debt to equity", "max"),
}


def covenants_from(limits: dict[str, list[tuple[date | None, date | None, Fig]]], day: date | None) -> tuple[list[Covenant], list[str]]:
    """Only loans shown to be in force on the balance sheet date. An old agreement on file proves nothing about today."""
    found, notes = [], []
    for item, steps in limits.items():
        if item not in COVENANT_ITEMS:
            continue
        code, name, kind = COVENANT_ITEMS[item]
        active = tuple((start, limit) for start, end, limit in steps if end is not None and (day is None or end >= day))
        if active:
            found.append(Covenant(code, name, kind, active))
        if len(active) < len(steps):
            notes.append(f"A {name.lower()} covenant was found, but its loan isn't shown to be in force at {day}, so it isn't used")
    return found, notes


def test_covenant(covenant: Covenant, value: Fig, day: date | None) -> CovenantResult | None:
    """Within 10% of the limit is a Warning. Past the limit is a breach. Exactly on the limit still meets it."""
    limit = covenant.limit_on(day)
    if limit is None:
        return None
    met = value.value >= limit.value if covenant.kind == "min" else value.value <= limit.value
    margin = Decimal(config()["aggregation"]["covenant_warning_within"])
    result = CovenantResult(covenant, value, limit, "breached")
    if not met:
        return result
    return replace(result, level="warning" if result.headroom < margin else "healthy")


test_covenant.__test__ = False  # Not a pytest test, despite the name


def covenant_value(covenant: Covenant, figures: Figures, base: Base, now: Strain) -> Fig | None:
    """Uses the loan's own definitions (A13.4): cash flow for the covers, EBITDA before exceptional items for leverage."""
    cash = figures.get("operating_cash_flow")
    if covenant.code == "L1":
        due = plus(base.interest, base.principal, figures.get("lease_liabilities_due_12m"))
        return cash / due if cash and base.interest and base.principal and due.value > 0 else None
    if covenant.code == "L2":
        return cash / base.interest if cash and base.interest and base.interest.value > 0 else None
    if covenant.code == "L4":
        return base.borrowings / base.ebitda if base.borrowings and base.ebitda and base.ebitda.value > 0 else None
    if covenant.code == "L3":
        return base.net_debt / base.ebitda if base.net_debt and base.ebitda and base.ebitda.value > 0 else None
    equity = figures.get("total_equity")
    return base.borrowings / equity if base.borrowings and equity and equity.value > 0 else None


def _replace_with_covenants(ratios: list[Ratio], history: History, base: Base, now: Strain, equity: Fig | None) -> None:
    """A real loan condition beats our default level (A2.2)."""
    waived = history.said_yes("covenant_waiver")
    covenants, unused = covenants_from(history.covenants, history.current.period_end)
    history.notes += [note for note in unused if note not in history.notes]
    for covenant in covenants:
        value = covenant_value(covenant, history.current, base, now)
        tested = test_covenant(covenant, value, history.current.period_end) if value else None
        if tested is None:
            continue
        level = {"healthy": "healthy", "warning": "warning", "breached": "high"}[tested.level]
        if tested.level == "breached" and waived:
            level = "warning"
        word = "at least" if covenant.kind == "min" else "at most"
        ratio = make_ratio(covenant.code, tested.value, level=level, variant="loan covenant", level_source="covenant", period=history.current.label, inputs=tested.limit.facts,
                           name=f"{covenant.name} covenant", notes=(f"The company's own loan requires {word} {tested.limit.value.normalize():f}x, measured by the loan's definition",
                                                                    *(("Covenant breached" + (", with a waiver" if waived else " with no waiver"),) if tested.level == "breached" else ())))
        # The covenant is graded by its own limit, so our asterisk cap and default level don't apply.
        ratio = ratio.model_copy(update={"level": level, "capped": False, "benchmark": True, "warnings_count": True})
        for index, default in enumerate(ratios):
            if default.code == covenant.code and default.sets_level and default.case_name == "base":
                ratios[index] = default.model_copy(update={"sets_level": False, "notes": [*default.notes, "Shown for comparison: a real loan covenant replaces this level"]})
        ratios.append(ratio)


def breached_covenants(ratios: list[Ratio]) -> list[Ratio]:
    return [ratio for ratio in ratios if ratio.level_source == "covenant" and any(note == "Covenant breached with no waiver" for note in ratio.notes)]


__all__ = ["Base", "Covenant", "breached_covenants", "cap", "clean_base", "covenants_from", "lender_ratios", "strain", "test_covenant"]
