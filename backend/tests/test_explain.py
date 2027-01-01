"""The words about a ratio have to fit the ratio: the same amounts, at the same date (live reports on MGM China)."""
from datetime import date
from types import SimpleNamespace

import pytest

from app.agents.explain import Amounts, explained, in_words, truthful
from app.rules.engine import run_rules
from app.rules.findings import trend_findings
from app.schemas import Decision, Finding, Judgement

from .builders import fact, simple_evidence
from .conftest import make_case, make_questions

JUNE, DECEMBER, BEFORE = date(2026, 6, 30), date(2025, 12, 31), date(2024, 12, 31)
AS_OF = date(2026, 12, 31)


def balance(case, item, *values):
    return [fact(item, value, case=case, end=end, currency="HKD", id=f"{item}_{end}") for value, end in zip(values, (JUNE, DECEMBER, BEFORE)) if value]


@pytest.fixture
def mgm():
    case = make_case()
    facts = [*balance(case, "current_assets", "5871.3", "6239.6", "6558.3"), *balance(case, "inventory", "241.0", "240.2"), *balance(case, "current_liabilities", "11464.4", "11653.9", "9120.0"), *balance(case, "total_equity", "3821.5", "3247.46", "527.5"),
             *balance(case, "short_term_borrowings", "5872.9", "5831.6"), *balance(case, "long_term_borrowings", "12080.1", "13124.1"), *balance(case, "total_debt_reported", None, "18955.6"), *balance(case, "cash_unrestricted", "4030.0", "4396.6"), fact("operating_cash_flow", "8737.7", case=case, currency="HKD")]
    ratio = lambda code, *items: SimpleNamespace(id=f"r_{code}", code=code, case_name="base", variant="main", value=None, display="", name=code, input_fact_ids=[f"{item}_{JUNE}" for item in items])  # noqa: E731
    ratios = {"L7": ratio("L7", "current_assets", "inventory", "current_liabilities"), "L8": ratio("L8", "short_term_borrowings", "long_term_borrowings", "cash_unrestricted", "total_equity")}
    return SimpleNamespace(facts=facts, by_id={item.id: item for item in facts}, ratios=ratios, amounts=Amounts(ratios.values(), facts, AS_OF))


def said(mgm, code, text):
    return explained(text, mgm.ratios[code], mgm.by_id, mgm.amounts)


def test_older_amounts_become_those_of_the_ratio(mgm):
    assert said(mgm, "L7", "Stripping 240 million of stock from current assets of HK$6,240 million against HK$11,654 million gives 0.49x.") == "Stripping 241 million of stock from current assets of HK$5,871 million against HK$11,464 million gives 0.49x (figures at 30 June 2026)."
    assert said(mgm, "L8", "Borrowings of 18.96 billion against equity of 3.25 billion are high.") == "Borrowings of 17.95 billion against equity of 3.82 billion are high (figures at 30 June 2026)."


def test_a_second_look_changes_nothing(mgm):
    for code, text in (("L7", "Stripping 240 million of stock from HK$6,240 million leaves 0.49x."), ("L8", "Borrowings of HK$18,956 million are high."), ("L7", "It is thin. Operating cash flow of HK$8,738 million helps.")):
        once = said(mgm, code, text)
        assert said(mgm, code, once) == once
    assert said(mgm, "L8", "At 30 June 2026 borrowings of HK$17,953 million were high.") == "At 30 June 2026 borrowings of HK$17,953 million were high."


def test_right_amounts_and_words_without_amounts_stay(mgm):
    for text in ("No benchmark is available, so it stays capped at Warning.", "At 30 June 2026 current liabilities were HK$11,464 million.", "The ratio of 0.49x is well below 1.00x, and 49% is low."):
        assert said(mgm, "L7", text) == text


def test_an_amount_that_the_ratio_never_used_is_left_out(mgm):
    told = said(mgm, "L7", "It is thin. Operating cash flow of HK$8,738 million helps.")
    assert "8,738" not in told and "At 30 June 2026: current assets HK$5,871.3 million, inventory HK$241.0 million, current liabilities HK$11,464.4 million." in told


def test_a_change_between_two_years_is_never_rewritten(mgm):
    text, _ = mgm.amounts.true("Current liabilities rose from HK$9,120 million to HK$11,654 million.")
    assert text == "Current liabilities rose from HK$9,120 million to HK$11,654 million (figures at 31 December 2024 and at 31 December 2025)."
    dated = "Equity was HK$3,247.46 million at 31 December 2025."
    assert mgm.amounts.true(dated)[0] == dated


def test_only_words_change_in_a_decision(mgm):
    finding = Finding(id="find_1", source_type="ratio", source_id="r_L7", code="L7", family="short_term_cash", severity="medium", severity_after="medium", confirmed=True, summary="L7", can_lower=False)
    decision = Decision(id="dec", run_number=4, judgements=[Judgement(finding_id="find_1", answer="keep", reason="Current liabilities are HK$11,654 million.")], verdict="lend", reasons_for=["Cash is HK$4,397 million."], reasons_against=["Equity is only HK$3,247 million."], would_change_verdict=["More equity"])
    made = truthful(decision, [finding], list(mgm.ratios.values()), mgm.facts, AS_OF)
    assert made.judgements[0].reason.startswith("Current liabilities are HK$11,464 million") and made.judgements[0].answer == "keep" and made.verdict == "lend"
    assert made.reasons_for == ["Cash is HK$4,030 million (figures at 30 June 2026)."] and "3,822" in made.reasons_against[0]
    assert in_words(mgm.ratios["L8"], mgm.by_id).startswith("At 30 June 2026: short-term borrowings HK$5,872.9 million, long-term borrowings")


def test_one_year_is_one_year_when_the_report_covers_the_last_12_months():
    """June 2026 was compared with December 2024 and called "one year"."""
    case = make_case()
    evidence = simple_evidence(case, make_questions("lender"), {}, adjusted=False)
    flows = {"revenue": ("100", "45", "55"), "operating_profit": ("50", "25", "25"), "interest_expense": ("10", "5", "5"), "net_profit": ("30", "15", "15")}
    for item, (year, old, new) in flows.items():
        evidence.facts += [fact(item, value, case=case, start=start, end=end) for value, start, end in ((year, date(2025, 1, 1), DECEMBER), (old, date(2025, 1, 1), date(2025, 6, 30)), (new, date(2026, 1, 1), JUNE))]
        evidence.facts.append(fact(item, year, case=case, end=BEFORE))
    for item, values in {"current_assets": ("50", "75", "100"), "current_liabilities": ("100", "100", "100"), "cash_unrestricted": ("10", "10", "10"), "total_assets": ("500", "500", "500"), "total_equity": ("200", "200", "200")}.items():
        evidence.facts += [fact(item, value, case=case, end=end) for value, end in zip(values, (JUNE, DECEMBER, BEFORE))]
    results = run_rules(evidence)
    now = results.ratio("L6")
    trend = next(finding for finding in results.findings if finding.code == "L6-trend")
    assert now.display == "0.50x" and "25% in one year, to 0.75x (year to 31 December 2025)" in trend.summary and trend.source_id == now.id
    assert trend_findings([[]]) == []


def test_a_sentence_that_compares_two_years_gets_no_single_date(mgm):
    text = "Cash was HK$4,030 million against HK$4,325 million a year earlier."
    assert mgm.amounts.true(text)[0] == text
