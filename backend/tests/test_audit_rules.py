"""Misread figures that an audit found to end a whole run. They came from random evidence through every rule."""
from decimal import Decimal

import pytest

from app.rules.engine import run_rules
from app.rules.figures import D, Fig, Figures
from app.rules.levels import make_ratio
from app.rules.startup import round_terms
from app.schemas import Intake

from .builders import fact, simple_evidence
from .conftest import make_case, make_questions


def test_a_negative_staff_count_is_left_out():
    case = make_case(borrower_type="sme")
    evidence = simple_evidence(case, make_questions("lender"), {"cash_unrestricted": "1000"}, adjusted=False)
    evidence.facts.append(fact("staff_count", "-55", case=case))
    results = run_rules(evidence)
    assert results.allowed.verdict and not any("staff" in text for text in results.assumptions if "taken from" in text)


def test_a_figure_with_far_too_many_digits_is_still_shown():
    assert make_ratio("L5", Fig(D("9" * 40))).display.endswith("x")


@pytest.mark.parametrize("before, new", [("100", "-100"), ("0", "0"), ("-5", "10")])
def test_an_impossible_round_gives_no_terms(before, new):
    assert round_terms(Figures.of({"pre_money_valuation": before, "new_investment": new}), Intake()) == []


def test_a_normal_round_is_unchanged():
    post, share, kept = round_terms(Figures.of({"pre_money_valuation": "80", "new_investment": "20"}), Intake())
    assert (Decimal(post.value), share.display, kept.display) == (100, "20.0%", "80.0%")


def test_the_main_currency_never_depends_on_which_fact_came_first():
    from app.rules.figures import SourceInfo, build_history
    case = make_case()
    facts = [fact("revenue", "100", case=case, currency="USD"), fact("total_assets", "700", case=case, currency="HKD")]
    found = {build_history(order, {item.id: SourceInfo("A") for item in facts}, case.company.legal_name).current.currency for order in (facts, facts[::-1])}
    assert len(found) == 1


def test_a_large_report_from_the_web_has_the_larger_limit(monkeypatch):
    from app.data import reader
    from .fakes import pdf_file
    real = reader.config()
    monkeypatch.setattr(reader, "config", lambda: {**real, "limits": {**real["limits"], "upload_mb": 1}})
    large = pdf_file("Annual report of a large company") + b"\n%" + b"x" * (1024 * 1024)
    with pytest.raises(reader.Unsupported, match="larger than 1 MB"):
        reader.read_file(large)
    assert "Annual report" in reader.read_file(large, limit_mb=2).pages[0].text


def test_a_damaged_office_file_is_reported_as_damaged():
    from app.data.reader import Unreadable, read_file
    from .fakes import docx_file
    content = bytearray(docx_file())
    directory = content.rfind(b"PK\x01\x02")
    content[directory + 6] = 200  # "Needs version 20.0 of ZIP", which no program has
    with pytest.raises(Unreadable, match="damaged"):
        read_file(bytes(content))
