"""The report as an editable document: the sheets, the person's own copy, what is let through, and the PDF."""
from __future__ import annotations

import io
import json
import re
from datetime import date

import pdfplumber
import pytest

from app.export.clean import clean
from app.export.document import EDITED, KINDS, ORIGINAL, Sheet, build_sheets, long_date, _no_codes
from app.export.designs import DESIGNS
from app.export.sheets_pdf import make_sheets_pdf
from app.settings import config

from .conftest import register
from .scripted import ScriptedModels
from .test_m4_api import approved_run, make_client, until

CLASSES = {"lead", "num", "two2", "side", "call", "rule", "cap", "note", "chart", "dt", "sv"}
VERDICTS = {"lender": "lend_with_conditions", "equity": "hold", "startup": "invest_with_conditions"}


@pytest.fixture(scope="module", params=list(VERDICTS))
def finished(request, tmp_path_factory):
    """One finished case for each goal. Tests share it, so each one restores the original."""
    with make_client(tmp_path_factory.mktemp(request.param), ScriptedModels(verdicts=(VERDICTS[request.param],) * 3)) as client:
        alice = register(client, "alice")
        yield client, alice, f"/api/cases/{approved_run(client, alice, goal=request.param)}/report", request.param


@pytest.fixture(scope="module")
def lender(tmp_path_factory):
    with make_client(tmp_path_factory.mktemp("one")) as client:
        alice = register(client, "alice")
        yield client, alice, f"/api/cases/{approved_run(client, alice)}/report"


def pages_of(pdf: bytes) -> list[str]:
    with pdfplumber.open(io.BytesIO(pdf)) as opened:
        return [page.extract_text() for page in opened.pages]


def test_the_document_shows_the_real_report(finished):
    client, alice, base, goal = finished
    made, data = client.get(f"{base}/document", headers=alice).json(), client.get(base, headers=alice).json()
    assert (made["report_id"], made["version"], made["company"], made["kind"], made["verdict"]) == (data["report"]["id"], 1, "GDS Holdings Limited", KINDS[goal], data["verdict"]["headline"])
    assert (made["edited"], made["updated_at"], made["footnote"]) == (False, None, "AI-generated report. Not reviewed by a person.")
    assert made["date"] == long_date(date.fromisoformat(data["case"]["as_of_date"]))
    names = [sheet["id"] for sheet in made["sheets"]]
    assert names[:2] == ["cover", "view"] and names[-2:] == ["sources", "appendix"] and len(set(names)) == len(names)
    assert [sheet["title"].split(".")[0] for sheet in made["sheets"][2:]] == [str(number) for number in range(1, len(names) - 1)]
    html = "".join(sheet["html"] for sheet in made["sheets"])
    for sentence in (item for section in data["report"]["sections"] if section["key"] not in ("decision_summary", "coverage", "sources") for item in section["sentences"]):
        assert _no_codes(sentence["text"], {ratio["code"]: ratio["name"] for ratio in data["ratios"]}).rstrip(".") in html
    assert not re.search(r"\b(?:COM|LEN|EQ|STA)-\d|\((?:[LEKST]\d{1,2})\)", html)  # A reader doesn't know the rule codes
    assert data["verdict"]["rule_used"] in html and "Request the refinancing plan with dates" in html and '<a href="#source-1">1, p.1</a>' in html and '<tr id="source-1">' in html
    assert html.count("Draft levels, not yet reviewed") == 1 and "Healthy at" not in html
    assert set(re.findall(r'class="([^"]+)"', html)) <= CLASSES
    assert ("If things get worse" in html) == (goal == "lender")
    assert all(clean(sheet["html"]) == sheet["html"] for sheet in made["sheets"])  # Saving without a change changes nothing


def test_the_pdf_has_its_notes_on_every_page(finished):
    client, alice, base, _ = finished
    reply = client.get(f"{base}/document/pdf", headers=alice)
    assert reply.status_code == 200 and reply.headers["content-type"] == "application/pdf"
    assert reply.headers["content-disposition"] == client.get(f"{base.removesuffix('/report')}/export?format=pdf", headers=alice).headers["content-disposition"]
    pages = pages_of(reply.content)
    for number, page in enumerate(pages, 1):
        assert "Draft recommendation. Not advice." in page and ORIGINAL in page and re.search(rf"\b{number}\b", page)
    assert "\n".join(pages).count("Draft levels, not yet reviewed") == 1 and "Our view" in pages[1]


def test_an_edit_is_kept_beside_the_report(finished):
    client, alice, base, _ = finished
    report, original = client.get(base, headers=alice).json(), client.get(f"{base}/document", headers=alice).json()
    sheets = [dict(sheet) for sheet in original["sheets"]]
    sheets[1]["html"] += "<p>Our own quite unusual remark</p>"
    sheets[2]["title"] = "Another title"
    saved = client.put(f"{base}/document", json={"report_id": original["report_id"], "sheets": sheets}, headers=alice).json()
    assert saved["edited"] and saved["updated_at"] and saved["footnote"] == "AI-generated report, edited by a person. Edits were not checked against the sources."
    assert saved["sheets"][1]["html"] == sheets[1]["html"] and saved["sheets"][2]["title"] == original["sheets"][2]["title"]
    assert client.get(f"{base}/document", headers=alice).json() == saved
    assert client.get(f"{base}/document?original=true", headers=alice).json() == original
    after = client.get(base, headers=alice).json()
    assert after["edited"] and not report["edited"] and {**after, "edited": False} == report  # The agents' report is the same
    pages = pages_of(client.get(f"{base}/document/pdf", headers=alice).content)
    assert all(EDITED in page and ORIGINAL not in page for page in pages) and "Our own quite unusual remark" in "\n".join(pages)
    assert "unusual remark" not in "\n".join(pages_of(client.get(f"{base.removesuffix('/report')}/export", headers=alice).content))
    assert client.delete(f"{base}/document", headers=alice).json() == original
    assert client.get(f"{base}/document", headers=alice).json() == original and not client.get(base, headers=alice).json()["edited"]


def test_only_the_owner_can_open_or_change_it(lender):
    client, alice, base = lender
    bob, made = register(client, "bob"), client.get(f"{base}/document", headers=alice).json()
    body = {"report_id": made["report_id"], "sheets": made["sheets"]}
    for reply in (client.get(f"{base}/document", headers=bob), client.put(f"{base}/document", json=body, headers=bob), client.delete(f"{base}/document", headers=bob), client.get(f"{base}/document/pdf", headers=bob)):
        assert reply.status_code == 404
    assert client.get(f"{base}/document").status_code == 401 and client.put(f"{base}/document", json=body).status_code == 401
    assert client.get(f"{base}/document", headers=alice).json() == made


def test_the_saved_copy_is_encrypted_on_disk(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        base = f"/api/cases/{approved_run(client, alice)}/report"
        made = client.get(f"{base}/document", headers=alice).json()
        made["sheets"][1]["html"] += "<p>Zanzibar secret remark</p>"
        assert client.put(f"{base}/document", json={"report_id": made["report_id"], "sheets": made["sheets"]}, headers=alice).status_code == 200
        files = [path.read_bytes() for path in (tmp_path / "var").rglob("*") if path.is_file()]
        assert files and not any(b"Zanzibar" in content for content in files)
        assert "Zanzibar" in client.get(f"{base}/document", headers=alice).text


def test_a_report_that_cannot_be_edited(tmp_path, lender):
    client, alice, base = lender
    made = client.get(f"{base}/document", headers=alice).json()
    put = lambda **changed: client.put(f"{base}/document", json={"report_id": made["report_id"], "sheets": made["sheets"], **changed}, headers=alice)  # noqa: E731
    assert (put(report_id="rep_old").status_code, put(report_id="rep_old").json()["code"]) == (409, "report_changed")
    assert put(sheets=made["sheets"][:-1]).json()["code"] == "wrong_sheets" and put(sheets=made["sheets"][::-1]).status_code == 422
    assert put(sheets=[{**made["sheets"][0], "id": "../x"}]).status_code == 422
    assert put(sheets=[{**made["sheets"][0], "html": "x" * 400_001}, *made["sheets"][1:]]).status_code == 422
    assert put(sheets=[{**sheet, "html": "x" * 390_000} for sheet in made["sheets"]]).status_code == 413
    assert not client.get(f"{base}/document", headers=alice).json()["edited"]
    with make_client(tmp_path) as other:
        carol = register(other, "carol")
        case_id = other.post("/api/cases", json={"goal": "lender", "company_name": "GDS Holdings Limited"}, headers=carol).json()["id"]
        other.post(f"/api/cases/{case_id}/runs", headers=carol)
        until(other, carol, case_id, "awaiting_approval")
        place = f"/api/cases/{case_id}/report/document"
        for reply in (other.get(place, headers=carol), other.get(f"{place}/pdf", headers=carol), other.delete(place, headers=carol), other.put(place, json={"report_id": "x", "sheets": [{"id": "cover", "title": "", "html": ""}]}, headers=carol)):
            assert (reply.status_code, reply.json()["code"]) == (409, "report_not_ready")


def test_a_new_run_makes_an_old_edit_out_of_date(tmp_path):
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice)
        place = f"/api/cases/{case_id}/report/document"
        old = client.get(place, headers=alice).json()
        body = {"report_id": old["report_id"], "sheets": old["sheets"]}
        assert client.put(place, json=body, headers=alice).json()["edited"]
        assert client.post(f"/api/cases/{case_id}/runs", headers=alice).status_code == 202
        until(client, alice, case_id, "finished")
        new = client.get(place, headers=alice).json()
        assert new["report_id"] != old["report_id"] and new["version"] == 2 and not new["edited"]
        assert client.put(place, json=body, headers=alice).status_code == 409


# ------------------------------------------------------------------ what is let through
@pytest.mark.parametrize("bad", [
    "<script>alert(1)</script>", "<p onclick=alert(1)>words</p>", '<a href="javascript:alert(1)">words</a>', '<a href="java\nscript:alert(1)">words</a>', '<a href=" JaVaScRiPt:alert(1)">words</a>', '<a href="data:text/html,alert(1)">words</a>', '<img src=x onerror=alert(1)>',
    '<iframe src="https://bad.example" srcdoc="alert(1)">alert(1)</iframe>', '<p style="background:url(https://bad.example/alert)">words</p>', '<p style="background-color:url(alert)">words</p>', '<span style="background-color:#fff;position:fixed;width:expression(alert(1))">words</span>',
    "<svg><script>alert(1)</script><a xlink:href='javascript:alert(1)'>alert</a></svg>", "<math><mtext><img src=x onerror=alert(1)></mtext></math>", "<style>p{color:red;content:'alert'}</style>", "<!--alert(1)-->", "<p><!--><script>alert(1)</script>--></p>", "<form action=//bad.example><input value=alert><textarea>alert</textarea></form>",
    "<noscript><p title='</noscript><img src=x onerror=alert(1)>'></noscript>", "<object data=alert></object><embed src=alert><video src=alert></video><link rel=stylesheet href=//bad.example/alert><meta http-equiv=refresh content='0;alert'><base href=//bad.example/alert>", "<template><img src=x onerror=alert(1)></template>",
])
def test_nothing_dangerous_is_saved(bad):
    made = clean(f"<p>before</p>{bad}<p>after</p>")
    assert not re.search(r"alert|script|onerror|onclick|url\(|<img|<iframe|<svg|<form|<input|expression|position|bad\.example|<!--", made, re.I), made
    assert made.startswith("<p>before</p>") and "after" in made and clean(made) == made


def test_bad_html_is_cleaned_before_it_is_saved(lender):
    client, alice, base = lender
    made = client.get(f"{base}/document", headers=alice).json()
    made["sheets"][1]["html"] = "<h1 onclick='x()'>Our view</h1><script>steal()</script><img src=x onerror=steal()><p class='call evil' style='position:fixed'>Kept</p>"
    saved = client.put(f"{base}/document", json={"report_id": made["report_id"], "sheets": made["sheets"]}, headers=alice).json()
    assert saved["sheets"][1]["html"].startswith('<h1>Our view</h1><p class="call">Kept</p>') and "script" not in saved["sheets"][1]["html"]
    client.delete(f"{base}/document", headers=alice)


@pytest.mark.parametrize("written, wanted", [
    ('<font color="#ff0000" face="Arial">words</font>', "<p>words</p>"),
    ('<p><span style="font-weight: 700; color: red">bold</span> <span style="font-style:italic">slanted</span> <span style="text-decoration-line: underline">under</span></p>', "<p><b>bold</b> <i>slanted</i> <u>under</u></p>"),
    ('<p><span style="background-color: rgb(255, 217, 184);">marked</span></p>', '<p><span style="background-color:#ffd9b8">marked</span></p>'),
    ('<p><span style="background-color: rgba(0, 0, 0, 0)">plain</span></p>', "<p>plain</p>"),
    ("<div>one</div><div><div>two</div></div><div><br></div>", "<p>one</p><p>two</p><p><br></p>"),
    ("loose&nbsp;words<p>next</p>", "<p>loose words</p><p>next</p>"),
    ('<div align="center">middle</div><h2 style="text-align: right">Right</h2>', '<p style="text-align:center">middle</p><h2 style="text-align:right">Right</h2>'),
    ("<ul><li>one</li><ul><li>inner</li></ul></ul>", "<ul><li>one<ul><li>inner</li></ul></li></ul>"),
    ("<ul><li><p>one</p><p>two</p></li></ul>", "<ul><li>one<br>two</li></ul>"),
    ("<p><b></b><i> </i></p><p>x &lt;b&gt; &amp; y</p>", "<p>x &lt;b&gt; &amp; y</p>"),
    ('<h2 id="evil"><span>1</span> Title</h2><h5>Small</h5>', "<h2><span>1</span> Title</h2><h3>Small</h3>"),
    ('<table><tr id="source-1"><td style="width:30%;color:red" onclick="x">a</td><td colspan="3">b</td></tr></table>', '<table class="dt"><tbody><tr id="source-1"><td style="width:30%">a</td><td>b</td></tr></tbody></table>'),
    ('<p><span class="sv" style="background:#b3261e">High</span> <span class="sv" style="background:#123456">Odd</span></p>', '<p><span class="sv" style="background-color:#b3261e">High</span> <span class="sv" style="background-color:#555a63">Odd</span></p>'),
    ('<p><a href="https://example.com/a?b=1&amp;c=2">out</a> <a href="#source-2">in</a> <a href="/api/x">gone</a></p>', '<p><a href="https://example.com/a?b=1&amp;c=2" target="_blank" rel="noopener noreferrer">out</a> <a href="#source-2">in</a> gone</p>'),
    ('<div class="side"><div><h3>Why</h3>x</div><aside><p class="num">High</p></aside></div>', '<div class="side"><div><h3>Why</h3><p>x</p></div><aside><p class="num">High</p></aside></div>'),
    ("<p><ol><li><span>1</span> Title</li></ol></p><h3><ul><li>item</li></ul></h3>", "<ol><li>1 Title</li></ol><ul><li>item</li></ul>"),  # Chrome puts a new list inside the old paragraph or heading
    ("", ""),
])
def test_what_a_browser_writes_becomes_plain(written, wanted):
    assert clean(written) == wanted and clean(wanted) == wanted


def test_very_deep_html_keeps_its_words():
    made = clean("<b>" * 3000 + "deep" + "</b>" * 3000 + "<p>after</p>")
    assert "after" in made and len(made) < 2000


# ------------------------------------------------------------------ the PDF of an edited report
def pdf_of(*html: str, **changed) -> list[str]:
    given = {"company": "Example Limited", "kind": "Pre-lending due diligence", "verdict": "No lend", "day": "30 December 2026", "footnote": EDITED, "review_status": "Draft levels, not yet reviewed", **changed}
    return pages_of(make_sheets_pdf([Sheet(id=f"s-{index}", title="x", html=clean(item)) for index, item in enumerate(html)], **given))


def test_long_content_flows_over_the_pages():
    long = "word " * 3000
    rows = "".join(f"<tr><th>start{number}</th><td>{'cell ' * 60}end{number}</td></tr>" for number in range(60))
    table = f"<table><thead><tr><th>Heading A</th><th>Heading B</th></tr></thead><tbody>{rows}<tr><td>tall</td><td>{long}lastcell</td></tr></tbody></table>"
    side = f'<div class="side"><div><h3>Why</h3><ul>{"".join(f"<li>point{number} {long[:900]}</li>" for number in range(40))}</ul></div><aside>{"<p>box</p>" * 80}<p>boxend</p></aside></div>'
    pages = pdf_of(f"<h1>{'Name ' * 60}</h1><p class='lead'>{long}</p>", f"{side}<p class='rule'>{long}ruleend</p>", f"<h2>{'Title ' * 80}</h2>{table}<p>{'x' * 9000}</p>", f"<table><thead><tr><th>{long}headend</th></tr></thead></table>", "<table><tr>" + "<td>narrow</td>" * 40 + "</tr></table>")
    text = "\n".join(pages)
    for wanted in ("boxend", "ruleend", "point39", "lastcell", "headend", *(f"start{number}" for number in range(60)), *(f"end{number}" for number in range(60))):
        assert wanted in text, wanted
    for page in pages:
        assert EDITED in page
        for number in range(60):
            assert (f"start{number}\n" in page or f"start{number} " in page) == (re.search(rf"\bend{number}\b", page) is not None)  # A row isn't cut
        assert "start" not in page or "Heading A" in page


def test_the_pdf_of_odd_edits():
    pages = pdf_of("", "<p>中文報告 简体 한국 Łódź ≥1.5x → 😀</p><p><a href='#source-9'>[9]</a> <a href='https://example.com/?a=1&b=2'>link</a></p>", "<ul><li><ol><li>only inner</li></ol></li></ul><hr><div class='two2'><div>left</div><div>right</div></div>", verdict="Analysis result: Lend with conditions (covers the borrower only, not a specific loan)", company="中文公司 " * 40)
    text = "\n".join(pages)
    assert "Łódź" in text and "link" in text and "only inner" in text and "left right" in text and "Covers the borrower only" in pages[0]
    assert all("Draft levels, not yet reviewed" in page for page in pages)  # Deleted beside the ratios, so it moves to the foot
    assert pdf_of("<p>Draft levels, not yet reviewed.</p>")[0].count("Draft levels") == 1


@pytest.mark.parametrize("design", DESIGNS)
def test_every_design_holds_the_whole_report(finished, design):
    """The same words in each look, and a note on each page. Long covers and dark pages go on over the next page."""
    client, alice, base, goal = finished
    reply = client.get(f"{base}/document/pdf?design={design}", headers=alice)
    assert reply.status_code == 200, reply.text
    words_of = lambda text: sorted(re.findall(r"[A-Za-z]{4,}", text))  # noqa: E731
    sheets = client.get(f"{base}/document", headers=alice).json()["sheets"]
    text = " ".join(pages_of(reply.content))
    assert set(words_of(" ".join(re.sub(r"<[^>]+>", " ", sheet["html"]) for sheet in sheets))) - set(words_of(re.sub(r"-\s+", "-", text))) == set()
    long = "word " * 900
    pages = pdf_of(f"<h1>{'Name ' * 40}</h1><p class='lead'>{long}coverend</p>", f"<h1>Our view</h1><div class='side'><div><p>{long * 3}viewend</p></div><aside><p>box</p></aside></div>", f"<h2><span>1</span> {'Title ' * 40}</h2><p>{long}textend</p>", design=design, kind="Start-up investment research", company="Company " * 30, verdict="Model result: Don't invest for now (covers the borrower only, not a specific loan)")
    assert all(any(wanted in page for page in pages) for wanted in ("coverend", "viewend", "textend"))
    assert all("Draft recommendation. Not advice." in page and "Edits were" in " ".join(page.split()) for page in pages)


def test_an_unknown_design_is_refused(lender):
    client, alice, base = lender
    assert client.get(f"{base}/document/pdf?design=../secret", headers=alice).status_code == 422


def test_the_disclosure_note_follows_the_setting(finished, monkeypatch):
    """Left out everywhere, also of a copy that was saved with it. If the setting is on, it stands once close to the decision on the web, in the PDF and in Word (A2.7)."""
    client, alice, base, goal = finished
    labels = config()["labels"]
    pdf = lambda: " ".join(" ".join(pages_of(client.get(f"{base}/document/pdf?design=house", headers=alice).content)).split())  # noqa: E731
    assert client.get(base, headers=alice).json()["verdict"]["disclosure"] == "" and "student project" not in client.get(f"{base}/document", headers=alice).text
    assert "student project" not in pdf() and "Draft recommendation. Not advice." in pdf()  # The short line at the foot of each page stays
    monkeypatch.setitem(labels, "show_disclosure", True)
    note = client.get(base, headers=alice).json()["verdict"]["disclosure"]
    assert "as an independent student project" in note and ("not an offer or approval of a loan" in note) == (goal == "lender")
    made = client.get(f"{base}/document", headers=alice).json()
    assert [sheet["id"] for sheet in made["sheets"] if "student project" in sheet["html"]] == ["view"] and made["sheets"][1]["html"].count("student project") == 1 and pdf().count("independent student project") == 1
    saved = client.put(f"{base}/document", json={"report_id": made["report_id"], "sheets": made["sheets"]}, headers=alice)
    assert saved.status_code == 200 and saved.text.count("independent student project") == 1
    monkeypatch.setitem(labels, "show_disclosure", False)
    again = client.get(f"{base}/document", headers=alice).json()
    assert again["edited"] and not any("student project" in sheet["html"] or "About this report" in sheet["html"] for sheet in again["sheets"]) and "student project" not in pdf()
    assert client.delete(f"{base}/document", headers=alice).status_code == 200


def test_missing_parts_say_so(lender):
    """An empty section keeps its title and says why it is empty. It never disappears without a word (O8)."""
    from app.api.reports import ReportView
    client, alice, base = lender
    data = json.loads(client.get(base, headers=alice).text)
    data["report"]["sections"] = [section for section in data["report"]["sections"] if section["key"] == "decision_summary"]
    for name in ("ratios", "findings", "facts", "gaps", "coverage", "decisions", "sources"):
        data[name] = []
    data["case"]["assumptions"], data["citations"] = [], {}
    sheets = {sheet.id: sheet.html for sheet in build_sheets(ReportView(**data))}
    assert all("Not found" in sheets[name] for name in ("borrower", "results-over-time", "worse-cases", "risks-and-changes")) and "Rule behind the decision" in sheets["view"] and ">None<" not in "".join(sheets.values())
    assert "No two sources" in sheets["contradictions"] and "No gap is on record" in sheets["unconfirmed"]


@pytest.mark.parametrize("swapped", [False, True])
def test_good_and_bad_reasons_are_told_apart_by_their_ratios(lender, swapped):
    """For a report without checked reasons. The agent's "for" can mean for lending, or for refusing. The ratios it names decide, not the name of the list."""
    from app.api.reports import ReportView
    client, alice, base = lender
    data = client.get(base, headers=alice).json()
    for section in data["report"]["sections"]:
        if section["key"] == "decision_summary":
            section["sentences"] = [item for item in section["sentences"] if not item["cells"]]
    good, bad = ["12-month cash cover is 2.10x and EBITDA interest cover is 3.31x."], ["Net leverage is 6.15x and gross leverage is 8.80x."]
    data["decisions"][-1].update(reasons_for=bad if swapped else good, reasons_against=good if swapped else bad)
    view = build_sheets(ReportView(**data))[1].html
    assert view.index("<h3>Reasons</h3>") < view.index("6.15x") < view.index("<h3>What is good</h3>") < view.index("3.31x")
    data["decisions"][-1].update(reasons_for=["Cash is fine"], reasons_against=["Debt is not"])
    view = build_sheets(ReportView(**data))[1].html
    assert "What is good" not in view and view.index("<h3>Reasons</h3>") < view.index("Cash is fine") < view.index("Debt is not")


@pytest.mark.parametrize("text, said", [
    ("Debt service cover (L1) is 0.25x", "Debt service cover is 0.25x"), ("L16 interest-only cover is 0.75x", "interest-only cover is 0.75x"), ("Only L16 fails", "Only Interest-only cover fails"),
    ("2 critical questions are open: LEN-1, LEN-3", "2 critical questions are open"), ("a full schedule (STA-5).", "a full schedule."), ("within the table in A3.10.", "within the table."), ("Form S-1 and FY2025, in Q4", "Form S-1 and FY2025, in Q4"),
    ('<a href="https://x.test/L16">L4</a>', '<a href="https://x.test/L16">L4</a>')])
def test_rule_codes_are_left_out_of_the_words(text, said):
    assert _no_codes(text, {"L1": "Debt service cover", "L16": "Interest-only cover"}) == said
