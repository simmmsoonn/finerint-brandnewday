"""Borrower types, loan periods T1 to T4, and the SME and corporate application rules (A3.10, A3.11)."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..schemas import Intake, Ratio
from ..settings import config
from .figures import D, Fig, plus
from .lender import Base, Strain
from .levels import make_ratio

ONE = Decimal(1)


def classify(intake: Intake, *, listed: bool, stated: str | None = None) -> tuple[str, list[str]]:
    """new_business, startup, sme or large, read from the top (A3.10), with any assumption made.

    stated is the type the user chose. It fills in what the intake answers leave open, and never overrules them.
    """
    rule, assumed = config()["sme"], []
    if listed:
        return "large", assumed
    young = D(intake.years_trading) < config()["borrower"]["new_business_years"] if intake.years_trading is not None else stated == "new_business"
    if young:
        return "new_business", assumed
    if intake.relies_on_investors or (intake.relies_on_investors is None and stated == "startup"):
        return "startup", assumed
    if intake.group_sales_hkd is not None and D(intake.group_sales_hkd) > rule["group_sales_max_hkd"]:
        return "large", assumed
    if intake.staff is None or intake.group_sales_hkd is None:
        if stated in ("large", "sme") and intake.staff is None:
            return stated, assumed
        assumed.append("Staff numbers or group sales aren't known, so this unlisted company is treated as an SME")
    limit = rule["manufacturing_staff_below"] if intake.is_manufacturer else rule["other_staff_below"]
    if intake.staff is not None and intake.staff >= limit:
        return "large", assumed
    return "sme", assumed


def longest_period(kind: str, facility: str, intake: Intake, *, with_guarantee: bool) -> int | None:
    """Months, or None if the loan isn't offered."""
    table = config()["loan_periods"][kind]
    if kind == "startup" and facility == "general" and not intake.recent_equity_round:
        return None
    longest = table.get(facility)
    if facility == "equipment" and with_guarantee and "equipment_guaranteed" in table:
        longest = table["equipment_guaranteed"]
    if facility == "equipment" and kind == "large" and intake.signed_contract_months and longest:
        longest = max(longest, intake.signed_contract_months - 1)  # The contract must last longer than the loan
    if facility == "property" and intake.is_car_park and longest:
        longest = min(longest, config()["car_park_months"])
    return longest


def yearly_payments(amount: Decimal, yearly_rate: Decimal, months: int, balloon: Decimal = Decimal(0), interest_only: bool = False) -> list[Decimal]:
    """Cash paid in each year of a loan repaid monthly, with an optional large payment at the end."""
    rate = yearly_rate / 12
    if interest_only:
        payments = [amount * rate] * months
    else:
        final = amount * balloon
        if rate == 0:
            level = (amount - final) / months
        else:
            shrink = (1 + rate) ** -months
            level = (amount - final * shrink) * rate / (1 - shrink)
        payments = [level] * months
        payments[-1] += final
    return [sum(payments[start:start + 12], Decimal(0)) for start in range(0, months, 12)]


@dataclass
class LoanCheck:
    ratios: list[Ratio] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)  # Reasons for "No lend"
    conditions: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)


def _cover(cash: Fig, dues: list[Decimal], start: Decimal | None) -> list[Decimal]:
    """T3 for each year. start is the cash already held, and what is left is carried forward. None gives the stricter first test, without either."""
    carried, results = start or Decimal(0), []
    for due in dues:
        results.append((cash.value + carried) / due if due > 0 else Decimal(999))
        carried = max(Decimal(0), cash.value + carried - due) if start is not None else Decimal(0)
    return results


def other_repayments(base: Base, schedule: dict[int, Fig], years: int) -> tuple[list[Decimal], bool]:
    """Principal due on other debt in each year, and whether any later year is an estimate.

    A debt list is used as it is only if it adds up to all the debt that is owed. A live run found a table of GDS's bank loans that left
    out its bonds and leases. For any other list, and for a year that it doesn't show, this year's repayment is the least that is
    assumed. No more is ever repaid than is owed.
    """
    first = base.principal.value if base.principal else Decimal(0)
    left = base.borrowings.value if base.borrowings else None
    complete = bool(schedule) and left is not None and first + sum((due.value for due in schedule.values()), Decimal(0)) >= left * (1 - config()["compare"]["debt_parts_tolerance"])
    amounts, guessed = [first], False
    left = max(Decimal(0), left - first) if left is not None else None
    for year in range(2, years + 1):
        listed = schedule[year].value if year in schedule else Decimal(0)
        due = listed if complete else max(listed, first)
        if left is not None:
            due = min(due, left)
            left -= due
        guessed = guessed or (not complete and due > 0)
        amounts.append(due)
    return amounts, guessed


def check_loan(intake: Intake, kind: str, base: Base, now: Strain, *, amount: Fig | None, excuse_repayments: bool, schedule: dict[int, Fig] | None = None) -> LoanCheck:
    """T1 to T4. Skipped by the caller if there is no amount or purpose. amount: the loan, in the currency of the accounts.
    schedule: principal due on other debt in year 2, 3…"""
    check = LoanCheck()
    facility = intake.facility_type or "general"
    if intake.facility_type is None:
        check.assumptions.append("No facility type was given, so it is treated as a general loan")
    guaranteed = bool(intake.government_guarantee)
    longest = longest_period(kind, facility, intake, with_guarantee=guaranteed)
    possible = longest_period(kind, facility, intake, with_guarantee=True)
    tenor = intake.tenor_months
    if longest is None:
        check.ratios.append(_check("T1", "Not offered", "high"))
        check.failed.append(f"A {facility.replace('_', ' ')} loan isn't offered to this type of borrower (T1)")
        return check
    if tenor is None:
        tenor = longest
        check.assumptions.append(f"No loan period was given, so the longest one allowed ({longest} months) is used")

    # T1: the period is within the table.
    if tenor > longest:
        extra = f", or up to {possible} months once the government-backed guarantee is in place" if possible and possible > longest else ""
        check.conditions.append(f"Shorten the loan from {tenor} to {longest} months or less (T1){extra}")
    check.ratios.append(_check("T1", f"{tenor} months, longest allowed {longest}", "healthy" if tenor <= longest else "warning"))

    # T2: shorter than the asset's useful life.
    life = intake.asset_life_months if facility in ("equipment", "property") else None
    if life:
        if tenor >= life:
            check.conditions.append(f"The loan must be shorter than the asset's useful life of {life} months (T2)")
        check.ratios.append(_check("T2", f"{tenor} months, asset life {life}", "healthy" if tenor < life else "warning"))
    elif facility == "equipment":
        check.conditions.append("Confirm the asset's useful life, so the loan is shorter than it (T2)")
        check.ratios.append(_check("T2", "Not found", None, "not_found"))

    _check_cover(check, intake, amount.value if amount else None, facility, base, now, tenor, longest, possible, life, excuse_repayments, schedule or {})

    # T4: a large final payment needs a named cash source.
    balloon = D(intake.balloon_share) if intake.balloon_share else Decimal(0)
    if balloon > 0:
        source = (intake.final_payment_source or "").strip()
        only_refinance = not source or ("refinanc" in source.lower() and len(source.split()) <= 6)
        if only_refinance:
            check.conditions.append("Name the cash that will repay the final payment. Refinancing alone isn't enough (T4)")
        check.ratios.append(_check("T4", source or "No source named", "warning" if only_refinance else "healthy"))
    if kind == "startup":
        check.conditions.append("A start-up gets Lend with conditions at best (A3.10)")
    return check


_CHECKS = {
    "T1": ("Loan period", "The period is within the table in A3.10"),
    "T2": ("Asset life", "The loan is shorter than the asset's useful life"),
    "T3": ("Cash cover in every year", "(EBITDA - cash tax - maintenance capex + cash carried forward) / (interest + repayments on this loan and other debt)"),
    "T4": ("Final payment", "The borrower names the cash that will repay it"),
}


def _check(code: str, text: str, level: str | None, result: str = "ok", value: Fig | None = None, **rest) -> Ratio:
    name, formula = _CHECKS[code]
    ratio = make_ratio(code, value, result=result, level=level, name=name, formula=formula, **rest)
    return ratio if value else ratio.model_copy(update={"display": text})


def _check_cover(check: LoanCheck, intake: Intake, amount: Decimal | None, facility: str, base: Base, now: Strain, tenor: int, longest: int, possible: int | None, life: int | None, excuse_repayments: bool, schedule: dict[int, Fig]) -> None:
    """T3. The team may change this rule soon (A14, items 69 and 72), so all of it is here and in the two small functions above."""
    cash = now.before_debt
    rate = D(intake.interest_rate) if intake.interest_rate else None
    notes: list[str] = []
    if rate is None and base.interest and base.borrowings and base.borrowings.value > 0:
        rate = base.interest.value / base.borrowings.value
        check.assumptions.append(f"No interest rate was given, so the company's average borrowing cost ({(rate * 100).quantize(Decimal('0.01'))}%) is used")
    if cash is None or amount is None or rate is None:
        check.ratios.append(_check("T3", "Not found", None, "not_found"))
        check.conditions.append("Give the missing cash flow or loan terms, so cover can be checked in every year (T3)")
        return
    interest_only = facility == "working_capital"
    if interest_only and not (intake.repayment_source or "").strip():
        check.conditions.append("Name the sales or receivables that will repay the working capital line (T3)")
    balloon = D(intake.balloon_share) if intake.balloon_share else Decimal(0)
    other_interest = now.interest.value if now.interest else Decimal(0)
    leave_out = excuse_repayments or interest_only
    guessed = not leave_out and other_repayments(base, schedule, -(-tenor // 12))[1]
    if guessed:
        notes.append("Estimate: no list of all debt by year was found, so other debt is repaid at this year's rate or faster, until it is gone")
    if excuse_repayments:
        notes.append("Repayments to other lenders are left out, because a refinancing or strong borrower exception applies")
    held = plus(base.cash, base.lines)
    minimum = config()["schedule_cover_at_least"]

    def covers(months: int, start: Decimal | None) -> list[Decimal]:
        own = yearly_payments(amount, rate, months, balloon, interest_only)
        others = [Decimal(0)] * len(own) if leave_out else other_repayments(base, schedule, len(own))[0]
        return _cover(cash, [payment + other_interest + other for payment, other in zip(own, others)], start)

    def passes(months: int) -> str | None:
        if min(covers(months, None)) >= minimum:
            return "yes"
        return "with cash already held" if held and min(covers(months, held.value)) >= minimum else None

    lowest_cover = min(covers(tenor, None))
    facts = [*cash.facts, *(now.interest.facts if now.interest else ()), *(() if leave_out or not base.principal else base.principal.facts), *(() if leave_out else (fact for due in schedule.values() for fact in due.facts))]
    value = Fig(lowest_cover, tuple(dict.fromkeys(facts)), cash.estimate or guessed or bool(not leave_out and base.principal and base.principal.estimate), tuple(notes))
    outcome = passes(tenor)
    level = {"yes": "healthy", "with cash already held": "warning"}.get(outcome, "high")
    check.ratios.append(_check("T3", "", level, value=value))
    if outcome == "yes":
        return
    if outcome:
        check.conditions.append("The loan is covered every year only by using cash already held. Keep that cash in place (T3)")
        return
    # Try the longest schedule that T1 and T2 allow. Longer means smaller payments.
    for limit, guarantee in ((longest, False), (possible, True)):
        if limit is None or (guarantee and limit <= longest):
            continue
        months = min(limit, life - 1) if life else limit
        if months > tenor and (better := passes(months)):
            text = f"Change the period to {months} months, so cash covers every year (T3)"
            if guarantee:
                text += ", with the government-backed guarantee in place first"
            if better != "yes":
                text += ", and keep the cash already held in place"
            check.conditions.append(text)
            return
    check.failed.append("Cash doesn't cover interest and repayments in every year on any schedule we allow (T3)")


def application_conditions(intake: Intake, kind: str, *, listed: bool, secured: bool, has_accounts: bool, has_statements: bool, turnover_hkd: Decimal | None) -> tuple[list[str], bool]:
    """Step 3 of A3.11. Returns the conditions, and whether there is too little to decide."""
    conditions: list[str] = []
    sme = kind in ("sme", "startup")
    if sme and not has_accounts and not has_statements:
        return conditions, True
    if sme and not has_accounts:
        conditions.append("No audited accounts. Cash flow was estimated from bank statements, so get audited accounts")
    if sme and not intake.sole_proprietor and not intake.owner_guarantee_signed:
        conditions.append("Get the owner's or director's personal guarantee signed")
    covered = not listed and (turnover_hkd is None or turnover_hkd <= config()["borrower"]["credit_agency_turnover_hkd_at_most"])
    if sme and covered and not intake.credit_check_consent:
        conditions.append("Get signed consent for a credit agency check")
    if not sme and secured and intake.negative_pledge and not intake.negative_pledge_waived:
        conditions.append("Get a written waiver of the negative pledge in the existing loan")
    return conditions, False
