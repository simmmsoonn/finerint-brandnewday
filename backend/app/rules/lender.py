"""L1 to L19, the stress test and loan covenants (Finance Reference A3.2 to A3.5, A13.4)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from ..schemas import Ratio
from ..settings import config
from .figures import Fig, Figures, History, lowest, plus
from .levels import NOT_MEANINGFUL, cap, grade, make_ratio

ZERO = Decimal(0)
ON_DEMAND = "if the bank asks for everything"  # The second L17 of A3.3
NO_OWNER_LOAN, OWNER_LINE = "without the owner's loan", "with the owner's undrawn loan"
OUR_LOAN = "with our loan added"
ENDLESS = Decimal("Infinity")
LOSS_ADDED_BACK = "with the non-cash loss added back"
INTANGIBLES_ADDED_BACK = "with impairment of intangibles added back"
LEASES_ONLY = "Large leases are a risk here"


@dataclass
class Base:
    """The clean base figures of A3.2, with their estimates labelled."""
    ebitda: Fig | None = None  # Without one-offs. Under US rules, after rent
    basis: str = "unadjusted"
    leverage_ebitda: Fig | None = None  # For L3 and L4 only: US rent is added back, because the leases are counted as debt
    other_ebitda: Fig | None = None  # The basis that doesn't set the level, shown beside it, for L3 and L4
    intangibles: Fig | None = None  # Impairment of intangibles that is still a cost in the unadjusted EBITDA
    reported_ebitda: Fig | None = None  # As the accounts have it, if one-offs or impairments were taken out
    dividends: Fig | None = None  # Cash dividends from associates and joint ventures, only in the second run of A3.2
    ebit: Fig | None = None
    clean_ebit: Fig | None = None  # Without one-off gains, for L2
    interest: Fig | None = None
    tax: Fig | None = None
    maintenance: Fig | None = None
    principal: Fig | None = None
    leases_due: Fig | None = None  # Lease payments due in the year, unless the rent is already taken off EBITDA
    borrowings: Fig | None = None
    average_rate: Fig | None = None
    new_interest: Fig | None = None  # A year's interest on money borrowed after the balance sheet date
    owner: Fig | None = None  # Money owed to owners or directors with no repayment date, inside the debt above
    total_debt: Fig | None = None  # With leases
    net_debt: Fig | None = None  # With leases
    debt_due: Fig | None = None  # On the agreed schedule, with leases due in 12 months
    on_demand: Fig | None = None  # What a bank could also call back at once, on top of debt_due
    cash: Fig | None = None
    lines: Fig | None = None
    unproven_lines: Fig | None = None
    line_years: int | None = None  # Years until the committed lines end, if the report says so
    owner_line: Fig | None = None  # A loan promised by an owner. Never a bank line
    fines: Fig | None = None  # Not paid and not provided for
    capex: Fig | None = None
    payouts: Fig | None = None
    cash_for_debt: Fig | None = None  # SME bank-statement estimate (A3.11)
    customer_profit: Fig | None = None
    broken: bool = False
    notes: list[str] = field(default_factory=list)


def total_borrowings(figures: Figures) -> tuple[Fig | None, Fig | None, Fig | None]:
    """Short-term, long-term and total debt. The stated totals are checked against their parts and against the company's own total.

    A balance sheet line for borrowings alone leaves out finance leases and convertible bonds, which would hide debt. So the
    larger figure wins, and the note says why.
    """
    def side(total: str, line: str, *others: str) -> Fig | None:
        stated, main = figures.get(total), figures.get(line)
        parts = [figures.get(name) for name in others if figures.get(name) and name not in figures.inside]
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
        extras = any(figures.get(name) and figures.get(name).value > 0 for name in others if name not in figures.inside)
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


_EXTRAS = (("finance_leases_current", "finance_leases_noncurrent"), ("convertible_bonds_current", "convertible_bonds_noncurrent"))


def same_debt_parts(one: Figures, two: Figures) -> bool:
    """Whether the debt of two years holds the same things, so that a change between them is a real one.

    A live run called net gearing "161% worse": the company's own total for 2025 held its bonds, and for 2024 only the bank loans were found.
    """
    def parts(figures: Figures) -> tuple[bool, set[int], Decimal]:
        total = total_borrowings(figures)[2]
        size = total.value if total else Decimal(0)
        lines = plus(*(figures.get(name) for name in ("short_term_borrowings", "long_term_borrowings")))
        extras = {index: plus(*(figures.get(name) for name in names if name not in figures.inside)) for index, names in enumerate(_EXTRAS)}
        # The total says more than its lines if it is larger than the loans and the named extras, or if there are no lines to compare it with.
        # A stated total is whole even if it is no larger: the accounts then show that there were no bonds, so later ones are new debt and never hidden (A2.2)
        built = plus(lines, *extras.values())
        stated = "total_debt_reported" in figures or any(name in figures for name in ("short_term_debt", "long_term_debt"))
        more = total is not None and (stated or built is None or size > built.value * (1 + _ROUNDING))
        return more, {index for index, held in extras.items() if held is not None and held.value > size / 20}, size

    (more_one, extras_one, size_one), (more_two, extras_two, size_two) = parts(one), parts(two)
    if not size_one and not size_two:
        return True
    if more_one and more_two:
        return True  # Both are whole totals
    return more_one == more_two and extras_one == extras_two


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


_US_RULES = re.compile(r"\bu\.?s\.?\s*gaap\b|accounting principles( generally accepted)? in the united states|united states generally accepted|\bu\.?s\.? generally accepted|\basc 842\b", re.I)
_OTHER_RULES = re.compile(r"\b(hk)?[if]?frss?\b|international financial reporting standards|international accounting standards|\bhkas\b|mainland rules|(prc|chinese) accounting standards|\bcasbe\b", re.I)
_ONLY_MENTIONED = re.compile(r"\b(not|never|no longer|nor|without|cannot|isn['’]t|aren['’]t|wasn['’]t|doesn['’]t|don['’]t|differs?|different|differences?|rather than|instead of|unlike|other than|reconcil\w*|convert\w*|compar\w*|convenience|previously|formerly)\b", re.I)


def uses_us_rules(said: str) -> bool | None:
    """Whether the accounts follow US GAAP, from the stored sentence on their accounting rules. None if US rules are named but it isn't clear that they are used.

    Tencent's fact says "IFRS. The page does not state that they are not prepared under US GAAP". The words US GAAP alone once switched the US lease rule on.
    """
    if not _US_RULES.search(said):
        return False
    parts = [part for part in re.split(r"(?<!\bU)(?<!\bU\.S)[.;]\s+|,\s*(?=which|whereas|while|but|not|and not|with)|\b(?:but|whereas|while)\b|[()]", said, flags=re.I) if part]
    stated = [part for part in parts if not _ONLY_MENTIONED.search(part)]
    american, other = any(_US_RULES.search(part) for part in stated), any(_OTHER_RULES.search(part) for part in stated)
    return None if american == other else american


def rent_is_taken_off(figures: Figures, history: History | None) -> bool:
    """Under US rules, rent is an operating cost and is already off EBITDA. It then never counts as debt due as well (A3.3). If the rules aren't clear, it isn't assumed."""
    return figures.get("operating_lease_cost_in_ebitda") is not None or bool(history and uses_us_rules(history.said("accounting_rules")))


def less(first: Fig, second: Fig) -> Fig:
    """Never below zero."""
    left = first - second
    return left if left.value > 0 else replace(left, value=ZERO)


def _from_profit(operating: Fig) -> bool:
    """True if code worked the operating profit out from the profit before tax. Interest income is out of it already, and one-off gains are still in it."""
    return any("worked it out from the profit before tax" in note for note in operating.notes)


def _gains_sit_below(figures: Figures, gains: Fig) -> bool:
    """True if the income between operating profit and pre-tax profit, before interest, is about as large as the gains. Inside operating profit, they would leave no such gap."""
    operating, before_tax, interest = figures.get("operating_profit"), figures.get("pre_tax_profit"), figures.get("interest_expense")
    if not (operating and before_tax and interest) or _from_profit(operating):
        return False
    return before_tax.value - operating.value + interest.value >= gains.value * Decimal("0.9")


def _earnings(base: Base, figures: Figures, history: History | None) -> None:
    """EBITDA and EBIT (A2.1 #5 and #6, A3.2): the figure without one-offs decides. Adjusted EBITDA is used if its adjustments are published."""
    get = figures.get
    operating = figures.first("operating_profit", "ebit")
    base.ebit = figures.first("ebit", "operating_profit")
    reported = operating + get("depreciation_amortisation") if operating and get("depreciation_amortisation") else None
    if reported and (income := get("interest_income")) and not _from_profit(operating):
        reported = (reported - income).noted("Interest income taken out of EBITDA")
        base.ebit = base.ebit - income
    inside, all_gains = get("one_off_gains_in_operating_profit"), get("one_off_gains")
    base.clean_ebit = (base.ebit - inside).noted("One-off gains taken out of operating profit") if base.ebit and inside and inside.value > 0 else base.ebit
    clean = reported
    if clean:
        if (impaired := get("impairment_losses")) and impaired.value > 0:
            clean = (clean + impaired).noted("Impairments of fixed assets, land use rights and goodwill added back, because they work like depreciation")
        if (intangibles := get("impairment_of_intangibles")) and intangibles.value > 0:
            base.intangibles = intangibles  # Stays a cost: many companies have it every year. It is only shown beside the result
        if (lost := get("one_off_losses_no_cash")) and lost.value > 0:
            clean = (clean + lost).noted("A one-off loss that used no cash and won't repeat is added back")
        if inside and inside.value > 0:
            clean = (clean - inside).noted("One-off gains taken out of EBITDA")
        elif inside is None and all_gains and all_gains.value > 0 and _gains_sit_below(figures, all_gains):
            clean = clean.noted("The one-off gains are outside operating profit, because the income between operating profit and pre-tax profit already holds them")
        elif inside is None and all_gains and all_gains.value > 0:
            clean = (clean - all_gains).noted("One-off gains taken out of EBITDA. The accounts don't say if they are inside operating profit, so this is the careful choice", estimate=True)
    adjusted, published = get("adjusted_ebitda"), history is not None and history.said_yes("ebitda_adjustments_published")
    rent = get("operating_lease_cost_in_ebitda")

    def with_rent(amount: Fig | None) -> Fig | None:
        return (amount + rent).noted("Operating lease cost added back, because lease liabilities are counted as debt (US GAAP)") if amount and rent else amount

    if adjusted and (published or clean is None):
        base.ebitda, base.basis, base.other_ebitda, base.intangibles = adjusted, "adjusted", with_rent(reported), None
        if not published:
            lacking = [words for words, held in (("operating profit", operating), ("depreciation and amortisation", get("depreciation_amortisation"))) if held is None]
            base.ebitda = adjusted.noted(f"Adjusted EBITDA is used because {' and '.join(lacking)} {'weren' if len(lacking) > 1 or 'depreciation and amortisation' in lacking else 'wasn'}'t found. Its adjustments weren't checked")
    else:
        base.ebitda, base.basis, base.other_ebitda = clean, "unadjusted", with_rent(adjusted)
        base.reported_ebitda = reported if reported and clean.value != reported.value else None
    base.leverage_ebitda = with_rent(base.ebitda)


def _set_debt(base: Base, figures: Figures, history: History | None, *, broken: bool, owner: bool) -> Fig | None:
    """Debt and what is due. Returns the scheduled debt due, before leases. owner: count money owed to owners and directors."""
    get = figures.get
    short, _, borrowings = total_borrowings(figures)
    scheduled, base.on_demand = agreed_schedule(figures, short, broken=broken)
    in_full = broken and (get("debt_repayable_on_demand") or get("on_demand_due_after_12m")) is not None
    stated = None if in_full else get("principal_due_12m")
    principal = stated or (scheduled.noted("Total short-term debt used as principal due. Some of it may be rolled over", estimate=True) if scheduled else None)
    due = scheduled or get("principal_due_12m")
    if (repaid := get("debt_repaid_after_year_end")) and repaid.value > 0:
        repaid = repaid.noted("A repayment confirmed after the balance sheet date is taken off cash and debt")
        principal, due, borrowings = (less(amount, repaid) if amount else None for amount in (principal, due, borrowings))
    owed = get("owner_loans")
    if owed and owed.value > 0:
        said = history.said("owner_loans_in_debt") if history else ""
        if said.startswith("yes"):  # Already in the debt figures. The schedule of the other loans leaves it out
            if owner:
                principal = principal + owed if stated and principal else principal
            else:
                principal = principal if stated else less(principal, owed) if principal else None
                due, borrowings = (less(amount, owed) if amount else None for amount in (due, borrowings))
        elif owner:
            note = "Money owed to owners or directors is added to debt" + ("" if said.startswith("no") else ". The accounts don't say if it is already there, so this is the careful choice")
            principal, due, borrowings = ((amount + owed).noted(note) if amount else None for amount in (principal, due, borrowings))
        base.owner = owed if owner else None
    base.principal, base.borrowings = principal, borrowings
    return due


def clean_base(figures: Figures, history: History | None = None, *, seasonal: bool = False, stopped: bool = False, broken: bool = False, owner: bool = True, dividends: Fig | None = None, tax: Fig | None = None) -> Base:
    """The base figures of A3.2. owner, dividends and tax give the second runs: without the owner's loan, with cash dividends from associates, and with the full tax charge."""
    get = figures.get
    base = Base(broken=broken, dividends=dividends)
    _earnings(base, figures, history)
    if stopped:
        now = get("current_trading_ebitda")
        base.ebitda = now.noted("The business was stopped after the accounts, so current trading is used", estimate=True) if now else Fig(ZERO, (), True, ("The business was stopped after the accounts and no current figure was found, so EBITDA is set to zero",))
        base.leverage_ebitda, base.other_ebitda, base.reported_ebitda, base.intangibles = base.ebitda, None, None, None

    if interest := get("interest_expense"):
        capitalised = get("interest_capitalised")
        base.interest = interest + capitalised if capitalised else interest.noted("Capitalised interest not found, so not included")
    charge, expense = get("current_tax_charge"), get("income_tax_expense")
    base.tax = tax or get("cash_tax")
    if base.tax is None and (charge or expense):
        base.tax = charge.noted("Current tax charge used, because tax paid wasn't found", estimate=True) if charge else expense.noted("Tax expense used, because tax paid wasn't found", estimate=True)
        if base.tax.value < 0:  # Not cash that can repay a loan
            base.tax = replace(base.tax, value=ZERO).noted("The company booked a tax credit. It isn't counted as cash, so tax is zero")
    capex, depreciation = get("capital_spending"), get("depreciation_amortisation")
    base.maintenance = get("maintenance_capex")
    if base.maintenance is None and depreciation:  # Total capex alone isn't an estimate of maintenance (A2.1 #13)
        guess = lowest(depreciation, capex) if capex else depreciation
        base.maintenance = guess.noted("Maintenance capex estimated as depreciation, but never more than total capital spending", estimate=True)

    due = _set_debt(base, figures, history, broken=broken, owner=owner)
    if base.interest and base.borrowings and base.borrowings.value > 0:
        base.average_rate = base.interest / base.borrowings
    raised, shares = get("funds_raised_after_year_end"), get("funds_raised_as_shares")
    if raised:
        borrowed = less(raised, shares) if shares else raised.noted("Money raised after the balance sheet date is counted as cash and as debt, because nothing says that it came from selling shares")
        base.new_interest = borrowed * base.average_rate if base.average_rate and borrowed.value > 0 else None
        base.borrowings = plus(base.borrowings, borrowed) if base.borrowings else None
    rent_off = rent_is_taken_off(figures, history)
    leases_now, leases_later = get("lease_liabilities_due_12m"), get("lease_liabilities_noncurrent")
    leases = plus(leases_now, leases_later) or get("lease_liabilities")
    if not rent_off:
        base.leases_due = plus(leases_now, get("lease_interest")) or (get("lease_payments").noted("Last year's lease payments used, because the part due this year wasn't found", estimate=True) if get("lease_payments") else None)
    cash = get("cash_unrestricted")
    if cash and get("cash_restricted") is None:
        cash = cash.noted("Restricted cash wasn't reported separately")
    if cash and (longer := get("term_deposits")) and longer.value > 0:  # Said, and not counted: the rules count cash that can be used at once
        cash = cash.noted(f"Bank deposits of {figures.currency or ''} {(longer.value / 10**6).quantize(Decimal('0.1')):,f} million, shown apart from cash and cash equivalents, aren't counted as cash")
    if cash:
        held, owed_to_buyers = get("pre_sale_cash_included"), get("pre_sale_deposits")
        if held is not None:
            cash = less(cash, held).noted("Buyers' pre-sale money is taken out of cash") if held.value > 0 else cash
        elif owed_to_buyers and owed_to_buyers.value > 0:
            cash = less(cash, owed_to_buyers).noted("The accounts don't say how much pre-sale money sits inside cash, so all pre-sale deposits owed are taken out", estimate=True)
        if (repaid := get("debt_repaid_after_year_end")) and repaid.value > 0:
            cash = less(cash, repaid)
    base.cash = plus(cash, raised) if cash else None
    if base.borrowings:
        base.total_debt = base.borrowings + leases if leases else base.borrowings.noted("Lease liabilities not found, so not included")
        base.net_debt = base.total_debt - base.cash if base.cash else None
    if due and rent_off:
        base.debt_due = due.noted("Rent is already taken off EBITDA (US rules), so these leases aren't counted as debt due as well") if leases else due
    elif due:
        base.debt_due = due + leases_now if leases_now else due.noted("Lease payments due in 12 months not found, so not included")
    if base.debt_due and leases and history and not rent_off and uses_us_rules(history.said("accounting_rules")) is None:
        base.debt_due = base.debt_due.noted("It isn't clear which accounting rules the accounts follow, so the US rule for rent isn't used")
    base.lines, base.unproven_lines, base.owner_line = get("undrawn_committed_lines"), get("undrawn_lines_unconfirmed"), get("undrawn_owner_loan")
    base.line_years = int(get("committed_lines_years").value) if get("committed_lines_years") else None
    base.fines = get("fines_unpaid")
    guidance = get("capex_next_12m")
    base.capex = guidance or (capex.noted("Last year's capital spending used, because no guidance was found", estimate=True) if capex else None)
    base.payouts = get("dividends_and_distributions") or get("dividends_paid")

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
    if interest and rule["rate_points"]:  # On all borrowings except leases, fixed or floating (A3.5)
        interest = interest + base.borrowings * rule["rate_points"] if base.borrowings else interest.noted("Total debt not found, so the higher rate isn't applied", estimate=True)
    lost, note = None, ()
    if rule["lose_largest_customer"]:
        lost = base.customer_profit
        note = () if lost else ("The largest customer's gross profit isn't known, so losing it isn't included",)

    def stressed(amount: Fig | None) -> Fig | None:
        if amount is None:
            return None
        changed = amount * (2 - factor if amount.value < 0 and grows else factor)
        return (changed - lost if lost else changed).noted(*note)

    if base.cash_for_debt:
        cash = stressed(base.cash_for_debt)
        return Strain(None, interest, cash, cash - interest if cash and interest else None)
    ebitda = stressed(base.ebitda)
    if ebitda and base.dividends:
        ebitda = ebitda + base.dividends * factor  # Cut by the same share as EBITDA (A3.2)
    before = ebitda - base.tax - base.maintenance if ebitda and base.tax and base.maintenance else None
    after = ebitda - base.tax - interest if ebitda and base.tax and interest else None
    return Strain(ebitda, interest, before, after)


def debt_service(base: Base, now: Strain) -> Fig | None:
    """Interest, principal and lease payments due in the year."""
    return plus(now.interest, base.principal, base.leases_due) if now.interest and base.principal else None


def debt_service_cover(base: Base, now: Strain) -> Fig | None:  # L1
    due = debt_service(base, now)
    return now.before_debt / due if now.before_debt and due and due.value > 0 else None


def interest_only_cover(now: Strain) -> Fig | None:  # L16
    return now.before_debt / now.interest if now.before_debt and now.interest and now.interest.value > 0 else None


def _sources_and_uses(base: Base, now: Strain, *, unproven: bool = True, renewed: Fig | None = None, owner_line: bool = False) -> tuple[Fig, Fig] | None:
    needed = [base.cash, base.debt_due, now.after_interest]
    if any(part is None for part in needed) or (base.capex is None and base.cash_for_debt is None):
        return None
    left = now.after_interest
    lines = plus(base.lines, base.unproven_lines if unproven else None, base.owner_line if owner_line else None)
    sources = plus(base.cash, lines, left if left.value > 0 else None)
    if lines is None:
        sources = sources.noted("No undrawn credit lines found, so cash only")
    due = less(base.debt_due, renewed) if renewed else base.debt_due
    # Payments in bank statements already include capital spending (A3.11)
    uses = plus(due, None if base.cash_for_debt else base.capex, base.payouts, base.fines, left * -1 if left.value < 0 else None)
    if base.payouts is None:
        uses = uses.noted("No dividends or distributions found, so none are included")
    if base.cash_for_debt:
        uses = uses.noted("Capital spending isn't added, because the payments in the bank statements already include it")
    return sources, uses


def cash_cover(base: Base, now: Strain, **choices) -> Fig | None:  # L17
    """renewed: a loan that already has a new date, which counts as due then. It never sets the level (A2.5)."""
    both = _sources_and_uses(base, now, **choices)
    return both[0] / both[1] if both and both[1].value > 0 else None


def _against(top: Fig | None, due: Fig | None) -> Decimal | None:
    """A ratio as a number for the core test. With nothing to pay it is endless, or below every minimum if the business loses cash (A3.3)."""
    if top is None or due is None:
        return None
    if due.value > 0:
        return top.value / due.value
    return ENDLESS if top.value >= 0 else -ENDLESS


def covers(base: Base, case: str = "base", **choices) -> dict[str, Decimal | None]:
    """L1, L16 and L17 as numbers for the core test. None if a figure is missing."""
    now = strain(base, case)
    both = _sources_and_uses(base, now, **choices)
    return {"L1": _against(now.before_debt, debt_service(base, now)), "L16": _against(now.before_debt, now.interest), "L17": _against(*both) if both else None}


def _with_shortfall(cover: Fig | None, now: Strain) -> Fig | None:
    """The amount that is missing for the interest, for the table of worse cases. It changes no ratio and no level."""
    cash, interest = now.before_debt, now.interest
    return cover.noted(f"Shortfall after interest: {interest.value - cash.value:.0f}") if cover and cash and interest and cash.value < interest.value else cover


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


def lender_ratios(history: History, *, broken: bool = False, **rest) -> tuple[list[Ratio], Base]:
    """All lender ratios. broken: a payment was missed or a loan condition broken, so loans repayable on demand count in full."""
    ratios, base = _lender_ratios(history, broken=broken, **rest)
    if base.on_demand and any(note.startswith("Covenant breached") for ratio in ratios for note in ratio.notes):
        return _lender_ratios(history, broken=True, **rest)
    return ratios, base


def _lender_ratios(history: History, *, sector: str | None = None, sector_decides: bool = False, loan: Fig | None = None, new_loan: Fig | None = None, seasonal: bool = False, stopped: bool = False, broken: bool = False) -> tuple[list[Ratio], Base]:
    """loan: what stands behind the security, for L10. new_loan: the loan requested, for L3, L4 and L8 shown again with it."""
    figures = history.current
    get = figures.get
    base = clean_base(figures, history, seasonal=seasonal, stopped=stopped, broken=broken)
    period = figures.label
    ratios: list[Ratio] = []

    def add(code: str, value: Fig | None, **rest) -> None:
        ratios.append(make_ratio(code, value, sector=sector, sector_decides=sector_decides, period=period, **{"basis": None, **rest}))

    def leverage(code: str, debt: Fig | None, ebitda: Fig | None, basis: str, **rest) -> None:
        """EBITDA of zero or less has no meaning in a ratio (A2.1 #8). With loans or bonds it is still the worst level, also with net cash. Leases alone give no level (A3.3)."""
        if debt is None or ebitda is None:
            return add(code, None, basis=basis, **rest)
        if ebitda.value <= 0:
            loans = base.borrowings is not None and base.borrowings.value > 0
            notes = ("EBITDA is zero or negative",) if loans or debt.value <= 0 else ("EBITDA is zero or negative. Only leases are owed, so there is no level", LEASES_ONLY)
            return add(code, None, result=NOT_MEANINGFUL, level="high" if loans else None, basis=basis, inputs=debt.facts + ebitda.facts, notes=notes, **rest)
        add(code, debt / ebitda, basis=basis, **rest)

    base_now = strain(base, "base")
    for case in ("base", "downside", "severe"):
        now = base_now if case == "base" else strain(base, case)
        shown = {} if case == "base" else {"level": None}
        numbers = covers(base, case)
        for code, value, nothing in (("L1", debt_service_cover(base, now), "The company has no debt to pay in the year"), ("L16", interest_only_cover(now), "The company has no interest to pay"), ("L17", cash_cover(base, now), "Nothing has to be paid in the next 12 months")):
            if numbers[code] is not None and numbers[code].is_infinite():
                losing = numbers[code] < 0
                notes = (nothing, *(("The business loses cash, so this counts as below 1.00x",) if losing else ()))
                add(code, None, result=NOT_MEANINGFUL, level=("high" if losing else "healthy") if case == "base" else None, case=case, basis=base.basis, notes=notes, inputs=(now.before_debt or now.after_interest).facts)
            else:
                add(code, _with_shortfall(value, now) if code == "L16" else value, case=case, basis=base.basis, **shown)
    if base.unproven_lines:
        add("L17", cash_cover(base, base_now, unproven=False), variant="without unproven lines", basis=base.basis, sets_level=False)
    if base.owner_line:
        add("L17", cash_cover(base, base_now, owner_line=True), variant=OWNER_LINE, basis=base.basis, sets_level=False)
    if base.on_demand and base.debt_due:
        add("L17", cash_cover(replace(base, debt_due=base.debt_due + base.on_demand), base_now), variant=ON_DEMAND, basis=base.basis, sets_level=False)
    if base.maintenance and base.maintenance.estimate and base_now.ebitda and base.tax and (due := debt_service(base, base_now)) and due.value > 0:
        add("L1", (base_now.ebitda - base.tax) / due, variant="without the maintenance capex estimate", basis=base.basis, sets_level=False)

    # A loss without cash in the newest part-year. It may be taken out only if a source shows that it won't repeat (A2.1), so it is shown beside the main result and sets no level
    lost = history.part_year_loss
    without_loss = replace(base, ebitda=base.ebitda + lost) if lost and lost.value > 0 and base.ebitda and base.basis == "unadjusted" and not stopped else None
    if without_loss:
        for case in ("base", "downside", "severe"):
            now = strain(without_loss, case)
            for code, value in (("L1", debt_service_cover(without_loss, now)), ("L16", interest_only_cover(now))):
                if value:
                    add(code, value, case=case, variant=LOSS_ADDED_BACK, basis=base.basis, sets_level=False, **({} if case == "base" else {"level": None}))
        if base.interest and base.interest.value > 0:
            add("L13", without_loss.ebitda / base.interest, variant=LOSS_ADDED_BACK, basis=base.basis, sets_level=False)
            if base.clean_ebit:
                add("L2", (base.clean_ebit + lost) / base.interest, variant=LOSS_ADDED_BACK, sets_level=False)
        told = f"A loss of {history.current.currency or ''} {(lost.value / 10**6).quantize(Decimal('0.1')):,f} million that used no cash is still inside the ratios that decide, because the rules take a loss out only if a source shows that it won't repeat. The ratios with it added back stand beside them"
        if told not in history.notes:
            history.notes.append(told)

    # Impairment of intangibles uses no cash, but it often comes back every year. So it stays a cost in every ratio that decides (Hans and Dixon, 2 January 2027)
    adjusted = replace(base, ebitda=base.ebitda + base.intangibles) if base.intangibles and base.ebitda else None
    if adjusted:
        now = strain(adjusted, "base")
        for code, value in (("L1", debt_service_cover(adjusted, now)), ("L16", interest_only_cover(now)), ("L13", adjusted.ebitda / base.interest if base.interest and base.interest.value > 0 else None)):
            if value and not value.value.is_infinite():
                add(code, value, variant=INTANGIBLES_ADDED_BACK, basis=base.basis, sets_level=False)

    # L2 and L13. A loss gives a negative number, below every minimum. Without interest, only the sign counts.
    for code, top, loss in (("L2", base.clean_ebit, "Operating loss"), ("L13", base.ebitda, "EBITDA is zero or negative")):
        basis = base.basis if code == "L13" else None
        if top is None or (base.interest is None and top.value >= 0):
            add(code, None, basis=basis)
        elif base.interest is None or base.interest.value <= 0:
            notes = (*(("The company has no interest to pay",) if base.interest else ()), *((loss,) if top.value < 0 else ()))
            add(code, None, result=NOT_MEANINGFUL, level="high" if top.value < 0 else "healthy", basis=basis, inputs=top.facts, notes=notes)
        else:
            add(code, top / base.interest, basis=basis, notes=(loss,) if top.value < 0 else ())
    if base.ebit and base.interest and base.interest.value > 0:
        if base.clean_ebit is not base.ebit:
            add("L2", base.ebit / base.interest, variant="with one-off gains", sets_level=False)
        if impaired := plus(get("impairment_losses"), get("impairment_of_intangibles")):
            add("L2", (base.ebit + impaired) / base.interest, variant="before impairment", sets_level=False)

    leverage("L3", base.net_debt, base.leverage_ebitda, base.basis)
    leverage("L4", base.total_debt, base.leverage_ebitda, base.basis)
    if base.other_ebitda:
        other = "unadjusted" if base.basis == "adjusted" else "adjusted"
        leverage("L3", base.net_debt, base.other_ebitda, other, variant=other, sets_level=False)
        leverage("L4", base.total_debt, base.other_ebitda, other, variant=other, sets_level=False)
    if adjusted and base.leverage_ebitda:
        leverage("L3", base.net_debt, base.leverage_ebitda + base.intangibles, base.basis, variant=INTANGIBLES_ADDED_BACK, sets_level=False)
        leverage("L4", base.total_debt, base.leverage_ebitda + base.intangibles, base.basis, variant=INTANGIBLES_ADDED_BACK, sets_level=False)
    if without_loss and base.leverage_ebitda:
        leverage("L3", base.net_debt, base.leverage_ebitda + lost, base.basis, variant=LOSS_ADDED_BACK, sets_level=False)
        leverage("L4", base.total_debt, base.leverage_ebitda + lost, base.basis, variant=LOSS_ADDED_BACK, sets_level=False)
    if (write_downs := get("inventory_write_downs")) and base.leverage_ebitda:
        leverage("L3", base.net_debt, base.leverage_ebitda + write_downs, base.basis, variant="inventory write-downs added back", sets_level=False)
    if new_loan and base.leverage_ebitda and base.total_debt:  # Our own loan never sets a level here (A3.2)
        leverage("L4", base.total_debt + new_loan, base.leverage_ebitda, base.basis, variant=OUR_LOAN, sets_level=False)
        if base.net_debt:
            leverage("L3", base.net_debt + new_loan, base.leverage_ebitda, base.basis, variant=OUR_LOAN, sets_level=False)
    if base.ebitda:
        line = {"name": "EBITDA", "unit": "currency", "formula": "Operating profit + depreciation + amortisation, without one-offs", "sets_level": False, "period": period, "basis": base.basis}
        ratios.append(make_ratio("EBITDA", base.ebitda, **line))
        if base.reported_ebitda:
            ratios.append(make_ratio("EBITDA", base.reported_ebitda, variant="as reported", **line))
        if adjusted:
            ratios.append(make_ratio("EBITDA", adjusted.ebitda, variant=INTANGIBLES_ADDED_BACK, **line))
            ratios.append(make_ratio("INTANGIBLES_IMPAIRED", base.intangibles, name="Impairment of intangibles", unit="currency", formula="Impairment and write-offs of intangibles, a cost in EBITDA", sets_level=False, period=period,
                                     notes=("It used no cash, but it can mean that an investment failed",)))
        if without_loss:
            ratios.append(make_ratio("EBITDA", without_loss.ebitda, variant=LOSS_ADDED_BACK, **line))
        if dividends := get("associate_dividends_received"):
            ratios.append(make_ratio("EBITDA", base.ebitda + dividends, variant="with cash dividends from associates and joint ventures", **line))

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
        if base.owner_line and sources and base.debt_due:
            add("L5", (sources + base.owner_line) / base.debt_due, variant=OWNER_LINE, sets_level=False)
    if base.owner:  # Shown both ways (A3.3)
        without = clean_base(figures, history, seasonal=seasonal, stopped=stopped, broken=broken, owner=False)
        add("L17", cash_cover(without, strain(without, "base")), variant=NO_OWNER_LOAN, basis=base.basis, sets_level=False)
        if without.debt_due and without.debt_due.value > 0 and base.cash:
            add("L5", plus(without.cash, without.lines, without.unproven_lines) / without.debt_due, variant=NO_OWNER_LOAN, sets_level=False)
    current, liabilities = get("current_assets"), get("current_liabilities")
    has_current = current and liabilities and liabilities.value > 0
    add("L6", current / liabilities if has_current else None)
    add("L7", (current - get("inventory")) / liabilities if has_current and get("inventory") else None)

    # L8: perpetual securities count in full as debt (A2.1 #15).
    equity, perpetual = get("total_equity"), get("perpetual_securities")
    if base.net_debt and equity:
        def gearing(share: Decimal, extra: Fig | None = None) -> Fig | None:
            part = perpetual * share if perpetual else None
            debt = base.net_debt + extra if extra else base.net_debt
            top, bottom = (debt + part, equity - part) if part else (debt, equity)
            return top / bottom if bottom.value > 0 else None
        main = gearing(Decimal(1))
        if main is None:
            add("L8", None, result=NOT_MEANINGFUL, level="high" if base.net_debt.value > 0 else None, inputs=equity.facts, notes=("Equity is zero or negative",))
        else:
            add("L8", main)
            if new_loan:
                add("L8", gearing(Decimal(1), new_loan), variant=OUR_LOAN, sets_level=False)
        if perpetual:
            add("L8", gearing(ZERO), variant="as reported", sets_level=False)
            add("L8", gearing(Decimal("0.5")), variant="half of perpetuals as debt", sets_level=False)
    else:
        add("L8", None)
    assets, owed = get("total_assets"), get("total_liabilities")
    if owed is None and assets and equity:
        owed = (assets - equity).noted("Total liabilities worked out as total assets - total equity")
    # L9 leaves out customers' advances, like the source of its 70% line. The plain ratio is shown beside it.
    advances = get("customer_advances") or get("pre_sale_deposits")
    if not (assets and owed and assets.value > 0):
        add("L9", None)
    elif advances and advances.value >= assets.value:
        add("L9", None, result=NOT_MEANINGFUL, level="high", inputs=assets.facts + advances.facts, notes=("Customers' advances are as large as total assets",))
    else:
        add("L9", (owed - advances) / (assets - advances) if advances else (owed / assets).noted("Customers' advances weren't found, so none are taken off"))
    if advances and advances.value > 0 and assets and owed and assets.value > 0:
        add("L9", owed / assets, variant="plain, with customers' advances", sets_level=False)

    if loan and get("collateral_value") and get("collateral_value").value > 0:
        prior = get("prior_ranking_debt")
        top = loan + prior if prior else loan.noted("No prior-ranking debt was found on the asset")
        add("L10", top / get("collateral_value"))
    add("L11", largest_customer(figures))
    add("L12", working_capital_change(history))
    related, revenue = get("related_party_sales"), get("revenue")
    add("L19", related / revenue if related and revenue and revenue.value > 0 else None)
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
        shocked = now.before_debt / (debt_service(base, now) * part) if cover else None
        pushed_l1 = bool(cover and shocked and cover.value >= 1 and shocked.value < 1)
        pushed_l3 = False
        if base.net_debt and base.leverage_ebitda and base.leverage_ebitda.value > 0:
            before, after = base.net_debt / base.leverage_ebitda, (base.net_debt + extra) / base.leverage_ebitda
            pushed_l3 = grade("L3", before.value) != "high" and grade("L3", after.value) == "high"
        if pushed_l1 or pushed_l3:
            level = "high"
            notes.append("A 10% currency move pushes " + ("L1 below 1.00x" if pushed_l1 else "L3 into High"))
    return make_ratio("L14", share, level=level, notes=tuple(notes), period=period)


def _hidden_debt(base: Base, guarantees: Fig | None, loans: Fig | None, assets: Fig | None, sector: str | None, period: str) -> Ratio:
    """L15 is High if L3 or L4 is High once the guarantees are added to debt, also if it was High before."""
    outside = plus(guarantees, loans)
    if outside is None or assets is None or assets.value <= 0:
        return make_ratio("L15", None, period=period)
    share = outside / assets
    level, notes, ebitda = grade("L15", share.value), [], base.leverage_ebitda
    if level == "warning" and ebitda:
        for code, debt in (("L3", base.net_debt), ("L4", base.total_debt)):
            total = plus(debt, guarantees) if debt else None
            if total is None:
                continue
            owed = base.borrowings is not None and base.borrowings.value > 0 or bool(guarantees and guarantees.value > 0)
            if (total.value > 0 and owed) if ebitda.value <= 0 else grade(code, (total / ebitda).value) == "high":
                level = "high"
                notes.append(f"With the guarantees added to debt, {code} is High")
    return make_ratio("L15", share, level=level, notes=tuple(notes), period=period)


def shown_again(base: Base, words: str, period: str) -> list[Ratio]:
    """L1, L16 and L17 of a second run, beside the first. They never set a level."""
    made = []
    for case in ("base", "downside"):
        now = strain(base, case)
        for code, value in (("L1", debt_service_cover(base, now)), ("L16", interest_only_cover(now)), ("L17", cash_cover(base, now))):
            if value:
                made.append(make_ratio(code, value, case=case, variant=words, basis=base.basis, sets_level=False, period=period, **({} if case == "base" else {"level": None})))
    return made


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
        gap, limit = self.value.value - self.limit.value, abs(self.limit.value)
        change = gap / limit if limit else Decimal((gap > 0) - (gap < 0))  # Of a limit of zero, such as "no net debt", there is no percentage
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
        return base.borrowings / base.leverage_ebitda if base.borrowings and base.leverage_ebitda and base.leverage_ebitda.value > 0 else None
    if covenant.code == "L3":
        return base.net_debt / base.leverage_ebitda if base.net_debt and base.leverage_ebitda and base.leverage_ebitda.value > 0 else None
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
