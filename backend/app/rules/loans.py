"""Borrower types, loan periods T1 to T4, and the SME and corporate application rules (A3.10, A3.11)."""
from __future__ import annotations

import re
from datetime import date
from dataclasses import dataclass, field, replace
from decimal import Decimal

from ..schemas import Intake, Ratio
from ..settings import config
from .figures import D, Fig, lowest, plus
from .lender import Base, Strain, less
from .levels import make_ratio

ONE, ZERO = Decimal(1), Decimal(0)
# A whole answer that says nothing yet. "Pending sale of Unit 5, contract signed" is a real answer, so every word has to fit
_NO_ANSWER = re.compile(r"(\b(we|i|it|is|are|will|to|be|have|has|still|yet|later|soon|currently|no|not|don'?t|do|under|answer|idea|known|know|sure|decided?|decide|confirm(ed)?|confirming|determined?|advised?|agreed|"
                        r"provided|found|given|applicable|available|discussion|discussed|unknown|undecided|unconfirmed|pending|none|nil|n/?a|t\.?b\.?[acd])\b[\s,./-]*)+|[\W_]*|(暂|暫|尚|仍|还|還)?(待|未|不)(定|知|详|詳|确定|確定|确认|確認|决定|決定|提供|清楚|适用|適用)|(没有|沒有|无|無)", re.I)


def answered(text: str | None) -> str:
    """The answer, or nothing if it only says that there is none yet, such as "To be confirmed", "unknown" or "?"."""
    words = (text or "").strip()
    return "" if _NO_ANSWER.fullmatch(words.strip(" .。!?？（）()")) else words


def classify(intake: Intake, *, listed: bool, stated: str | None = None) -> tuple[str, list[str]]:
    """new_business, startup, sme or large, read from the top (A3.10), with any assumption made.

    stated is the type the user chose. It fills in what the intake answers leave open, and never overrules them.
    """
    rule, assumed = config()["sme"], []
    if listed:
        return "large", assumed
    young = D(intake.years_trading) < config()["borrower"]["new_business_years"] if intake.years_trading is not None else stated == "new_business"
    if intake.is_new_holding_company and intake.business_years_trading is not None:  # It takes the age of the business below it (A3.10)
        young = D(intake.business_years_trading) < config()["borrower"]["new_business_years"]
        assumed.append("This is a new holding company above an existing business, so the business's own age counts")
    if young:
        return "new_business", assumed
    if intake.relies_on_investors or (intake.relies_on_investors is None and stated == "startup"):
        return "startup", assumed
    if intake.group_sales_hkd is not None and D(intake.group_sales_hkd) > rule["group_sales_max_hkd"]:
        return "large", assumed
    limit = rule["manufacturing_staff_below"] if intake.is_manufacturer else rule["other_staff_below"]
    if intake.staff is not None and intake.staff >= limit:
        return "large", assumed  # The figure that is known is over its limit, so nothing is assumed
    if intake.staff is None or intake.group_sales_hkd is None:
        if stated in ("large", "sme") and intake.staff is None:
            return stated, assumed
        assumed.append("Staff numbers or group sales aren't known, so this unlisted company is treated as an SME")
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
class CoverTest:
    """T3 for one set of figures. pass covers a changed period or cash already held too: then a condition says so."""
    state: str  # pass, fail or unknown
    ratio: Ratio
    conditions: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)


@dataclass
class LoanCheck:
    ratios: list[Ratio] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)  # The loan isn't offered at all. No other run can change that
    cover: CoverTest | None = None
    conditions: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Terms:
    """The loan requested, and the periods that T1 and T2 allow."""
    amount: Decimal | None
    rate: Decimal | None
    asked: int  # Months
    longest: int
    possible: int | None  # With the government-backed guarantee
    life: int | None
    balloon: Decimal = ZERO
    interest_only: bool = False

    def limit(self, *, guarantee: bool = False) -> int:
        months = self.possible if guarantee and self.possible else self.longest
        return max(1, min(months, self.life - 1)) if self.life else months


def _cover(cash: Fig, dues: list[Decimal]) -> list[Decimal]:
    """T3 for each year, without cash already held."""
    return [cash.value / due if due > 0 else (Decimal(999) if cash.value >= 0 else Decimal(-999)) for due in dues]


def _lasts(cash: Decimal, dues: list[Decimal], held: Decimal, line: Decimal, rate: Decimal, open_years: int | None) -> bool:
    """Whether cash already held, and then a committed bank line, get the loan through every year (A3.10).

    What is left is carried forward. Money drawn from the line costs interest, and is paid back when there is cash or when the line ends.
    """
    carried, drawn = held, ZERO
    for year, due in enumerate(dues, 1):
        room = line if open_years is None or year <= open_years else ZERO
        need = due + drawn * rate + (ZERO if room else drawn)
        have = cash + carried
        if room == 0:
            drawn = ZERO
        if have >= need:
            back = min(have - need, drawn)
            carried, drawn = have - need - back, drawn - back
            continue
        drawn += (need - have) / (1 - rate) if rate < 1 else line + 1  # The part drawn costs interest in the same year
        carried = ZERO
        if drawn > room:
            return False
    return True


def other_repayments(base: Base, schedule: dict[int, Fig], years: int) -> tuple[list[Decimal], bool]:
    """Principal due on other debt in each year, and whether any later year is an estimate.

    A debt list is used as it is only if it adds up to all the debt that is owed. A live run found a table of GDS's bank loans that left
    out its bonds and leases. For any other list, and for a year that it doesn't show, this year's repayment is the least that is
    assumed. No more is ever repaid than is owed. Money owed to an owner has no repayment date, so it counts once, in year 1.
    """
    owner = base.owner.value if base.owner else Decimal(0)
    first = max(Decimal(0), base.principal.value - owner) if base.principal else Decimal(0)
    left = max(Decimal(0), base.borrowings.value - owner) if base.borrowings else None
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
    amounts[0] += owner
    return amounts, guessed


def repayment_plans(base: Base, cash: Fig | None, yearly_costs: Decimal, schedule: dict[int, Fig], start: date | None, years: int, currency: str | None) -> list[str]:
    """Other debt that falls due during our loan and that a year's cash can't cover. Each one needs a plan six months before (approved on 2 January 2027).

    This also holds if an exception leaves the repayments out of the cover tests: the debt is still owed.
    """
    if cash is None:
        return []
    money = lambda amount: f"{currency or ''} {(amount / 10**6).quantize(Decimal('0.1')):,f} million".strip()  # noqa: E731
    held, asked, known = base.cash.value if base.cash else ZERO, [], ZERO
    for year in range(1, years + 1):
        owed = base.principal.value if year == 1 and base.principal else schedule[year].value if year in schedule else ZERO
        known += owed
        ready = max(ZERO, held + cash.value - yearly_costs)
        if owed > ready and owed > 0:
            when = None if start is None or year == 1 else add_months(start, 12 * (year - 1) - 6)
            asked.append(f"Get a signed repayment or refinancing plan for the {money(owed)} of other debt due in year {year}{f', by {when}' if when else ', before any money goes out'}. Cash covers only {money(ready)} of it")
        held = max(ZERO, ready - owed)
    known += sum((due.value for year, due in schedule.items() if year > years), ZERO)
    left = base.borrowings.value - known if base.borrowings else ZERO
    if base.borrowings and left > base.borrowings.value * config()["compare"]["debt_parts_tolerance"] and left > max(ZERO, cash.value - yearly_costs):
        asked.append(f"Get the full repayment list of all other debt, before any money goes out. {money(left)} has no known repayment year yet, and it could fall due during this loan")
    return asked


def add_months(day: date, months: int) -> date:
    year, month = divmod(day.month - 1 + months, 12)
    return date(day.year + year, month + 1, min(day.day, 28))


def loan_terms(intake: Intake, kind: str, base: Base, amount: Fig | None) -> Terms | None:
    """None if this loan isn't offered to this borrower."""
    facility = intake.facility_type or "general"
    longest = longest_period(kind, facility, intake, with_guarantee=bool(intake.government_guarantee))
    if longest is None:
        return None
    rate = D(intake.interest_rate) if intake.interest_rate else base.average_rate.value if base.average_rate else None
    return Terms(amount.value if amount else None, rate, intake.tenor_months or longest, longest, longest_period(kind, facility, intake, with_guarantee=True), intake.asset_life_months if facility in ("equipment", "property") else None,
                 D(intake.balloon_share) if intake.balloon_share else ZERO, facility == "working_capital")


def check_loan(intake: Intake, kind: str, base: Base, now: Strain, *, amount: Fig | None, excuse_repayments: bool, schedule: dict[int, Fig] | None = None, trade: Fig | None = None) -> LoanCheck:
    """T1 to T4. Skipped by the caller if there is no amount or purpose. amount: the loan, in the currency of the accounts.
    schedule: principal due on other debt in year 2, 3… trade: trade and gold loans that are renewed against stock and invoices."""
    check = LoanCheck()
    facility = intake.facility_type or "general"
    if intake.facility_type is None:
        check.assumptions.append("No facility type was given, so it is treated as a general loan")
    terms = loan_terms(intake, kind, base, amount)
    if terms is None:
        check.ratios.append(_check("T1", "Not offered", "high"))
        check.refused.append(f"A {facility.replace('_', ' ')} loan isn't offered to this type of borrower (T1)")
        return check
    tenor, longest, possible, life = terms.asked, terms.longest, terms.possible, terms.life
    if intake.tenor_months is None:
        check.assumptions.append(f"No loan period was given, so the longest one allowed ({longest} months) is used")

    # T1: the period is within the table.
    if tenor > longest:
        extra = f", or up to {possible} months once the government-backed guarantee is in place" if possible and possible > longest else ""
        check.conditions.append(f"Shorten the loan from {tenor} to {longest} months or less (T1){extra}")
    check.ratios.append(_check("T1", f"{tenor} months, longest allowed {longest}", "healthy" if tenor <= longest else "warning"))

    # T2: shorter than the asset's useful life.
    if life:
        if tenor >= life:
            check.conditions.append(f"The loan must be shorter than the asset's useful life of {life} months (T2)")
        check.ratios.append(_check("T2", f"{tenor} months, asset life {life}", "healthy" if tenor < life else "warning"))
    elif facility == "equipment":
        check.conditions.append("Confirm the asset's useful life, so the loan is shorter than it (T2)")
        check.ratios.append(_check("T2", "Not found", None, "not_found"))

    if intake.interest_rate is None and terms.rate is not None:
        check.assumptions.append(f"No interest rate was given, so the company's average borrowing cost ({(terms.rate * 100).quantize(Decimal('0.01'))}%) is used")
    if terms.interest_only and not answered(intake.repayment_source):
        check.conditions.append("Name the sales or receivables that will repay the working capital line (T3)")
    check.cover = test_cover(terms, base, now, excuse_repayments=excuse_repayments, schedule=schedule or {}, trade=trade)
    check.ratios.append(check.cover.ratio)
    check.conditions += check.cover.conditions

    # T4: a large final payment needs a named cash source.
    balloon = D(intake.balloon_share) if intake.balloon_share else Decimal(0)
    if balloon > 0:
        source = answered(intake.final_payment_source)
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
    "T3": ("Cash cover in every year", "(EBITDA - cash tax - maintenance capex + cash carried forward) / (interest + repayments and lease payments, on this loan and other debt)"),
    "T4": ("Final payment", "The borrower names the cash that will repay it"),
}


def _check(code: str, text: str, level: str | None, result: str = "ok", value: Fig | None = None, **rest) -> Ratio:
    name, formula = _CHECKS[code]
    ratio = make_ratio(code, value, result=result, level=level, name=name, formula=formula, **rest)
    return ratio if value else ratio.model_copy(update={"display": text})


def test_cover(terms: Terms, base: Base, now: Strain, *, excuse_repayments: bool, schedule: dict[int, Fig], trade: Fig | None = None, lost_income: Decimal = ZERO, variant: str = "main") -> CoverTest:
    """T3 (A3.10): cash covers interest and repayments in every year. First without cash already held, then with it.

    excuse_repayments: an exception of A2.2 or the rule for strong borrowers leaves out what other lenders are owed, but never an owner's loan or lease payments.
    trade: trade and gold loans renewed against stock and invoices, of which only the interest counts. lost_income: income that may not last.
    """
    cash, notes = now.before_debt, []
    if cash is None or terms.amount is None or terms.rate is None:
        return CoverTest("unknown", _check("T3", "Not found", None, "not_found", variant=variant), ["Give the missing cash flow or loan terms, so cover can be checked in every year (T3)"])
    cash = cash - lost_income
    others = replace(base, principal=less(base.principal, trade) if base.principal else None, borrowings=less(base.borrowings, trade) if base.borrowings else None) if trade and not excuse_repayments else base
    each_year = plus(now.interest, base.new_interest, base.leases_due)
    fixed, owner = each_year.value if each_year else ZERO, base.owner.value if base.owner else ZERO

    def repaid(years: int) -> tuple[list[Decimal], bool]:
        return ([owner] + [ZERO] * (years - 1), False) if excuse_repayments else other_repayments(others, schedule, years)

    def dues(months: int) -> list[Decimal]:
        own = yearly_payments(terms.amount, terms.rate, months, terms.balloon, terms.interest_only)
        return [payment + fixed + other for payment, other in zip(own, repaid(len(own))[0])]

    held, line = base.cash.value if base.cash else ZERO, base.lines.value if base.lines else ZERO
    minimum, line_rate = config()["schedule_cover_at_least"], base.average_rate.value if base.average_rate else terms.rate

    def outcome(months: int) -> str | None:
        """yes, cash (with cash already held), line (with a bank line as well), or None."""
        due = dues(months)
        if min(_cover(cash, due)) >= minimum:
            return "yes"
        if _lasts(cash.value, due, held, ZERO, ZERO, None):
            return "cash"
        return "line" if line > 0 and _lasts(cash.value, due, held, line, line_rate, base.line_years) else None

    top = terms.limit()
    shown = terms.asked if terms.asked <= top else top
    guessed = repaid(-(-shown // 12))[1]
    if guessed:
        notes.append("Estimate: no list of all debt by year was found, so other debt is repaid at this year's rate or faster, until it is gone")
    if excuse_repayments:
        notes.append("Repayments to other lenders are left out, because a refinancing or strong borrower rule applies")
    elif trade:
        notes.append("Trade and gold loans that are renewed against stock and invoices count with their interest only, up to the value behind them")
    if base.leases_due and base.leases_due.value > 0:
        notes.append("Lease payments are counted at this year's amount in every year")
    if shown != terms.asked:
        notes.append(f"Shown for {shown} months, because {terms.asked} months isn't allowed (T1, T2)")
    facts = [*cash.facts, *(each_year.facts if each_year else ()), *(() if excuse_repayments or not base.principal else base.principal.facts), *(() if excuse_repayments else (fact for due in schedule.values() for fact in due.facts)), *(trade.facts if trade else ())]
    value = Fig(min(_cover(cash, dues(shown))), tuple(dict.fromkeys(facts)), bool(cash.estimate or guessed or (each_year and each_year.estimate) or (not excuse_repayments and base.principal and base.principal.estimate) or (trade and trade.estimate)), tuple(notes))
    first = outcome(shown) if shown == terms.asked else None
    ratio = _check("T3", "", {"yes": "healthy", None: "high"}.get(first, "warning"), value=value, variant=variant)
    keep = {"yes": "", "cash": "Keep the cash already held in place", "line": "Keep the cash already held and the committed bank lines in place" + ("" if base.line_years else ", and prove the date on which the lines end")}
    if first == "yes":
        return CoverTest("pass", ratio)
    if first:
        return CoverTest("pass", ratio, [f"The loan is covered every year only by using cash already held{' and bank lines' if first == 'line' else ''}. {keep[first]} (T3)"])
    # Every whole number of years that T1 and T2 allow, and the longest period that both allow. Longer means smaller payments, but more years of other debt.
    for guarantee in (False, True):
        most = terms.limit(guarantee=guarantee)
        if guarantee and most <= top:
            break
        periods = [months for months in sorted({most, *range(12, most + 1, 12)}, reverse=True) if months != terms.asked and (not guarantee or months > top)]
        results = {months: outcome(months) for months in periods}
        for wanted in ("yes", "cash", "line"):
            if (months := next((months for months in periods if results[months] == wanted), None)) is None:
                continue
            text = f"Change the period to {months} months, so cash covers every year (T3)" + (", with the government-backed guarantee in place first" if guarantee else "")
            return CoverTest("pass", ratio, [text + (f". {keep[wanted]}" if keep[wanted] else "")])
    return CoverTest("fail", ratio)


test_cover.__test__ = False  # Not a pytest test, despite the name
NO_SCHEDULE = "Cash doesn't cover interest and repayments in every year on any schedule we allow (T3)"


def trade_loans(base: Base, get, *, developer: bool, presumed: bool = False) -> Fig | None:
    """Trade and gold loans, up to the book value of the stock and invoices behind them (A3.10).

    presumed: the papers don't say what kind of loan it is, so all short-term borrowings of a business that buys and sells goods are tried as trade loans.
    """
    stock, invoices = None if developer else get("inventory"), get("receivables")  # Property held for sale is never stock here
    owed = get("trade_loans")
    if presumed:
        owed = None if owed or not stock or stock.value <= 0 or not base.principal else less(base.principal, base.owner) if base.owner else base.principal
    if owed is None or owed.value <= 0:
        return None
    behind = get("pledged_stock_and_invoices") or plus(stock, invoices)
    if behind is None:
        return None
    if get("pledged_stock_and_invoices") is None:
        behind = behind.noted("The accounts don't say what is pledged for the trade loans, so all stock and customer invoices are counted once", estimate=True)
    return lowest(owed, behind)


def application_conditions(intake: Intake, kind: str, *, listed: bool, secured: bool, has_accounts: bool, has_statements: bool, turnover_hkd: Decimal | None, owner_run: str = "") -> tuple[list[str], bool]:
    """Step 3 of A3.11. Returns the conditions, and whether there is too little to decide. owner_run: yes, company (another company is the owner), or nothing if it isn't known."""
    conditions: list[str] = []
    sme = kind in ("sme", "startup")
    if sme and not has_accounts and not has_statements:
        return conditions, True
    if sme and not has_accounts:
        conditions.append("No audited accounts. Cash flow was estimated from bank statements, so get audited accounts")
    if sme and not intake.sole_proprietor and not intake.owner_guarantee_signed:
        conditions.append("Get the guarantee of the company that owns it signed" if owner_run.startswith("company") else "Get the owner's or director's personal guarantee signed")
    elif not sme and not listed and not intake.owner_guarantee_signed and owner_run.startswith(("yes", "true", "company")):  # Any unlisted company run by its owner
        conditions.append("Get the guarantee of the company that owns it signed" if owner_run.startswith("company") else "Get the personal guarantee signed of the owner who runs the company")
    covered = not listed and (turnover_hkd is None or turnover_hkd <= config()["borrower"]["credit_agency_turnover_hkd_at_most"])
    if sme and covered and not intake.credit_check_consent:
        conditions.append("Get signed consent for a credit agency check")
    if not sme and secured and intake.negative_pledge and not intake.negative_pledge_waived:
        conditions.append("Get a written waiver of the negative pledge in the existing loan")
    return conditions, False
