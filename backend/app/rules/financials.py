"""Banks K1 to K9 and insurers N1 to N3 (Finance Reference A4.9). They replace L1 to L17 and most E ratios."""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from ..schemas import Intake, Ratio
from ..settings import config
from .equity import cost_of_equity, one_off_gains_after_tax, reported_roe, without_gains
from .figures import Fig, Figures, History, percent
from .levels import NOT_MEANINGFUL, grade, make_ratio

ZERO = Decimal(0)
ONLY_A_LOSS = "High only because of a loss"


def cet1_requirement(figures: Figures) -> Fig | None:
    """The bank's own requirement with its buffers (A4.9). A minimum without them would make the bank look further above it than it is."""
    stated, least = figures.get("cet1_requirement"), config()["bank"]["lowest_requirement_with_buffers"]
    if stated and stated.value >= least:
        return stated
    minimum, buffers = figures.get("cet1_minimum") or stated, figures.get("capital_buffers")
    if minimum and buffers:
        return (minimum + buffers).noted(f"The requirement is {(minimum.value * 100).normalize():f}% plus buffers of {(buffers.value * 100).normalize():f}%")
    return None


def next_cet1_requirement(history: History, required: Fig) -> tuple[date, Fig] | None:
    """The requirement from a later date that the bank already knows, and that date. ICBC's rose from 9% to 9.5% two days after a report's cut-off date."""
    get, dates = history.current.get, history.dates
    if (stated := get("cet1_requirement_next")) and "cet1_requirement_next" in dates:
        return dates["cet1_requirement_next"], stated
    later, now = get("capital_buffer_next"), get("capital_buffer_now")
    if later and now and "capital_buffer_next" in dates and later.value != now.value:
        return dates["capital_buffer_next"], (required + (later - now)).noted(f"One of its buffers goes from {percent(now.value)} to {percent(later.value)}")
    return None


def _capital(history: History, required: Fig | None, as_of: date | None) -> list[Ratio]:
    """K1 at its newest date. Beside it, for comparison only: against a requirement that is already known to change, and with shares sold since."""
    capital, dates = history.current.get("cet1_ratio"), history.dates
    if not (capital and required):
        return [make_ratio("K1", capital, level=None, notes=("The bank's own requirement wasn't found",) if capital else ())]
    coming = next_cet1_requirement(history, required)
    if coming and as_of and coming[0] <= as_of and (dates.get("cet1_requirement") or date.min) < coming[0]:
        required, coming = coming[1].noted(f"The requirement changed on {coming[0]}"), None  # It already applies
    notes, more = [f"The bank's requirement is {percent(required.value)}"], []
    if coming and as_of and coming[0] > as_of:
        margin = capital.value - coming[1].value
        words = f"The requirement goes to {percent(coming[1].value)} on {coming[0]}. On the newest figure, that leaves {(margin * 100).quantize(Decimal('0.01'))} points"
        notes.append(words)
        more.append(make_ratio("K1", capital, level=grade("K1", margin), variant=f"against {percent(coming[1].value)}, from {coming[0]}", sets_level=False, inputs=coming[1].facts, notes=(words, *coming[1].notes)))
    base, raised = history.current.get("cet1_capital"), history.current.get("cet1_capital_raised_after")
    if base and raised and base.value > 0 and capital.value > 0 and dates.get("cet1_capital") == dates.get("cet1_ratio") and (dates.get("cet1_capital_raised_after") or date.min) > (dates.get("cet1_ratio") or date.max):
        after = ((base + raised) / (base / capital)).noted(f"The capital of {dates['cet1_ratio']} plus the shares sold on {dates['cet1_capital_raised_after']}, with the same risk-weighted assets", estimate=True)
        more.append(make_ratio("K1", after, level=grade("K1", after.value - required.value), variant="with the shares sold since", sets_level=False))
    return [make_ratio("K1", capital, level=grade("K1", capital.value - required.value), inputs=required.facts, notes=(*notes, *required.notes)), *more]


def _money(value: Decimal, currency: str | None) -> str:
    return f"{currency or ''} {(value / 10**9).quantize(Decimal('0.1')):,f} billion".strip()


def _hidden_bond_losses(history: History) -> Ratio:
    """K8 from the note on fair values: book value less fair value of the bonds held at cost. Bonds worth more than their book value hide no loss."""
    get, currency, base = history.current.get, history.current.currency, history.current.get("cet1_capital")
    book, fair, losses = get("bonds_at_cost_book_value"), get("bonds_at_cost_fair_value"), get("unrealised_bond_losses")
    if book and fair:
        gap = book - fair
        if gap.value <= 0:
            return make_ratio("K8", Fig(ZERO, gap.facts, notes=(f"The bonds held at cost are worth {_money(-gap.value, currency)} more than their book value, so there is no hidden loss",)))
        losses = gap.noted(f"The bonds held at cost are worth {_money(gap.value, currency)} less than their book value")
    return make_ratio("K8", losses / base if losses and base and base.value > 0 else None)


def estimated_cost_of_equity(history: History, as_of: date | None) -> Fig | None:
    """Only for a gap that is shown as an estimate: a stored rate and premium for the accounts' currency, and a beta of 1 (settings)."""
    rules = config()["cost_of_equity_estimate"]
    inputs = rules.get((history.current.currency or "").upper())
    if not isinstance(inputs, dict) or as_of is None or abs((as_of - inputs["checked_on"]).days) > rules["valid_days"]:
        return None
    rate, premium, beta = inputs["risk_free_rate"], inputs["equity_risk_premium"], Decimal(rules["beta"])
    return Fig(rate + beta * premium, notes=(f"Beta wasn't found, so {beta} is assumed. Cost of equity: {percent(rate)} + {beta} x {percent(premium)} = {percent(rate + beta * premium)}. Sources: {inputs['rate_source']}; {inputs['premium_source']}",), estimate=True)


def _roe_gap(code: str, history: History, intake: Intake, lender: bool, as_of: date | None = None) -> list[Ratio]:
    """K6 and N3 leave one-off gains out, and show the reported figure beside it."""
    reported, needed = reported_roe(history.current, history.before), cost_of_equity(history, intake)
    earned = (without_gains(reported, history.current) if reported else None) or reported
    if needed is None and earned and earned.value >= 0 and (guess := estimated_cost_of_equity(history, as_of)):
        inputs = config()["cost_of_equity_estimate"][history.current.currency.upper()]
        most = ((earned.value - inputs["risk_free_rate"]) / inputs["equity_risk_premium"]).quantize(Decimal("0.1"))
        ratio = _graded_gap(code, earned, guess.noted(f"The gap stays at 0 or above unless beta is over about {most}. An estimate doesn't count as a finding"), lender)
        return [ratio.model_copy(update={"sets_level": False, "period": _as_at(history, "return_on_equity")})]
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


def _as_at(history: History, item: str) -> str | None:
    return str(history.dates[item]) if item in history.dates else None


def _with_dates(ratios: list[Ratio], history: History, first: dict[str, tuple[str, ...]]) -> list[Ratio]:
    """The date of each ratio's main figure, for the ratio table. Notes that only repeat a date are left out."""
    return [ratio.model_copy(update={"notes": [note for note in ratio.notes if not re.fullmatch(r"[a-z0-9_]+ is dated \d{4}-\d\d-\d\d", note)], "period": ratio.period or next((day for item in first.get(ratio.code, ()) if (day := _as_at(history, item))), None)}) for ratio in ratios]


def bank_ratios(history: History, intake: Intake, *, lender: bool, hong_kong_bank: bool, as_of: date | None = None) -> list[Ratio]:
    get = history.current.get
    ratios: list[Ratio] = []
    required = cet1_requirement(history.current)
    if required is None and hong_kong_bank:
        required = Fig(config()["bank"]["hong_kong_cet1_requirement"], notes=("7.5% for banks incorporated in Hong Kong. A major bank's own add-on wasn't found",), estimate=True)
    ratios += _capital(history, required, as_of)
    bad, loans = get("bad_loans"), get("total_loans")
    worked_out = (bad / loans).noted("Worked out as impaired loans / total loans, because the bank doesn't state the ratio") if bad and loans and loans.value > 0 else None
    for code, item in (("K2", "lcr"), ("K3", "nsfr"), ("K4", "bad_loan_ratio"), ("K5", "cost_to_income")):
        ratios.append(make_ratio(code, get(item) or (worked_out if code == "K4" else None), notes=("Smaller banks don't report this. If so, read K8 and K9 in its place",) if code in ("K2", "K3") and get(item) is None else ()))
    for code, item, place in (("LMR", "liquidity_maintenance_ratio", "K2"), ("CFR", "core_funding_ratio", "K3")):  # Smaller banks report these instead
        if get(item) and next(ratio for ratio in ratios if ratio.code == place and ratio.variant == "main").value is None:
            ratios.append(make_ratio(code, get(item), notes=(f"This smaller bank reports it in place of {place}. Below the legal minimum fails the core test",)))
    ratios += _roe_gap("K6", history, intake, lender, as_of)
    ratios.append(_stability(history))
    ratios.append(_hidden_bond_losses(history))
    uninsured, held = get("uninsured_deposits"), get("deposits")
    ratios.append(make_ratio("K9", get("uninsured_deposits_share") or (uninsured / held if uninsured and held and held.value > 0 else None)))
    return _with_dates(ratios, history, {"K1": ("cet1_ratio",), "K2": ("lcr",), "K3": ("nsfr",), "LMR": ("liquidity_maintenance_ratio",), "CFR": ("core_funding_ratio",), "K4": ("bad_loan_ratio", "bad_loans"), "K5": ("cost_to_income",), "K6": ("return_on_equity",), "K7": ("deposits",), "K8": ("bonds_at_cost_fair_value", "unrealised_bond_losses"),
                                         "K9": ("uninsured_deposits_share", "uninsured_deposits")})


def _stability(history: History) -> Ratio:
    """K7 (A4.9): deposits, profit for the year and the latest quarter, and the dividend. The worst of them sets the level."""
    get = history.current.get
    deposits, year, quarter = get("deposits_change_quarter"), get("net_profit"), get("latest_quarter_profit")
    levels, notes, facts = [grade("K7", deposits.value) if deposits else None], [], []
    other_high = levels[0] == "high"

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
            coins = {history.price_currencies.get(name) for name in ("latest_dividend_per_share", "dividend_per_share_prior_period")}
            cut = 1 - now.value / before.value if now and before and before.value > 0 and len(coins) == 1 else None  # Never two currencies
            halved = cut is not None and cut >= config()["bank"]["dividend_cut_at_least"]
            levels.append("high" if halved else "warning")
            notes.append("The bank made a loss in its latest quarter" + (f" and cut its dividend by {(cut * 100).quantize(Decimal(1))}%" if cut and cut > 0 else "" if cut is not None else ". Whether it cut its dividend wasn't found"))
            facts += [*now.facts, *before.facts] if cut is not None else []
    if history.said_yes("large_withdrawal_confirmed"):
        levels.append("high")
        other_high = True
        notes.append("The bank or its regulator confirmed a large withdrawal")
    missing = [words for words, found in (("the change in deposits", deposits), ("profit for the year", year), ("the latest quarter's profit", quarter)) if found is None]
    worst = next((level for level in ("high", "warning") if level in levels), None)
    if worst is None and not missing:
        worst = "healthy"
    if missing:
        notes.append(f"Not found: {', '.join(missing)}")
    if worst == "high" and not other_high:
        notes.append(ONLY_A_LOSS)
    result = None if deposits else NOT_MEANINGFUL if worst else None
    return make_ratio("K7", deposits, result=result, level=worst, inputs=tuple(facts), notes=tuple(notes))


def insurer_ratios(history: History, intake: Intake, *, lender: bool, as_of: date | None = None) -> list[Ratio]:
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
    ratios += _roe_gap("N3", history, intake, lender, as_of)
    return _with_dates(ratios, history, {"N1": ("solvency_ratio", "solvency_capital_base"), "N2": ("combined_ratio",), "N3": ("return_on_equity",)})
