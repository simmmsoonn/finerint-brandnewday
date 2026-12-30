"""Banks K1 to K9 and insurers N1 to N3 (Finance Reference A4.9). They replace L1 to L17 and most E ratios."""
from __future__ import annotations

from decimal import Decimal

from ..schemas import Intake, Ratio
from ..settings import config
from .equity import cost_of_equity, tax_rate
from .figures import Fig, Figures, History
from .levels import NOT_MEANINGFUL, grade, make_ratio

ZERO = Decimal(0)


def cet1_requirement(figures: Figures) -> Fig | None:
    """The bank's own requirement with its buffers (A4.9). A minimum without them would make the bank look further above it than it is."""
    stated, least = figures.get("cet1_requirement"), config()["bank"]["lowest_requirement_with_buffers"]
    if stated and stated.value >= least:
        return stated
    minimum, buffers = figures.get("cet1_minimum") or stated, figures.get("capital_buffers")
    if minimum and buffers:
        return (minimum + buffers).noted(f"The requirement is {(minimum.value * 100).normalize():f}% plus buffers of {(buffers.value * 100).normalize():f}%")
    return None


def one_off_gains_after_tax(figures: Figures) -> Fig | None:
    """Gains to leave out of K6 and K7 (A4.9). One-off losses stay in."""
    if after := figures.get("one_off_gains_after_tax"):
        return after
    gains = figures.get("one_off_gains")
    if gains is None:
        return None
    rate = tax_rate(figures)
    if rate:
        return (gains * (1 - rate.value)).noted("One-off gains taken out after tax at the bank's average tax rate", estimate=True)
    return gains.noted("One-off gains taken out in full, because the tax on them wasn't found", estimate=True)


def _without_gains(earned: Fig, figures: Figures) -> Fig | None:
    """ROE without one-off gains: the reported ROE, scaled by the profit that is left. None if there is nothing to take out."""
    gains, profit = one_off_gains_after_tax(figures), figures.get("net_profit")
    if gains is None or gains.value <= 0:
        return None
    if profit is None or profit.value == 0:
        return earned.noted("One-off gains were reported, but profit wasn't found, so they are still inside this ROE")
    return (earned * ((profit - gains) / profit)).noted("One-off gains are left out of ROE", estimate=True)


def _roe_gap(code: str, history: History, intake: Intake, lender: bool) -> list[Ratio]:
    """K6 leaves one-off gains out and shows the reported figure beside it. N3 still uses reported profit (test log, item 70)."""
    reported, needed = history.current.get("return_on_equity"), cost_of_equity(history.current, intake)
    earned = (_without_gains(reported, history.current) if reported and code == "K6" else None) or reported
    ratios = [_graded_gap(code, earned, needed, lender)]
    if earned is not reported and needed:
        ratios.append(make_ratio(code, reported - needed, level=None, variant="as reported, with one-off gains", sets_level=False))
    return ratios


def _graded_gap(code: str, earned: Fig | None, needed: Fig | None, lender: bool) -> Ratio:
    if earned is None or needed is None:
        # For a lender a loss is High even without a cost of equity.
        if lender and earned and earned.value < 0:
            return make_ratio(code, None, result=NOT_MEANINGFUL, level="high", inputs=earned.facts, notes=("ROE is negative",))
        return make_ratio(code, None)
    gap = earned - needed
    level = grade(code, gap.value)
    if lender:
        level = "high" if earned.value < 0 else ("healthy" if gap.value >= 0 else "warning")
    return make_ratio(code, gap, level=level, notes=("For a lender, High only if ROE is negative",) if lender else ())


def bank_ratios(history: History, intake: Intake, *, lender: bool, hong_kong_bank: bool) -> list[Ratio]:
    get = history.current.get
    ratios: list[Ratio] = []
    capital, required = get("cet1_ratio"), cet1_requirement(history.current)
    if required is None and hong_kong_bank:
        required = Fig(config()["bank"]["hong_kong_cet1_requirement"], notes=("7.5% for banks incorporated in Hong Kong. A major bank's own add-on wasn't found",), estimate=True)
    if capital and required:
        margin = capital.value - required.value
        note = f"The bank's requirement is {(required.value * 100).normalize():f}%"
        ratios.append(make_ratio("K1", capital, level=grade("K1", margin), inputs=required.facts, notes=(note, *required.notes)))
    else:
        ratios.append(make_ratio("K1", capital, level=None, notes=("The bank's own requirement wasn't found",) if capital else ()))
    bad, loans = get("bad_loans"), get("total_loans")
    worked_out = (bad / loans).noted("Worked out as impaired loans / total loans, because the bank doesn't state the ratio") if bad and loans and loans.value > 0 else None
    for code, item in (("K2", "lcr"), ("K3", "nsfr"), ("K4", "bad_loan_ratio"), ("K5", "cost_to_income")):
        ratios.append(make_ratio(code, get(item) or (worked_out if code == "K4" else None), notes=("Smaller banks don't report this. If so, read K8 and K9 in its place",) if code in ("K2", "K3") and get(item) is None else ()))
    ratios += _roe_gap("K6", history, intake, lender)
    ratios.append(_stability(history))
    losses, base = get("unrealised_bond_losses"), get("cet1_capital")
    ratios.append(make_ratio("K8", losses / base if losses and base and base.value > 0 else None))
    uninsured, held = get("uninsured_deposits"), get("deposits")
    ratios.append(make_ratio("K9", get("uninsured_deposits_share") or (uninsured / held if uninsured and held and held.value > 0 else None)))
    return ratios


def _stability(history: History) -> Ratio:
    """K7 (A4.9): deposits, profit for the year and the latest quarter, and the dividend. The worst of them sets the level."""
    get = history.current.get
    deposits, year, quarter = get("deposits_change_quarter"), get("net_profit"), get("latest_quarter_profit")
    levels, notes, facts = [grade("K7", deposits.value) if deposits else None], [], []

    def without(profit: Fig, gains: Fig | None, words: str) -> Fig:
        if gains is None or gains.value <= 0:
            return profit
        notes.append(f"One-off gains are left out of profit for the {words}")
        return profit - gains

    if year:
        left = without(year, one_off_gains_after_tax(history.current), "year")
        facts += left.facts
        if left.value < 0:
            levels.append("high")
            notes.append("The bank made a loss for the year" + (" without its one-off gains" if year.value >= 0 else ""))
    if quarter:
        left = without(quarter, get("latest_quarter_one_off_gains"), "latest quarter")
        facts += left.facts
        if left.value < 0:
            now, before = get("latest_dividend_per_share"), get("dividend_per_share_prior_period")
            cut = 1 - now.value / before.value if now and before and before.value > 0 else None
            halved = cut is not None and cut >= config()["bank"]["dividend_cut_at_least"]
            levels.append("high" if halved else "warning")
            notes.append("The bank made a loss in its latest quarter" + (f" and cut its dividend by {(cut * 100).quantize(Decimal(1))}%" if cut and cut > 0 else "" if cut is not None else ". Whether it cut its dividend wasn't found"))
            facts += [*now.facts, *before.facts] if cut is not None else []
    if history.said_yes("large_withdrawal_confirmed"):
        levels.append("high")
        notes.append("The bank or its regulator confirmed a large withdrawal")
    missing = [words for words, found in (("the change in deposits", deposits), ("profit for the year", year), ("the latest quarter's profit", quarter)) if found is None]
    worst = next((level for level in ("high", "warning") if level in levels), None)
    if worst is None and not missing:
        worst = "healthy"
    if missing:
        notes.append(f"Not found: {', '.join(missing)}")
    result = None if deposits else NOT_MEANINGFUL if worst else None
    return make_ratio("K7", deposits, result=result, level=worst, inputs=tuple(facts), notes=tuple(notes))


def insurer_ratios(history: History, intake: Intake, *, lender: bool) -> list[Ratio]:
    get = history.current.get
    solvency = get("solvency_ratio")
    if solvency is None and get("solvency_capital_base") and get("solvency_prescribed_capital") and get("solvency_prescribed_capital").value > 0:
        solvency = get("solvency_capital_base") / get("solvency_prescribed_capital")
    ratios = [make_ratio("N1", solvency)]
    combined = [figures.get("combined_ratio") for figures in [history.current, *history.earlier[:2]]]
    if combined[0] is None:
        ratios.append(make_ratio("N2", None, notes=("Doesn't apply to life insurers. For a general insurer this is an open question",)))
    else:
        level, notes = grade("N2", combined[0].value), []
        if len(combined) == 3 and all(year and year.value > 1 for year in combined):
            improving = combined[0].value < combined[1].value < combined[2].value
            level = "warning" if improving else "high"
            notes.append("Above 100% in each of the last 3 years" + (", but improving each year" if improving else ""))
        ratios.append(make_ratio("N2", combined[0], level=level, notes=tuple(notes)))
    ratios += _roe_gap("N3", history, intake, lender)
    return ratios
