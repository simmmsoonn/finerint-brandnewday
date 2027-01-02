"""Puts every share count and figure per share in the unit that the share price is for: today's shares, or US receipts that stand for several shares."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..schemas import Fact, Intake
from .equity import price_currency, price_day
from .figures import TIER_ORDER, Fig, Figures, History, SourceInfo, code, fact_amount, same_company

_COUNTS = ("shares_outstanding", "shares_now", "shares_diluted", "controlling_holder_shares", "controlling_holder_pledged_shares", "convertible_preferred_share_count")
_PER_SHARE = ("earnings_per_share", "dividend_per_share", "latest_dividend_per_share", "dividend_per_share_prior_period", "book_value_per_share", "embedded_value_per_share")
_ONE_SPLIT = 120  # Days. Two sources can give the day of the announcement and the day it took effect


def _stored(facts: list[Fact], item: str, sources: dict[str, SourceInfo], company: str) -> list[Fact]:
    """The best source first, then the newest. A claim from a pitch or an application never changes the share count."""
    tier = lambda fact: sources.get(fact.id, SourceInfo("D")).tier  # noqa: E731
    found = [fact for fact in facts if fact.item == item and same_company(fact.company, company) and tier(fact) != "D" and (fact_amount(fact) or 0) > 0]
    return sorted(found, key=lambda fact: (TIER_ORDER[tier(fact)], -(fact.period_end or date.min).toordinal(), fact.id))


def splits(facts: list[Fact], sources: dict[str, SourceInfo], company: str, until: date) -> list[tuple[date, Decimal, str]]:
    """Each split once: its day, the new shares for one old share, and its fact. One without a date can't be used, and one after the price isn't in the price yet."""
    found: list[tuple[date, Decimal, str]] = []
    for fact in _stored(facts, "share_split_factor", sources, company):
        factor = fact_amount(fact)
        if fact.period_end and fact.period_end <= until and factor != 1 and not any(factor == other and abs((fact.period_end - day).days) <= _ONE_SPLIT for day, other, _ in found):
            found.append((fact.period_end, factor, fact.id))
    return sorted(found)


def priced_count(count: Decimal, printed: date | None, facts: list[Fact], sources: dict[str, SourceInfo], intake: Intake, company: str, as_of: date) -> Decimal:
    """A number of ordinary shares from a report, in the unit that the typed share price is for. Price x this is the value of the whole company."""
    for day, factor, _ in splits(facts, sources, company, intake.share_price_date or as_of):
        if printed and printed < day:
            count *= factor
    receipts = _stored(facts, "shares_per_receipt", sources, company)
    return count / fact_amount(receipts[0]) if receipts and code(intake.share_price_currency) == "USD" else count


def _every_period(history: History) -> list[Figures]:
    held = (history.current, history.full_year, *history.earlier, history.part_now, history.part_before, history.newer)
    return list({id(figures): figures for figures in held if figures}.values())


def _newest_count(history: History, facts: list[Fact], sources: dict[str, SourceInfo], company: str, until: date) -> None:
    """New shares issued, or shares bought back, after the accounts. The value per share uses the newest official count. E6 still compares two year-ends."""
    held = history.current.get("shares_outstanding")
    origin = next((fact for fact in facts if held and fact.id in held.facts), None)
    if held is None or origin is None or origin.period_end is None:
        return
    newer = [fact for fact in facts if fact.item == "shares_outstanding" and same_company(fact.company, company) and fact.period_end and origin.period_end < fact.period_end <= until and sources.get(fact.id, SourceInfo("D")).tier in ("A", "B") and (fact_amount(fact) or 0) > 0]
    newest = max(newer, key=lambda fact: (fact.period_end, fact.id), default=None)
    if newest is None or fact_amount(newest) == held.value:
        return
    if any(origin.period_end < day <= newest.period_end for day, _, _ in splits(facts, sources, company, until)):
        return  # A split changed the unit in between, and the split itself is counted below
    count, diluted = Fig(fact_amount(newest), (newest.id,)), history.current.get("shares_diluted")
    history.current.values["shares_now"] = count
    if diluted:
        history.current.values["shares_diluted"] = diluted + count - held if diluted.value > held.value else count
    history.notes.append(f"The value per share uses {count.value:,.0f} shares at {newest.period_end}, not the {held.value:,.0f} at {origin.period_end}")


def in_priced_shares(history: History, facts: list[Fact], sources: dict[str, SourceInfo], intake: Intake, company: str, as_of: date) -> History:
    until = price_day(history, intake) or as_of
    _newest_count(history, facts, sources, company, until)
    done, origin = splits(facts, sources, company, until), {fact.id: fact for fact in facts}

    def before(fact_id: str, day: date) -> bool:
        """Whether a figure still counts the old shares. Accounts published after a split already show the new ones, for earlier years too (IAS 33)."""
        printed = sources[fact_id].published_on if fact_id in sources else None
        known = printed or (origin[fact_id].period_end if fact_id in origin else None)
        return known is not None and known < day

    currency = price_currency(history, intake)
    receipts = _stored(facts, "shares_per_receipt", sources, company)
    abroad = currency == "USD"  # Only a US price can be for a receipt. One in Hong Kong, London or the mainland is for the ordinary share
    each = fact_amount(receipts[0]) if receipts and abroad else Decimal(1)
    changed = False
    for figures in _every_period(history):
        for item in (*_COUNTS, *_PER_SHARE):
            held = figures.values.get(item)
            if held is None:
                continue
            factor, used, notes = Decimal(1), [], []
            for day, new, fact_id in done:
                if held.facts and before(held.facts[0], day):
                    factor, changed = factor * new, True
                    used.append(fact_id)
                    notes.append(f"Restated for the share split of {day}: {new.normalize():f} new shares for each old one")
            if each != 1:
                factor = factor / each
                used.append(receipts[0].id)
                notes.append(f"Shown for one US receipt, which stands for {each.normalize():f} ordinary shares")
            if factor != 1:
                value = held.value * factor if item in _COUNTS else held.value / factor
                figures.values[item] = Fig(value, tuple(dict.fromkeys([*held.facts, *used])), held.estimate, held.notes).noted(*notes)
    if changed:
        history.notes.append("The shares were split after some of the figures were published. Older share counts and figures per share are restated to today's shares")
    if each != 1:
        history.notes.append(f"The share price is for a US receipt that stands for {each.normalize():f} ordinary shares, so share counts and figures per share are shown for one receipt")
    elif abroad and not receipts and code(history.current.currency) not in (None, "", currency):
        history.notes.append(f"The price is in {currency} and the accounts are in {history.current.currency}. If the price is for a receipt that stands for several shares, the value per share is wrong. No such number was found")
    return history
