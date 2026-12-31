"""Bugs that an audit of the backend found in the tools and in how they answer a model's mistakes."""
from datetime import date

import httpx
import pytest

from app.data.net import ServiceError
from app.schemas import Company
from app.tools import call_tool
from app.tools.base import ToolProblem
from app.tools.research import _cik
from app.tools.services import Edgar, Gleif

from .conftest import make_case, make_questions
from .fakes import FakeEdgar, make_context

AS_OF = date(2026, 12, 29)


@pytest.fixture
def desk(store):
    """A case with one document of two pages, and a researcher who works on LEN-2 and LEN-3."""
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender"))
    document = store.add_document(case.id, title="Annual report", kind="filing", document_type="annual_report", tier="A", content=b"x", published_on=date(2026, 4, 1),
                                  pages=[{"text": "Interest expense RMB 1,634.9 million\nCash and cash equivalents RMB 14,306.0 million"}, {"text": "Short-term debt RMB 3,648.9 million. The auditor gave an unqualified opinion."}])
    ctx = make_context(store, case)
    ctx.pages = store.pages(case.id, document.id)
    return ctx


def saved(ctx, **changed):
    return call_tool(ctx, "financial", "save_fact", {"question_id": "LEN-2", "item": "interest_expense", "value": "1,634.9", "currency": "RMB", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "page_id": ctx.pages[0].id, "quote": "Interest expense RMB 1,634.9 million", **changed})


# ------------------------------------------------------------------ never another company's accounts
@pytest.mark.parametrize("company, filers, found", [
    ("Tencent Holdings Limited", [(1744676, "Tencent Music Entertainment Group", "TME")], None),
    ("Sun Hung Kai Properties Limited", [(2070845, "SUN", "SUN")], None),
    ("Alibaba Group Holding Limited", [(1, "Alibaba Health Information Technology", "X"), (1577552, "Alibaba Group Holding Ltd", "BABA")], 1577552),
    ("Lenovo Group Limited", [(7, "Lenovo Group Ltd /ADR", "LNVGY")], 7)])
def test_a_company_with_a_similar_name_is_never_used_at_the_sec(store, company, filers, found):
    ctx = make_context(store, store.add_case(make_case(company=Company(legal_name=company, confirmed_by_user=True))), edgar=FakeEdgar(companies=filers))
    if found is None:
        with pytest.raises(ToolProblem, match="doesn't file with the SEC"):
            _cik(ctx)
    else:
        assert _cik(ctx) == found


def test_a_subsidiarys_figure_is_not_the_groups(desk):
    desk.store.update_case(desk.case_id, company=Company(legal_name="Tencent Holdings Limited", stock_code="0700.HK", confirmed_by_user=True))
    assert "another company" in saved(desk, company="Tencent Music Entertainment Group")["error"]
    for name in ("Tencent", "Tencent Holdings Ltd and its subsidiaries", "Tencent Holdings Limited (HKEX: 700)"):
        assert "fact_id" in saved(desk, company=name), name
    assert "fact_id" in saved(desk, company="Tencent Music Entertainment Group", item="music_listing", value=None, text_value="Its music unit is listed in New York")  # A fact in words may be about it


# ------------------------------------------------------------------ a model's small mistakes don't cost a turn
def test_a_forgotten_question_is_filled_in_only_if_it_is_clear(desk):
    left_out = {name: value for name, value in {"item": "interest_expense", "value": "1,634.9", "currency": "RMB", "scale": "million", "period_start": "2025-01-01", "period_end": "2025-12-31", "page_id": desk.pages[0].id, "quote": "Interest expense RMB 1,634.9 million"}.items()}
    assert "question_id" in call_tool(desk, "financial", "save_fact", left_out)["error"]  # Nobody knows which one
    desk.working_on = ["LEN-2", "LEN-3"]
    answer = call_tool(desk, "financial", "save_fact", left_out)
    assert next(fact for fact in desk.store.facts(desk.case_id) if fact.id == answer["fact_id"]).question_id == "LEN-2"
    assert "question_id" in call_tool(desk, "financial", "save_fact", {**left_out, "item": "something_else", "value": None, "text_value": "Words"})["error"]  # Two questions could be meant
    desk.working_on = ["LEN-3"]
    assert "gap_id" in call_tool(desk, "financial", "report_gap", {"item": "The loan schedule", "tried": ["The report"], "request": "Ask for the schedule"})


def test_a_long_explanation_is_shortened_and_not_refused(desk):
    answer = call_tool(desk, "financial", "report_gap", {"question_id": "LEN-3", "item": "The loan schedule " * 30, "tried": ["The report"], "request": "Ask the company for the schedule " * 40})
    gap = next(gap for gap in desk.store.gaps(desk.case_id) if gap.id == answer["gap_id"])
    assert len(gap.item) <= 200 and len(gap.request) <= 500 and gap.request.endswith("…") and not gap.request[:-2].endswith(" ")


def test_a_quote_on_another_page_names_that_page(desk):
    wrong = saved(desk, page_id=desk.pages[1].id)
    assert desk.pages[0].id in wrong["error"] and "fact_id" not in wrong  # It is never moved by itself
    assert "isn't on that page" in saved(desk, quote="Interest expense was RMB 1,634.9 million, says nobody")["error"]
    apart = saved(desk, page_id=desk.pages[1].id, item="short_term_debt", value="3,648.9", period_start=None, quote="The auditor gave an unqualified opinion.\nShort-term debt RMB 3,648.9 million.")
    assert "not together" in apart["error"]


def test_a_checker_can_only_mark_its_own_sentence(desk):
    desk.inbox["sentence_id"] = "sent_mine"
    assert "sent_mine" in call_tool(desk, "citation_checker", "mark_citation", {"sentence_id": "sent_other", "result": "supported", "reason": "Looks fine"})["error"]


# ------------------------------------------------------------------ services that answer with something else
def test_a_service_that_sends_a_web_page_instead_of_data_is_a_service_error():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, html="<html>We are doing maintenance</html>")))
    with pytest.raises(ServiceError):
        Edgar(client).json("https://data.sec.gov/submissions/CIK0001526125.json")
    with pytest.raises(ServiceError):
        Gleif(client).find("GDS Holdings Limited")
