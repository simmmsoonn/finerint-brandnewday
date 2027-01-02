"""The first approved fixes of 2 January 2027: C2, C14, C19, C20, C23, A15, and who gets warning codes and tests claims."""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal as D

import pytest

from app.agents.common import warning_codes
from app.agents.crucial import priced_shares
from app.agents.intake import stated_assumptions
from app.rules.engine import Evidence, run_rules
from app.rules.loans import answered
from app.schemas import Intake
from app.tools import call_tool

from .builders import document, fact
from .conftest import make_case, make_questions
from .fakes import make_context
from .test_m2_tools import add_page
from .test_m3_workflow import ScriptedModels, whole_run

TODAY = date(2027, 1, 2)


def stored(store, goal="lender", **intake):
    case = store.add_case(make_case(goal=goal, as_of=TODAY, intake=Intake(**intake)))
    store.set_questions(case.id, make_questions(goal, status="open"))
    return case


SPLIT = date(2026, 6, 15)
# Full year, newest half, same half a year before: a March and a December year end
PERIODS = {"March": ((date(2025, 4, 1), date(2026, 3, 31)), (date(2026, 4, 1), date(2026, 9, 30)), (date(2025, 4, 1), date(2025, 9, 30)), (date(2024, 4, 1), date(2025, 3, 31))),
           "December": ((date(2025, 1, 1), date(2025, 12, 31)), (date(2026, 1, 1), date(2026, 6, 30)), (date(2025, 1, 1), date(2025, 6, 30)), (date(2024, 1, 1), date(2024, 12, 31)))}


def company(periods, currency="HKD", goal="lender", **figures):
    """figures: full year, newest half, same half of the year before, year before. None if the report doesn't give it."""
    case = make_case(goal=goal, as_of=TODAY)
    flows = {"operating_profit": (100, 60, 50, 90), "depreciation_amortisation": (40, 20, 20, 40), "interest_expense": (10, 5, 5, 10), "cash_tax": (15, 8, 7, 15), "operating_cash_flow": (110, 60, 50, 100), "capital_spending": (30, 15, 15, 30), "revenue": (1000, 600, 480, 900), **figures}
    facts = [fact(item, str(value), case=case, start=start, end=end, currency=currency) for item, values in flows.items() for value, (start, end) in zip(values, PERIODS[periods]) if value is not None]
    facts += [fact(item, value, case=case, end=end, currency=currency) for item, value in {"cash_unrestricted": "50", "short_term_debt": "20", "long_term_debt": "80", "total_equity": "300", "total_assets": "700", "total_liabilities": "400"}.items() for _, end in PERIODS[periods][:2]]
    return run_rules(Evidence(case, facts, {"page_A": document(published=date(2026, 7, 1))}, make_questions(goal)))


# ------------------------------------------------------------------ C2
@pytest.mark.parametrize("periods", PERIODS)
@pytest.mark.parametrize("currency", ["HKD", "USD", "RMB"])
@pytest.mark.parametrize("loss, kept", [((30, None, 30, None), 0), ((30, None, 20, None), 10), ((30, 5, 20, None), 15), ((30, None, None, None), 30)])
def test_a_loss_older_than_12_months_is_not_added_back(periods, currency, loss, kept):
    for item in ("one_off_losses_no_cash", "impairment_losses"):
        held = company(periods, currency, **{item: loss}).history.current.get(item)
        assert held.value == kept * 10**6, item


# ------------------------------------------------------------------ C14
@pytest.mark.parametrize("row, saved", [("Headline EBITDA 500 450", True), ("EBITDA excluding exceptional items 500 450", True), ("Comparable EBITDA 500 450", True), ("Underlying EBITDA 500 450", True), ("經調整EBITDA 500 450", True), ("EBITDA 500 450", False), ("Segment EBITDA 500 450", False)])
def test_an_adjusted_ebitda_under_another_name_is_saved(store, row, saved):
    case = stored(store)
    answer = call_tool(make_context(store, case), "financial", "save_fact", dict(question_id="LEN-2", item="adjusted_ebitda", value="500", currency="HKD", scale="million", period_start="2025-01-01", period_end="2025-12-31", page_id=add_page(store, case, row), quote=row))
    assert ("fact_id" in answer) is saved


# ------------------------------------------------------------------ C19
@pytest.mark.parametrize("periods", PERIODS)
@pytest.mark.parametrize("revenue, year, half", [((1100, 660, 550, 1000), "0.1", "0.2"), ((900, 360, 450, 1000), "-0.1", "-0.2")])
def test_growth_compares_two_full_years(periods, revenue, year, half):
    results = company(periods, goal="equity", revenue=revenue)
    assert D(results.ratio("GROWTH").value) == D(year) and D(results.ratio("GROWTH", variant="latest part-year").value) == D(half)


# ------------------------------------------------------------------ C20 and C23
def shares(*more, published=date(2026, 4, 28), currency="HKD", price="20", kind="ordinary", **intake):
    case = make_case(goal="equity", company_type=kind, as_of=TODAY, intake=Intake(share_price=price, share_price_currency=currency, share_price_date=TODAY, **intake))
    facts = [fact("shares_outstanding", "1000000000", case=case)] + [fact(item, value, case=case, unit="per_share").model_copy(update={"currency": "RMB"}) for item, value in {"earnings_per_share": "8", "dividend_per_share": "4", "book_value_per_share": "40"}.items()]
    facts += [fact(item, value, case=case, page=page, end=end) for item, value, page, end in more]
    current = run_rules(Evidence(case, facts, {"page_A": document(published=published), "page_N": document("B", "announcement", TODAY), "page_D": document("D", "pitch_deck", TODAY)}, make_questions("equity"))).history.current
    return tuple(current.get(name).value for name in ("shares_outstanding", "earnings_per_share", "dividend_per_share", "book_value_per_share"))


BILLION = 10**9
AS_PRINTED = (BILLION, 8, 4, 40)


@pytest.mark.parametrize("kind", ["ordinary", "bank", "insurer"])
@pytest.mark.parametrize("factor, expected", [("4", (4 * BILLION, 2, 1, 10)), ("0.1", (BILLION // 10, 80, 40, 400)), ("1.25", (BILLION * 5 // 4, D("6.4"), D("3.2"), 32))])
def test_figures_from_before_a_split_are_restated(kind, factor, expected):
    assert shares(("share_split_factor", factor, "page_N", SPLIT), kind=kind) == expected


def test_a_split_is_used_once_and_only_when_it_applies():
    split = lambda end, factor="4", page="page_N": ("share_split_factor", factor, page, end)  # noqa: E731
    assert shares(split(SPLIT), published=date(2026, 8, 20)) == AS_PRINTED  # The report came after it, so it shows the new shares
    assert shares(split(SPLIT), split(date(2026, 5, 20), page="page_A"))[0] == 4 * BILLION  # Announced and carried out: one split
    assert shares(split(SPLIT), split(date(2026, 12, 1), "2"))[0] == 8 * BILLION  # Two splits
    assert shares(split(date(2027, 2, 1))) == AS_PRINTED  # Not in the price yet
    assert shares(split(None)) == AS_PRINTED and shares(split(SPLIT, page="page_D")) == AS_PRINTED  # No date, or only the pitch says so


@pytest.mark.parametrize("each, currency, expected", [("8", "USD", (BILLION // 8, 64, 32, 320)), ("0.5", "USD", (2 * BILLION, 4, 2, 20)), ("8", "HKD", AS_PRINTED), ("5", "GBP", AS_PRINTED), ("1", "USD", AS_PRINTED)])
def test_a_us_price_is_compared_with_figures_for_one_receipt(each, currency, expected):
    assert shares(("shares_per_receipt", each, "page_A", None), currency=currency) == expected


def test_the_market_value_uses_the_unit_of_the_price(store):
    case = stored(store, "equity", share_price="100", share_price_currency="USD", share_price_date=TODAY)
    ctx = make_context(store, case)
    page = add_page(store, case, "The total number of issued shares was 8,000,000,000 shares. Each ADS represents eight ordinary shares")
    assert priced_shares(store, case) == 8 * BILLION
    assert "fact_id" in call_tool(ctx, "goal", "save_fact", dict(question_id="EQ-3", item="shares_per_receipt", value="8", page_id=page, quote="Each ADS represents eight ordinary shares"))
    assert priced_shares(store, case) == BILLION


@pytest.mark.parametrize("item, value, quote, saved", [
    ("share_split_factor", "0.1", "every 10 existing shares be consolidated into 1 consolidated share", True), ("share_split_factor", "0.1", "每十股合併為一股", True),
    ("share_split_factor", "10", "every 10 existing shares be consolidated into 1 consolidated share", False), ("share_split_factor", "1.5", "a bonus issue of one new share for every two existing shares held", True),
    ("share_split_factor", "0.5", "a bonus issue of one new share for every two existing shares held", False), ("share_split_factor", "4", "each share will be subdivided into four subdivided shares", True),
    ("share_split_factor", "7", "each share will be subdivided into four subdivided shares", False), ("shares_per_receipt", "0.5", "Two ADSs represent one ordinary share", True), ("shares_per_receipt", "8", "each representing eight ordinary shares", True)])
def test_the_ratio_is_checked_against_the_words(store, item, value, quote, saved):
    case = stored(store, "equity")
    given = dict(question_id="EQ-3", item=item, value=value, period_end="2026-06-15", page_id=add_page(store, case, quote), quote=quote)
    assert ("fact_id" in call_tool(make_context(store, case), "goal", "save_fact", given)) is saved
    if item == "share_split_factor" and saved:
        assert "the day the split took effect" in call_tool(make_context(store, case), "goal", "save_fact", {**given, "period_end": None})["error"]


# ------------------------------------------------------------------ A15
@pytest.mark.parametrize("words", ["To be confirmed", "TBC.", "unknown", "?", "N/A", "not decided yet", "no idea", "-", "待定", "未確定", "尚未確定", "", None])
def test_an_answer_that_says_nothing_is_no_answer(words):
    assert answered(words) == ""
    if words:
        assert any("repayment source isn't known" in text for text in stated_assumptions(make_case(intake=Intake(amount="1000000", purpose="Stock", repayment_source=words))))


@pytest.mark.parametrize("words", ["Unknown Ltd will buy the unit, contract signed", "Pending sale of Unit 5, contract signed", "None-core property sale, signed", "出售觀塘倉庫，已簽約", "Sale to TBC Holdings", "Available cash"])
def test_a_real_answer_is_kept(words):
    assert answered(words) == words


# ------------------------------------------------------------------ Warning codes and claims
class Startup(ScriptedModels):
    """A goal researcher that saves one key claim, and a cross-checker that forgets to test it until it is asked."""

    def __init__(self, *rest, **more):
        super().__init__(*rest, **more)
        self.asked = []

    def cross_checker(self, ctx, agent, messages, turn):
        if turn == 0 and not ctx.store.claims(ctx.case_id):
            page = ctx.store.pages(ctx.case_id)[0]
            ctx.store.add_claim(ctx.case_id, question_id=ctx.store.questions(ctx.case_id)[0].id, text="We own the patent", page_id=page.id, quote=page.text[:40], key=True)
        if "haven't been tested" in str(messages[-1].get("content")):
            self.asked.append(messages[-1]["content"])
        return super().cross_checker(ctx, agent, messages, turn)


def test_the_cross_checker_is_asked_once_to_test_key_claims(store):
    models = Startup()
    ctx = whole_run(store, models, goal="startup")
    assert len(models.asked) == 1 and "We own the patent" in models.asked[0] and store.get_case(ctx.case_id).stage == "finished"


@pytest.mark.parametrize("agent", ["legal", "cross_checker", "updater"])
def test_a_claim_can_be_settled_by_whoever_finds_the_proof(store, agent):
    case = stored(store)
    ctx = make_context(store, case)
    deck, registry = add_page(store, case, "We own the patent", "D", "pitch_deck", source="upload"), add_page(store, case, "The patent is registered to the founder")
    claim = call_tool(ctx, "goal", "save_claim", dict(question_id="LEN-1", text="We own the patent", page_id=deck, quote="We own the patent", key=True))["claim_id"]
    save = lambda page, quote: call_tool(ctx, "legal", "save_fact", dict(question_id="LEN-1", item="patent_owner", text_value=quote, page_id=page, quote=quote))["fact_id"]  # noqa: E731
    own, proof = save(deck, "We own the patent"), save(registry, "The patent is registered to the founder")
    label = lambda **rest: call_tool(ctx, agent, "label_claim", dict(claim_id=claim, reason="The registry names the founder", **rest))  # noqa: E731
    assert "outside the pitch" in label(label="proven", evidence_fact_ids=[own])["error"] and "outside the pitch" in label(label="proven")["error"]
    assert label(label="contradicted", evidence_fact_ids=[proof])["label"] == "contradicted"
    kept = store.claims(case.id)[0]
    assert (kept.label, kept.key, kept.text, kept.evidence_fact_ids) == ("contradicted", True, "We own the patent", [proof])
    assert "isn't a claim" in call_tool(ctx, agent, "label_claim", dict(claim_id="claim_none", label="unproven", reason="Nothing was found"))["error"]


@pytest.mark.parametrize("goal", ["lender", "equity", "startup"])
def test_every_researcher_gets_the_warning_codes(store, goal):
    seen = {}

    class Listening(ScriptedModels):
        def ask(self, ctx, agent, stage, messages, *rest, **more):
            if agent.startswith("researcher") or agent in ("financial", "legal", "business", "goal"):
                seen.setdefault(agent, json.loads(messages[1]["content"]).get("warning_event_codes"))
            return super().ask(ctx, agent, stage, messages, *rest, **more)

    ctx = whole_run(store, Listening(), goal=goal)
    assert len(seen) >= 3 and all(codes == warning_codes(ctx) and codes for codes in seen.values()), seen.keys()
