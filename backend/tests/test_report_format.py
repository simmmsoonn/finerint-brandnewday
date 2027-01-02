"""The report format of 1 January 2027 (OUTPUT_FORMAT_FIXES, and W13 and W14 of AGENT_FIXES): required content for each type, tables and charts made by code, and designs that never change a word."""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date
from types import SimpleNamespace

import docx
import pdfplumber
import pytest

from app.agents.formats import main_section, sections_of, written_sections
from app.api.reports import collect
from app.export.clean import clean
from app.export.designs import DESIGNS
from app.export.document import Sheet, draw_sheets, rule_names
from app.export.record import build_content, check_content
from app.export.sheets_docx import make_sheets_docx
from app.export.sheets_pdf import make_sheets_pdf
from app.rules.results import fuller_lines, history_lines, latest_lines
from app.settings import config, report_formats
from app.tools import call_tool

from .conftest import make_case, register
from .fakes import make_context
from .scripted import ScriptedModels
from .test_fix_list import listed_case, put
from .test_m3_workflow import whole_run
from .test_m4_api import approved_run, make_client

VERDICTS = {"lender": "lend_with_conditions", "equity": "hold", "startup": "invest_with_conditions"}


@pytest.fixture(scope="module", params=list(VERDICTS))
def served(request, tmp_path_factory):
    with make_client(tmp_path_factory.mktemp(request.param), ScriptedModels(verdicts=(VERDICTS[request.param],) * 3)) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice, goal=request.param, intake={"amount": "50000000", "currency": "HKD", "purpose": "A new hall"} if request.param == "lender" else {})
        yield client, alice, case_id, request.param


def words_of(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as opened:
        return "\n".join(page.extract_text() for page in opened.pages)


def word_text(content: bytes) -> str:
    document = docx.Document(io.BytesIO(content))
    return " ".join(re.sub(r"<[^>]+>", " ", zipfile.ZipFile(io.BytesIO(content)).read("word/document.xml").decode()).split()) if document else ""


# ------------------------------------------------------------------ content
def test_every_type_has_its_own_sections_in_order(served):
    client, alice, case_id, goal = served
    made = client.get(f"/api/cases/{case_id}/report/document", headers=alice).json()
    titles = [sheet["title"].split(". ", 1)[-1] for sheet in made["sheets"]]
    own = [section["title"] for section in report_formats()["types"][goal]["sections"]]
    assert titles == ["Cover", "Our view", *own, "What doesn’t match", "Main risks", "What to do next", "What we couldn’t confirm", "Sources", "Appendix: full record"]
    html = "".join(sheet["html"] for sheet in made["sheets"])
    lacks = re.search(r"isn’t complete:</b> ([^<]*)", html)
    assert "Model result" not in html and (lacks is None or all(re.match(r"“(Results over time|Latest results|The business|[^”]+” in “Results over time)|No reason", part) for part in lacks[1].split(". ")))  # Every section is there. What the test's two years lack inside a table is named (Y15)
    about = client.get(f"/api/cases/{case_id}/report", headers=alice).json()["verdict"]
    assert about["headline"].startswith("Analysis result: ")


def test_without_a_loan_request_the_report_is_about_the_borrower():
    keys = lambda case, verdict: [section["key"] for section in sections_of(case, (), verdict)]  # noqa: E731
    case = make_case()
    case = case.model_copy(update={"intake": case.intake.model_copy(update={"amount": None, "purpose": None, "facility_type": None, "repayment_source": None, "collateral": None, "tenor_months": None})})
    assert keys(case, "lend") == ["borrower", "repayment", "results_over_time", "worse_cases"] and keys(case, "lend_with_conditions")[-1] == "conditions"


def test_the_final_check_names_what_is_missing(store, monkeypatch):
    """"Done when": removing one required item makes the check fail and name it (O18)."""
    ctx = whole_run(store, ScriptedModels(verdicts=("hold",) * 3), goal="equity")
    content = build_content(collect(SimpleNamespace(store=store, user_id="u"), ctx.case_id))
    inside = check_content(content, "equity")  # Only what its tables lack: the test company has two years
    assert all("Results over time" in problem or "revenue by segment" in problem or "Latest results" in problem for problem in inside)
    for part in content.body:
        less = content.model_copy(update={"body": [other for other in content.body if other.key != part.key]})
        assert any(part.title in problem for problem in check_content(less, "equity")), part.title
    assert set(check_content(content.model_copy(update={"headline": ""}), "equity")) - set(inside) == {"The reason in one line is missing"}
    assert content.disclosure == "" and not any("disclosure" in problem for problem in inside)
    monkeypatch.setitem(config()["labels"], "show_disclosure", True)
    assert set(check_content(content, "equity")) - set(inside) == {"The disclosure note close to the decision is missing"}  # Y2


def test_every_high_ratio_and_every_fact_is_in_the_report(served):
    client, alice, case_id, goal = served
    data = client.get(f"/api/cases/{case_id}/report", headers=alice).json()
    sheets = {sheet["id"]: sheet["html"] for sheet in client.get(f"/api/cases/{case_id}/report/document", headers=alice).json()["sheets"]}
    main = sheets[main_section(goal).replace("_", "-")]
    for ratio in data["ratios"]:
        if ratio["case_name"] == "base" and ratio["variant"] == "main" and ratio["level"] in ("high", "warning"):
            assert ratio["name"] in main and ratio["display"] in main
    facts = sheets["appendix"].split("How each ratio was worked out")[0]
    told = {(fact["company"], fact["item"], fact["value"], fact["scale"], fact["currency"], fact["period_start"], fact["period_end"], fact["scope"], None if fact["value"] and fact["scope"] != "segment" else fact["text_value"]) for fact in data["facts"]}
    assert facts.count("<tr>") == len(told) + 1  # Each one once, with all its sources (Y14)


# ------------------------------------------------------------------ what a section may hold (W13, O14)
def tool(store, goal="equity", key="business", **rules):
    case = listed_case(store, goal=goal)
    from .conftest import make_questions
    store.set_questions(case.id, make_questions(goal))
    page = store.pages(case.id, put(store, case, ["Annual Report 2025. The company sells games."], "annual_report").id)[0]
    facts = [store.add_fact(case.id, question_id="COM-3", company=case.company.legal_name, scope="group", item=f"point_{number}", text_value=f"The company sells game {number}", page_id=page.id, quote="The company sells games", saved_by="test") for number in range(8)]
    store.start_report(case.id)
    ctx = make_context(store, case)
    ctx.inbox["format"] = {**written_sections(case)[key], "allowed": {fact.id for fact in facts[:7]}, "needed": {facts[6].id}, "ratio_ids": set(), **rules}
    return ctx, facts, lambda **given: call_tool(ctx, "writer", "submit_section", {"key": key, **given})


def points(facts):
    return [{"text": f"{fact.text_value} everywhere.", "kind": "fact", "fact_ids": [fact.id]} for fact in facts]


def test_a_fact_of_another_section_is_refused(store):
    ctx, facts, submit = tool(store)
    assert "don't belong in this section" in submit(sentences=points(facts[7:]))["error"]
    assert submit(sentences=points(facts[:2]))["accepted"] == "business"


def test_a_full_section_keeps_the_first_points_and_what_has_to_appear(store):
    ctx, facts, submit = tool(store)  # Four points at most
    assert "at most 4" in submit(sentences=points(facts[:7]))["error"]
    assert submit(sentences=points(facts[:7]))["accepted"]
    kept = [sentence.fact_ids[0] for section in store.report(ctx.case_id).sections if section.key == "business" for sentence in section.sentences]
    assert kept == [fact.id for fact in [*facts[:4], facts[6]]]  # The last one is behind a High finding, so it doesn't count


def test_a_row_needs_its_cells(store):
    ctx, facts, submit = tool(store, key="risks_and_changes")
    row = {**points(facts[:1])[0], "cells": {"Likelihood": "Likely", "Impact": "Lower sales", "When": "2027"}}
    assert "has to be one of: High, Medium, Low" in submit(sentences=[row])["error"]
    row["cells"]["Likelihood"] = "High"
    assert submit(sentences=[row])["accepted"]
    saved = store.report(ctx.case_id).sections[-1].sentences[0]
    assert saved.cells == {"Likelihood": "High", "Impact": "Lower sales", "When": "2027"}


def test_a_figure_in_a_cell_is_checked_too(store):
    from app.agents.writing import _check_sentence
    from app.schemas import Sentence
    from app.tools.records import page_sources
    ctx, facts, _ = tool(store, key="risks_and_changes")
    from app.schemas import Section
    wrong = Sentence(id="sent_1", text="The company sells games.", kind="fact", fact_ids=[facts[0].id], cells={"Likelihood": "High", "Impact": "Costs 45.7% of sales", "When": "2027"})
    store.save_section(ctx.case_id, store.report(ctx.case_id).id, Section(key="risks_and_changes", sentences=[wrong]))
    _check_sentence(ctx, wrong, {fact.id: fact for fact in facts}, {}, {}, page_sources(ctx))
    saved = store.report(ctx.case_id).sections[-1].sentences[0]
    assert saved.citation_result == "unsupported" and "45.7%" in saved.citation_reason


# ------------------------------------------------------------------ tables over time and charts (O4, O13, O15, W14)
def results_case(store, *rows):
    """rows: (item, value, currency, start, end)"""
    case = listed_case(store)
    from .conftest import make_questions
    store.set_questions(case.id, make_questions("equity"))
    page = store.pages(case.id, put(store, case, ["Annual Report 2025"], "annual_report").id)[0]
    for item, value, currency, start, end in rows:
        store.add_fact(case.id, question_id="EQ-2", company=case.company.legal_name, scope="group", item=item, value=value, unit="currency", currency=currency, scale="million", period_start=start, period_end=end, page_id=page.id, quote="Annual Report 2025", saved_by="test")
    documents = {page.id: store.document(case.id, page.document_id)}
    return case, documents


Y = lambda year: (date(year, 1, 1), date(year, 12, 31))  # noqa: E731
H = lambda year: (date(year, 1, 1), date(year, 6, 30))  # noqa: E731


def test_three_years_and_the_newest_half_year_stand_apart(store):
    case, documents = results_case(store, *[("revenue", str(100 + year - 2020), "RMB", *Y(year)) for year in (2022, 2023, 2024, 2025)], ("net_profit", "-5", "RMB", *Y(2024)), ("net_profit", "9", "RMB", *Y(2025)), ("revenue", "60", "RMB", *H(2026)), ("revenue", "50", "RMB", *H(2025)),
                                   ("debt_due_by_year", "40", "RMB", None, date(2026, 12, 29)))
    made = history_lines(store.facts(case.id), documents, case)
    assert [period.label for period in made.periods] == ["2023", "2024", "2025", "Six months to Jun 2026"]
    lines = {line.name: line for line in made.lines}
    assert [lines["Revenue"].text(index, made.size) for index in range(4)] == ["103.0", "104.0", "105.0", "60.0"] and lines["Operating profit"].text(0, made.size) == "Not found"
    assert lines["Net profit"].change(1, 2) == "Turned positive" and lines["Revenue"].change(1, 2) == "+1%"
    now = latest_lines(store.facts(case.id), documents, case)
    assert [period.label for period in now.periods] == ["Six months to Jun 2025", "Six months to Jun 2026"] and now.lines[0].change(0, 1) == "+20%"


def test_a_chart_needs_two_values_of_one_currency(store):
    case, documents = results_case(store, ("revenue", "100", "RMB", *Y(2025)), ("revenue", "90", "USD", *Y(2024)), ("net_profit", "9", "RMB", *Y(2025)), ("net_profit", "8", "RMB", *Y(2024)))
    made = history_lines(store.facts(case.id), documents, case)
    assert [line.name for line in made.charted()] == ["Net profit"]  # The revenue of 2024 is in another currency
    ctx = make_context(store, case)
    ctx.inbox["format"] = {"key": "results_over_time"}
    assert "Leave every figure out" in call_tool(ctx, "writer", "create_chart", {"words": "Profit rose by 12% in the year"})["error"]
    assert call_tool(ctx, "writer", "create_chart", {"words": "Profit has grown in the last year"}) == {"accepted": True}
    ctx.inbox["format"] = {"key": "business"}
    assert "Only the section" in call_tool(ctx, "writer", "create_chart", {"words": "Profit has grown in the last year"})["error"]


def test_a_chart_with_one_value_is_refused_with_a_reason(store):
    case, _ = results_case(store, ("revenue", "100", "RMB", *Y(2025)))
    ctx = make_context(store, case)
    ctx.inbox["format"] = {"key": "results_over_time"}
    assert "fewer than two" in call_tool(ctx, "writer", "create_chart", {"words": "Sales have grown in the last year"})["error"]


def test_a_quarter_with_few_figures_stands_beside_the_fuller_half_year(store):
    quarter = (date(2026, 7, 1), date(2026, 9, 30))
    half = [(item, str(value), "RMB", *H(year)) for year in (2025, 2026) for item, value in (("revenue", 50 + year - 2025), ("operating_profit", 20), ("net_profit", 10), ("operating_cash_flow", 15))]
    case, documents = results_case(store, ("revenue", "100", "RMB", *Y(2025)), ("revenue", "30", "RMB", *quarter), *half)
    facts = store.facts(case.id)
    latest = latest_lines(facts, documents, case)
    assert latest.periods[-1].label == "Three months to Sep 2026" and history_lines(facts, documents, case).periods[-1].label == "Six months to Jun 2026"
    assert [period.label for period in fuller_lines(facts, documents, case, latest).periods] == ["Six months to Jun 2025", "Six months to Jun 2026"]


def test_one_peer_under_two_names_counts_once(store):
    """A live run counted Kuaishou twice, and the median moved."""
    from app.rules.figures import SourceInfo, build_history
    case = listed_case(store)
    made = [SimpleNamespace(id=f"f{number}", item="peer_pe", company=name, value=value, scale="one", unit="ratio", currency=None, scope="group", text_value=None, quote="", period_end=None, period_start=None) for number, (name, value) in enumerate([("Kuaishou", "11.3"), ("Kuaishou Technology", "11.3"), ("Baidu (9888.HK)", "15.9"), ("Baidu (SEHK:9888)", "16"), ("Bank of China", "5"), ("Bank of China (Hong Kong) Insurance", "7")])]
    peers = build_history(made, {fact.id: SourceInfo("C") for fact in made}, case.company.legal_name).peers
    assert list(peers) == ["Kuaishou", "Baidu (9888.HK)", "Bank of China", "Bank of China (Hong Kong) Insurance"]


def test_a_code_of_our_own_list_never_goes_to_another_company():
    from app.schemas import Company
    from app.tools.companies import can_hold, owner_of
    assert owner_of("0700.HK").legal_name.startswith("Tencent Holdings")
    assert can_hold(Company(legal_name="TENCENT HOLDINGS LTD"), "0700.HK") and not can_hold(Company(legal_name="Tencent Music Entertainment Group"), "0700.HK")
    assert can_hold(Company(legal_name="Any Small Firm Limited"), "8888.HK")  # A code that the list doesn't have


# ------------------------------------------------------------------ designs (O16, O11)
def test_a_design_changes_the_look_and_never_a_word(served):
    client, alice, case_id, _ = served
    base = f"/api/cases/{case_id}/report/document"
    files = {name: (client.get(f"{base}/pdf?design={name}", headers=alice).content, client.get(f"{base}/docx?design={name}", headers=alice).content) for name in ("house", "nightline", "panorama")}
    figures = lambda text: sorted(re.findall(r"\d[\d,.]*\d", text))  # noqa: E731
    first, *others = (word_text(word) for _, word in files.values())
    assert all(figures(text) == figures(first) for text in others) and len({pdf for pdf, _ in files.values()}) == 3
    assert len({zipfile.ZipFile(io.BytesIO(word)).read("word/document.xml").count(b"<w:hyperlink") for _, word in files.values()}) == 1
    assert client.get(f"{base}/docx?design=swiss-grid", headers=alice).status_code == 422


def test_web_pdf_and_word_show_the_same(served):
    client, alice, case_id, _ = served
    base = f"/api/cases/{case_id}/report/document"
    sheets = client.get(base, headers=alice).json()["sheets"]
    pdf, word = words_of(client.get(f"{base}/pdf", headers=alice).content), word_text(client.get(f"{base}/docx", headers=alice).content)
    place = -1
    for sheet in sheets[2:]:
        title = sheet["title"].split(". ", 1)[1]
        assert title in pdf and title in word
        assert word.index(title, place + 1) > place  # In the same order
        place = word.index(title, place + 1)
    plain = lambda text: text.replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<").replace("−", "-")  # noqa: E731
    squeezed = re.sub(r"\s", "", plain(pdf))
    for cell in re.findall(r"<td[^>]*>([^<]{2,40})</td>", "".join(sheet["html"] for sheet in sheets)):
        assert re.sub(r"\s", "", plain(cell)) in re.sub(r"\s", "", plain(word)), cell
        assert all(part in squeezed for part in plain(cell).split()), cell  # A narrow cell of the PDF goes on over two lines


def drawn(store, name, **changed):
    ctx = whole_run(store, ScriptedModels(verdicts=("hold",) * 3), goal="equity")
    data = collect(SimpleNamespace(store=store, user_id="u"), ctx.case_id)
    content = build_content(data).model_copy(update=changed)
    given = dict(company=content.title, kind=content.type, verdict=data.verdict.headline, day=content.date, footnote=content.status, charts=content.charts, design=name)
    sheets = draw_sheets(content, rule_names(data.ratios))
    return make_sheets_pdf(sheets, **given, review_status=content.levels_note), make_sheets_docx(sheets, **given)


@pytest.mark.parametrize("name", DESIGNS)
def test_every_design_holds_a_long_name_and_an_empty_cover(store, name):
    long = "The Very Long Name of a Holding Company with Many Words and Subsidiaries in Several Places International Group Limited"
    pdf, word = drawn(store, name, title=long, metrics=[])
    text = words_of(pdf)  # On a narrow cover a very long name goes on over the next page
    assert all(text.count(word) >= 1 for word in long.split()) and re.sub(r"\s", "", long) in re.sub(r"\s", "", word_text(word))


def test_a_chart_in_the_text_is_only_its_name():
    """Nobody can type other figures into a chart, and what the page drew inside it is never saved."""
    assert clean('<div class="chart" data-chart="results"><svg><text>99</text></svg>words</div>') == '<div class="chart" data-chart="results"></div>'
    assert clean('<div class="chart" data-chart="../x">words</div><p>after</p>') == "<p>after</p>"


PICTURED = [name for name, design in DESIGNS.items() if design.picture]


def pictured(name, view):
    sheets = [Sheet(id="cover", title="Cover", html="<h1>Acme</h1><p class='lead'>In one line</p><hr/><div class='two2'><div><p>Price</p><p class='num'>HKD 12</p></div></div>"), Sheet(id="view", title="Our view", html=view), Sheet(id="s1", title="Facts", html="<h2><span>1</span> Key facts</h2><p>textend</p>")]
    return make_sheets_pdf(sheets, company="Acme", kind="Equity research", verdict="Analysis result: Hold", day="2 January 2027", footnote="AI-generated report.", review_status="Draft", design=name)


@pytest.mark.parametrize("name", PICTURED)
def test_a_photo_on_our_view_leaves_room_for_the_text(name):
    """A short view has one page, a long one goes on, and a person may delete its title or all of it."""
    import pypdfium2
    texts = lambda body: [page.get_textpage().get_text_range() for page in pypdfium2.PdfDocument(body)]  # noqa: E731
    short = texts(pictured(name, "<h1>Our view</h1><p>Short viewend</p>"))
    assert len(short) == 3 and "HKD 12" in short[0] and "viewend" in short[1] and "textend" in short[2]
    long = texts(pictured(name, "<h1>Our view</h1><p>" + "word " * 1500 + "viewend</p>"))
    assert len(long) > 3 and any("viewend" in page for page in long) and "textend" in long[-1]
    assert "viewend" in texts(pictured(name, "<p>viewend</p>"))[1] and len(texts(pictured(name, ""))) >= 2


def test_a_missing_photo_never_fails_a_report(monkeypatch, tmp_path):
    from app.export import covers
    monkeypatch.setattr(covers, "PHOTOS", tmp_path)
    covers._photo.cache_clear()
    try:
        assert all(pictured(name, "<h1>Our view</h1><p>x</p>").startswith(b"%PDF") for name in DESIGNS)
    finally:
        covers._photo.cache_clear()
