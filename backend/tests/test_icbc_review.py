"""One test for each point of the review of the ICBC report (30 December 2026). The figures are ICBC's own."""
from __future__ import annotations

import io
import re
from datetime import date

import pytest

from app.agents.checking import confirm_passages, loose_ends, outdone, worth_another_round
from app.agents.intake import NO_LOAN, stated_assumptions
from app.agents.research import fill_bank_notes, run_research
from app.agents.writing import _repeats, mixed_profit, unproven_numbers
from app.data.reader import read_file
from app.data.store import new_id
from app.export.document import draw_sheets
from app.export.record import build_content
from app.rules.engine import Evidence, about_a_loan, run_rules
from app.rules.verdict import confidence, headline
from app.schemas import Company, Conflict, Intake, Question, Sentence
from app.settings import config
from app.tools import call_tool
from app.tools.records import _ABOUT_ONE_LOAN, bonds_at_cost, coming_buffer, evidence_status, page_sources, plan_rules
from app.tools.research import page_links

from .builders import document, fact
from .conftest import make_case, make_questions
from .fakes import FakeSearch, make_context
from .scripted import ScriptedModels
from .test_m2_tools import add_page

ICBC = "Industrial and Commercial Bank of China Limited"
YEAR, JUNE, SEPTEMBER = date(2025, 12, 31), date(2026, 6, 30), date(2026, 9, 30)
FAIR_VALUES = """(e) Fair value of financial assets and financial liabilities not carried at fair value
31 December 2025
Carrying
amount Fair value Level 1 Level 2 Level 3
Financial investments measured at amortised cost 12,140,183 12,585,295 36,672 12,457,693 90,930
31 December 2024
Carrying
amount Fair value Level 1 Level 2 Level 3
Financial investments measured at amortised cost 9,851,985 10,531,041 43,473 10,360,858 126,710"""
BUFFER = "17 流動性覆蓋率(%) 138.88 138.96\n註： (1) 本 集團於2025年11月升入全球系統重要性銀行第三組，按監管要求需在2027年1月1日起滿足\n2.0%的附加資本要求，報告期內仍按照第二組銀行附加資本要求1.5%執行。\n(2) 為不考慮臨時豁免存款準備金的槓桿率。"


def icbc(**rest):
    return make_case(company=Company(legal_name=ICBC, stock_code="1398.HK", place_of_registration="CN", listed_on_hkex=True, confirmed_by_user=True), as_of=date(2026, 12, 30), company_type="bank", **rest)


def rate(case, item, value, end, **rest):
    return fact(item, value, case=case, end=end, unit="percent", **rest)


def bank_figures(case, *more, without=()):
    facts = [rate(case, "cet1_ratio", "13.57", YEAR), rate(case, "cet1_ratio", "13.07", SEPTEMBER, page="page_B"), rate(case, "cet1_requirement", "9.00", YEAR), rate(case, "lcr", "138.61", YEAR), rate(case, "lcr", "138.88", SEPTEMBER, page="page_B"),
             rate(case, "nsfr", "126.35", YEAR), rate(case, "nsfr", "128.51", SEPTEMBER, page="page_B"), rate(case, "bad_loan_ratio", "1.31", YEAR), rate(case, "bad_loan_ratio", "1.29", SEPTEMBER, page="page_B"),
             rate(case, "cost_to_income", "29.48", YEAR), rate(case, "cost_to_income", "25.14", SEPTEMBER, page="page_B"), rate(case, "return_on_equity", "9.45", YEAR), rate(case, "return_on_equity", "9.33", SEPTEMBER, page="page_B"),
             fact("cet1_capital", "3837149", case=case, end=YEAR), fact("cet1_capital", "3982891", case=case, end=SEPTEMBER, page="page_B"), fact("net_profit", "370766", case=case, end=YEAR),
             fact("latest_quarter_profit", "111803", case=case, end=SEPTEMBER, start=date(2026, 7, 1), page="page_B"), fact("deposits", "39753110", case=case, end=SEPTEMBER, page="page_B"), fact("deposits", "39173265", case=case, end=JUNE, page="page_B")]
    return [item for item in [*facts, *more] if item.item not in without]


def rules(case, facts, questions=None, conflicts=()):
    return run_rules(Evidence(case, facts, {"page_A": document(), "page_B": document("B", "company_announcement", date(2026, 10, 30))}, questions or make_questions("lender"), list(conflicts)))


# ------------------------------------------------------------------ agent logic 1: old figures lead the decision
def test_the_newest_figures_lead_and_the_year_end_is_shown_beside_them():
    case = icbc()
    results = rules(case, bank_figures(case))
    shown = {code: (results.ratio(code).display, results.ratio(code).period, results.ratio(code).level) for code in ("K1", "K2", "K3", "K4")}
    assert shown == {"K1": ("13.1%", "2026-09-30", "healthy"), "K2": ("138.9%", "2026-09-30", "healthy"), "K3": ("128.5%", "2026-09-30", "healthy"), "K4": ("1.3%", "2026-09-30", "healthy")}
    assert "At 2026-09-30. It was 13.57% at 2025-12-31" in results.ratio("K1").notes
    # A ratio over part of a year isn't compared with a full year.
    costs = results.ratio("K5")
    assert (costs.display, costs.period) == ("29.5%", "2025-12-31") and any("25.14% for the part-year to 2026-09-30" in note for note in costs.notes)


def test_bad_loans_worked_out_at_a_newer_date_replace_an_older_stated_ratio():
    case = icbc()
    newer = [fact("bad_loans", "900", case=case, end=SEPTEMBER, page="page_B"), fact("total_loans", "30000", case=case, end=SEPTEMBER, page="page_B"), fact("total_loans", "20000", case=case, end=YEAR)]
    facts = [item for item in bank_figures(case, *newer) if not (item.item == "bad_loan_ratio" and item.period_end == SEPTEMBER)]
    assert rules(case, facts).ratio("K4").display == "3.0%"


# ------------------------------------------------------------------ agent logic 2: K7's rule is confirmed since version 7
def test_k7_no_longer_waits_for_a_reviewer():
    case = icbc()
    ratio = rules(case, bank_figures(case)).ratio("K7")
    assert (ratio.display, ratio.level) == ("1.5%", "healthy") and not any("still has to confirm" in note for note in ratio.notes)


# ------------------------------------------------------------------ must fix 7 and 1: the CET1 minimum rises, and shares were sold
def test_a_higher_requirement_that_is_already_known_is_shown():
    case = icbc()
    coming = [rate(case, "capital_buffer_next", "2.0", date(2027, 1, 1), page="page_B"), rate(case, "capital_buffer_now", "1.5", None, page="page_B")]
    results = rules(case, bank_figures(case, *coming))
    later = results.ratio("K1", variant="against 9.5%, from 2027-01-01")
    assert later.level == "healthy" and not later.sets_level and any("leaves 3.57 points" in note for note in later.notes)
    assert "The bank's requirement is 9%" in results.ratio("K1").notes
    # Once the date has passed, the higher requirement is the one that counts.
    after = rules(case.model_copy(update={"as_of_date": date(2027, 1, 15)}), bank_figures(case, *coming)).ratio("K1")
    assert "The bank's requirement is 9.5%" in after.notes


def test_a_share_sale_since_the_last_report_is_shown_as_an_estimate():
    case = icbc()
    sold = fact("cet1_capital_raised_after", "99969", case=case, end=date(2026, 12, 24), page="page_B")
    ratio = rules(case, bank_figures(case, sold)).ratio("K1", variant="with the shares sold since")
    assert (ratio.display, ratio.estimate, ratio.sets_level) == ("13.4%", True, False)


# ------------------------------------------------------------------ must fix 5: K8
def test_bonds_worth_more_than_their_book_value_hide_no_loss():
    case = icbc()
    pair = lambda book, fair: [fact("bonds_at_cost_book_value", book, case=case, end=YEAR), fact("bonds_at_cost_fair_value", fair, case=case, end=YEAR)]  # noqa: E731
    gain = rules(case, bank_figures(case, *pair("12140183", "12585295"))).ratio("K8")
    assert (gain.display, gain.level, gain.period) == ("0.0%", "healthy", "2025-12-31") and "worth RMB 445.1 billion more than their book value" in gain.notes[0]
    loss = rules(case, bank_figures(case, *pair("12140183", "10140183"))).ratio("K8")
    assert loss.display == "50.2%" and loss.level == "high"


def test_code_reads_the_fair_value_note_and_the_coming_buffer(store):
    assert bonds_at_cost([("p", FAIR_VALUES)])[YEAR][:2] == ("12,140,183", "12,585,295") and len(bonds_at_cost([("p", FAIR_VALUES)])) == 2
    british = "31 December 2025\nCarrying amount | Level 1 | Level 2 | Level 3 | Total fair value\nDebt instruments at amortised cost 153,973 | 75,000 | 70,000 | 2,000 | 147,000"
    assert bonds_at_cost([("p", british)])[YEAR][:2] == ("153,973", "147,000")
    assert bonds_at_cost([("p", FAIR_VALUES.replace("12,585,295", "12,585,999"))]).keys() == {date(2024, 12, 31)}  # The levels don't add up, so it isn't used
    assert coming_buffer([("p", BUFFER)], date(2026, 12, 30))[:3] == (date(2027, 1, 1), "2.0", "1.5")
    assert coming_buffer([("p", BUFFER)], date(2027, 2, 1)) is None
    english = "The Group will move to bucket 3. From 1 January 2027, a surcharge of 2.0% applies instead of 1.5%. Other requirements stay."
    assert coming_buffer([("p", english)], date(2026, 12, 30))[:3] == (date(2027, 1, 1), "2.0", "1.5")

    case = store.add_case(icbc())
    store.set_questions(case.id, make_questions("lender"))
    ctx = make_context(store, case)
    page = add_page(store, case, "Due to customers 37,311,778\n" + FAIR_VALUES)
    add_page(store, case, BUFFER, tier="B", kind="company_announcement")
    call_tool(ctx, "financial", "save_fact", dict(question_id="LEN-3", item="deposits", value="37,311,778", currency="RMB", scale="million", period_end="2025-12-31", page_id=page, quote="Due to customers 37,311,778"))
    assert fill_bank_notes(ctx) == 3 and fill_bank_notes(ctx) == 0  # Two dates and the buffer, once
    saved = {(item.item, item.period_end): item.value for item in store.facts(case.id)}
    assert saved[("bonds_at_cost_fair_value", YEAR)] == "12585295" and saved[("capital_buffer_next", date(2027, 1, 1))] == "2.0" and ("capital_buffer_now", None) in saved


# ------------------------------------------------------------------ must fix 6: K6
def test_k6_is_an_estimate_with_a_beta_of_one_and_never_a_finding():
    case = icbc()
    results = rules(case, bank_figures(case))
    ratio = results.ratio("K6")
    assert (ratio.display, ratio.level, ratio.estimate, ratio.sets_level) == ("2.8 pts", "healthy", True, False)
    assert any("1.5% + 1 x 5.14% = 6.64%" in note for note in ratio.notes) and any("unless beta is over about 1.5" in note for note in ratio.notes)
    weak = rules(case, [*bank_figures(case, without=("return_on_equity",)), rate(case, "return_on_equity", "3.0", YEAR)])
    assert weak.ratio("K6").level == "warning" and not [finding for finding in weak.findings if finding.code == "K6"]
    old = rules(case.model_copy(update={"as_of_date": date(2027, 6, 1)}), bank_figures(case))
    assert old.ratio("K6").result == "not_found"  # The stored rates are too old by then
    given = rules(icbc(intake=Intake(cost_of_equity="0.10")), bank_figures(case))
    assert given.ratio("K6").sets_level and not given.ratio("K6").estimate and given.ratio("K6").level == "warning"


# ------------------------------------------------------------------ must fix 4 and the headline: no loan request
def test_without_a_loan_request_the_loan_questions_are_left_out(store):
    case = store.add_case(icbc())
    ctx = make_context(store, case)
    assert not {"LEN-1", "LEN-6", "LEN-7"} & {rule["id"] for rule in plan_rules(ctx)} and len(plan_rules(ctx)) == 9
    everything = [{"id": question.id} for question in make_questions("lender")]
    call_tool(ctx, "intake", "find_company", {"name": ICBC})
    assert "saved" in call_tool(ctx, "intake", "save_plan", dict(questions=everything, assumptions=["The loan is unsecured", "It is tested as a bank"]))["status"]
    assert len(store.questions(case.id)) == 9 and store.get_case(case.id).assumptions == ["It is tested as a bank"]
    assert stated_assumptions(case)[0] == NO_LOAN and len(stated_assumptions(case)) == 2
    asked = icbc(intake=Intake(amount="1000000", purpose="general"))
    assert about_a_loan(asked) and headline("lender", "lend", loan_request=True) == "Analysis result: Lend"
    assert headline("lender", "lend", loan_request=False) == "Analysis result: Lend (covers the borrower only, not a specific loan)"
    # An uploaded application is a request too.
    store.add_document(case.id, title="Application", kind="upload", document_type="loan_application", tier="D", content=b"x", pages=[{"text": "We ask for HK$5 million"}], published_on=case.as_of_date)
    assert len(plan_rules(ctx)) == 12


@pytest.mark.parametrize("text, about", [
    ("Drawdown should not go ahead until the facility terms are on file.", True), ("The facility's purpose, amount and type were not provided.", True), ("The identity of the lending entity was not found.", True), ("No security or guarantor was named.", True),
    ("Request the facility letters.", False), ("The facility due in 2027 was refinanced.", False), ("The bad loan ratio was 1.29%.", False), ("Total loans grew by 5%.", False), ("The new loan of RMB 500 million is secured on two data centres.", False)])
def test_only_words_about_a_loan_that_nobody_asked_for_are_refused(text, about):
    assert bool(_ABOUT_ONE_LOAN.search(text)) is about


# ------------------------------------------------------------------ must fix 3: confidence
def test_an_explained_contradiction_with_a_weaker_source_is_not_verified_by_one_official_source(store):
    case = store.add_case(icbc())
    store.set_questions(case.id, make_questions("lender"))
    ctx = make_context(store, case)
    save = lambda page, words: call_tool(ctx, "legal", "save_fact", dict(question_id="COM-4", item="penalties", text_value=words, page_id=page, quote=words))["fact_id"]  # noqa: E731
    report, news = save(add_page(store, case, "No material administrative penalty was imposed", origin="icbc"), "No material administrative penalty"), save(add_page(store, case, "It received 428 penalties", tier="D", kind="web_page"), "It received 428 penalties")
    assert evidence_status(ctx, "COM-4")[0]
    call_tool(ctx, "cross_checker", "log_conflict", dict(question_id="COM-4", type="omission", fact_ids=[report, news], likely_explanation="Only material ones are in the report", settling_action="Ask for the schedule of penalties", state="explained"))
    assert not evidence_status(ctx, "COM-4")[0]
    questions = make_questions("lender", COM_4="single_source", LEN_1="single_source", LEN_7="single_source")
    level, reason = confidence("lender", questions, loan_request=False)
    assert level == "medium" and reason.endswith("COM-4")  # The loan questions don't count, but this one does


# ------------------------------------------------------------------ agent logic 3: the source checker
def test_a_sum_of_cited_figures_is_supported():
    case = icbc()
    stakes = [rate(case, "huijin_stake", "34.79", YEAR, id="one"), rate(case, "ministry_stake", "31.14", YEAR, id="two")]
    assert unproven_numbers("Huijin held 34.79% and the Ministry 31.14%, about 65.9% together.", stakes, [], "") == []
    assert unproven_numbers("Huijin held 34.79% and the Ministry 31.14%, about 66.9% together.", stakes, [], "") == ["66.9%"]
    assert unproven_numbers("Huijin held 34.79% and the Ministry 31.14%. The state holds 65.9%.", stakes, [], "") == ["65.9%"]  # It has to say that it adds them
    deposits = [fact("deposits", "39753110", case=case, end=SEPTEMBER, id="now"), fact("deposits", "39173265", case=case, end=JUNE, id="then")]
    assert unproven_numbers("Deposits rose by 1.5% in the quarter, or RMB 579,845 million.", deposits, [], "") == []


def test_a_wrong_page_is_corrected_and_an_unproven_fact_is_left_out(store):
    case = store.add_case(icbc())
    store.set_questions(case.id, make_questions("lender"))
    right = "During the reporting period, the Bank was not subject to material administrative penalty by other competent authority."
    pages = store.add_document(case.id, title="Annual report", kind="filing", document_type="annual_report", tier="A", content=b"ar", pages=[{"text": "The statements were audited, with unqualified auditors' reports being issued"}, {"text": right}], published_on=date(2026, 3, 27))
    first, second = store.pages(case.id, pages.id)

    class Checker(ScriptedModels):
        def structured(self, ctx, agent, role, messages, answer):
            asked = __import__("json").loads(messages[1]["content"])
            if "penalty" in asked["fact"]:
                there = "material administrative penalty by other competent authority" in asked["page"]
                return answer(shown="all" if there else "none", better_quote="not subject to material administrative penalty by other competent authority" if there else "")
            if "listed in 1990" in asked["fact"]:
                return answer(shown="part", words="The accounts were audited without a qualification")
            return answer(shown="none")

    ctx = make_context(store, case, models=Checker())
    save = lambda item, words: call_tool(ctx, "legal", "save_fact", dict(question_id="COM-4", item=item, text_value=words, page_id=first.id, quote="with unqualified auditors' reports being issued"))["fact_id"]  # noqa: E731
    moved, kept, dropped = save("penalties", "The Bank states no material administrative penalty"), save("auditor_opinion", "The accounts were audited without a qualification, and it was listed in 1990"), save("ownership", "The founder owns the whole company")
    confirm_passages(ctx)
    facts = {item.id: item for item in store.facts(case.id)}
    assert (facts[moved].page_id, facts[moved].quote) == (second.id, "not subject to material administrative penalty by other competent authority")
    assert facts[kept].page_id == first.id and facts[kept].text_value == "The accounts were audited without a qualification" and dropped not in facts
    assert page_sources(ctx)[facts[moved].page_id][1] == 2


def test_a_serious_lead_without_a_source_stays_as_an_open_point(store):
    """A live run dropped a class action quietly, because the fact was saved with the quote of another page."""
    from app.settings import warning_words

    assert re.search(warning_words()["lead"], "A class action lawsuit was filed in February 2026", re.I) and re.search(warning_words()["lead"], "Fitch affirmed its credit rating", re.I)
    assert not re.search(warning_words()["lead"], "The company came first at the Guangzhou Marathon", re.I)


def test_two_columns_are_read_one_after_the_other():
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pen = canvas.Canvas(buffer)
    pen.setFont("Helvetica", 9)
    left = ["Specialised investors invest in the national fund and"] * 18
    right = ["the Bank was not subject to any material penalty", "by another competent authority in this period, and"] * 9
    for number, (one, two) in enumerate(zip(left, right)):
        pen.drawString(50, 780 - number * 18, one)
        pen.drawString(320, 780 - number * 18, two)
    pen.showPage()
    pen.setFont("Helvetica", 9)
    for number in range(30):  # A table keeps its rows
        pen.drawString(50, 780 - number * 18, f"Customer deposits and other balances of group {number}")
        pen.drawString(340, 780 - number * 18, "37,311,778   34,836,973   12,140,183")
    pen.showPage()
    pen.save()
    prose, table = [page.text for page in read_file(buffer.getvalue()).pages]
    assert "material penalty\nby another competent authority" in prose and "group 3 37,311,778" in table


# ------------------------------------------------------------------ must fix 8: mixed profit figures
def test_total_profit_and_the_shareholders_part_are_never_mixed(store):
    case = icbc()
    part = [fact("net_profit_attributable", "173682", case=case, end=JUNE, start=date(2026, 1, 1))]
    assert "shareholders' part" in mixed_profit("Net profit was RMB 173,682 million, up 3.3%.", part)
    assert mixed_profit("Net profit attributable to shareholders was RMB 173,682 million.", part) is None
    stored = store.add_case(case)
    store.set_questions(stored.id, make_questions("lender"))
    ctx = make_context(store, stored)
    row = "Net profit 370,766 366,946 Attributable to: Equity holders of 368,562 365,863"
    page = add_page(store, stored, row)
    for value in ("370,766", "368,562"):
        call_tool(ctx, "financial", "save_fact", dict(question_id="LEN-2", item="net_profit", value=value, currency="RMB", scale="million", period_start="2025-01-01", period_end="2025-12-31", page_id=page, quote=row))
    assert {item.item: item.value for item in store.facts(stored.id)} == {"net_profit": "370766", "net_profit_attributable": "368562"}


# ------------------------------------------------------------------ must fix 1 and 2, and weak sources
def test_unfinished_events_and_news_figures_get_a_second_look(store):
    case = store.add_case(icbc())
    store.set_questions(case.id, make_questions("lender"))
    ctx = make_context(store, case, models=ScriptedModels(), search=FakeSearch())
    news = lambda words, **rest: add_page(store, case, words, tier="D", kind="web_page", **rest)  # noqa: E731
    placement, revenue = "The planned A-share private placement is still pending", "Revenue amounted to RMB446.163 billion, up 9.1%"
    call_tool(ctx, "business", "save_fact", dict(question_id="COM-5", item="placement", text_value=placement, page_id=news(placement), quote=placement))
    call_tool(ctx, "business", "save_fact", dict(question_id="COM-5", item="revenue", value="446.163", currency="RMB", scale="billion", period_start="2026-01-01", period_end="2026-06-30", page_id=news(revenue), quote=revenue))
    loose = loose_ends(ctx)
    assert [item.item for item in loose["pending"]] == ["placement"] and [item.item for item in loose["figures"]] == ["revenue"]
    assert worth_another_round(ctx)
    ctx.round = 2
    run_research(ctx)
    focus = {assignment.researcher: assignment.focus for assignment in ctx.assignments}
    assert "Find out how each one ended by 2026-12-30" in focus["business"] and "still pending" in focus["business"] and "revenue for 2026-01-01 to 2026-06-30" in focus["financial"]
    # The company's own figure replaces the one from the news.
    own = "Operating income 446,163"
    call_tool(ctx, "financial", "save_fact", dict(question_id="LEN-2", item="revenue", value="446,163", currency="RMB", scale="million", period_start="2026-01-01", period_end="2026-06-30", page_id=add_page(store, case, own, tier="B", kind="interim_results"), quote=own))
    facts = store.facts(case.id)
    assert {item.scale for item in facts if item.id in outdone(facts, page_sources(ctx))} == {"billion"} and not loose_ends(ctx)["figures"]


def test_the_company_page_gives_links_to_its_own_reports_only():
    page = b"""<html><body><a href="/download/2026/InterimResults.pdf">2026 Interim Results</a><a href="https://other.example/report.pdf">Report</a><a href="/careers">Careers</a>
    <a href="https://v.icbc.com.cn/Announce20261224_2.pdf">\xe5\x8f\x91\xe8\xa1\x8c\xe6\x83\x85\xe5\x86\xb5\xe6\x8a\xa5\xe5\x91\x8a\xe4\xb9\xa6</a><a href="https://www1.hkexnews.hk/announcement.pdf">Announcement</a></body></html>"""
    assert [link["url"] for link in page_links(page, "https://www.icbc.com.cn/investors")] == ["https://www.icbc.com.cn/download/2026/InterimResults.pdf", "https://v.icbc.com.cn/Announce20261224_2.pdf"]


# ------------------------------------------------------------------ wholesale funding
def test_a_line_of_the_liquidity_table_is_not_wholesale_borrowing(store):
    case = store.add_case(icbc())
    store.set_questions(case.id, make_questions("lender"))
    ctx = make_context(store, case)
    row = "5 無抵（質）押批發融資 20,804,726 8,269,525"
    save = lambda page: call_tool(ctx, "financial", "save_fact", dict(question_id="LEN-4", item="unsecured_wholesale_funding", value="20,804,726", currency="RMB", scale="million", period_end="2026-09-30", page_id=page, quote=row))  # noqa: E731
    assert "includes business customers' deposits" in save(add_page(store, case, "流動性覆蓋率\n1 合格優質流動性資產 12,779,219\n" + row, tier="B"))["error"]
    assert "fact_id" in save(add_page(store, case, "Balance sheet\n" + row, tier="B"))


# ------------------------------------------------------------------ the report itself
def test_a_rewrite_does_not_say_the_same_thing_twice():
    old = Sentence(id="a", text="Those 428 penalties total about RMB570.2 million and cover the head office.", kind="fact", fact_ids=["f"])
    assert _repeats(Sentence(id="b", text="The company discloses 428 fines, RMB570.2 million in all.", kind="fact", fact_ids=["f"]), [old])
    assert not _repeats(Sentence(id="c", text="Of these, 334 came from one regulator.", kind="fact", fact_ids=["f"]), [old])


def test_the_export_shows_the_scope_the_dates_and_what_rests_on_news(store):
    from app.agents.graph import run_case

    from .test_m3_workflow import whole_run
    from types import SimpleNamespace
    from app.api.reports import collect

    ctx = whole_run(store, ScriptedModels())
    owner = SimpleNamespace(store=store, user_id="u", username="u")
    data = collect(owner, ctx.case_id)
    assert data.verdict.headline == "Analysis result: Lend with conditions (covers the borrower only, not a specific loan)" and data.verdict.label == "Lend with conditions"
    data = data.model_copy(update={"facts": [item.model_copy(update={"tier": "D"}) for item in data.facts], "ratios": [ratio.model_copy(update={"period": "2026-09-30", "notes": ["At 2026-09-30"]}) for ratio in data.ratios]})
    content = build_content(data)
    assert (content.decision, content.scope, content.result_label) == ("Lend with conditions", "Covers the borrower only, not a specific loan", "Analysis result")
    html = {sheet.id: sheet.html for sheet in draw_sheets(content)}
    assert "outside report only, not confirmed by an official source" in "".join(html.values()) and "30 Sep 2026" in html["repayment"] and "Three cases" in html["worse-cases"]
    assert "Left out: the questions about a loan's purpose" in html["unconfirmed"]
