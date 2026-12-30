"""Gate 4: the whole journey over HTTP, live progress, the audit record, and exports that stay drafts until reviewed."""
from __future__ import annotations

import io
import json
import logging
import re
import tempfile
import time

import docx
import pdfplumber
import pytest
from fastapi.testclient import TestClient

from app.agents.context import Services
from app.data.encryption import new_key
from app.main import create_app
from app.settings import Secrets

from .conftest import GDS, register
from .fakes import FakeEdgar, FakeGleif, FakeSearch, docx_file, pdf_file, scanned_pdf, web, xlsx_file
from .scripted import GLEIF, Reply, ScriptedModels, call, edgar

DRAFT = "DRAFT — Not yet reviewed"


def make_client(tmp_path, models=None, **services):
    keys = Secrets(master_key=new_key(), data_dir=tmp_path / "var", llm_api_key="sk-test-secret", tavily_api_key="tvly-test-secret", sec_contact_email="test@example.com")
    return TestClient(create_app(keys, Services(**{**dict(edgar=edgar(), gleif=GLEIF, search=FakeSearch(), web=web({}), models=models or ScriptedModels()), **services})), base_url="http://localhost:8000")


@pytest.fixture
def server(tmp_path):
    with make_client(tmp_path) as client:
        yield client


def until(client, headers, case_id, *stages, seconds=40):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        case = client.get(f"/api/cases/{case_id}", headers=headers).json()
        if case["stage"] in stages and not client.app.state.jobs.is_running(client.app.state.sessions.owner(headers["Authorization"][7:]), case_id):
            return case
        time.sleep(0.05)
    raise AssertionError(f"still {case['stage']}: {case['stage_reason']}")


def new_case(client, headers, **body) -> str:
    reply = client.post("/api/cases", json={"goal": "lender", "company_name": GDS, "stock_code": "9698.HK", **body}, headers=headers)
    assert reply.status_code == 201, reply.text
    return reply.json()["id"]


def approved_run(client, headers, *stages, **body) -> str:
    case_id = new_case(client, headers, **body)
    assert client.post(f"/api/cases/{case_id}/runs", headers=headers).status_code == 202
    until(client, headers, case_id, "awaiting_approval")
    plan = client.get(f"/api/cases/{case_id}/plan", headers=headers).json()
    assert client.post(f"/api/cases/{case_id}/plan/approve", headers=headers).json()["code"] == "company_not_confirmed"
    assert client.put(f"/api/cases/{case_id}/plan", json={"company": plan["company"], "questions": plan["questions"]}, headers=headers).json()["company"]["confirmed_by_user"]
    assert client.post(f"/api/cases/{case_id}/plan/approve", headers=headers).status_code == 200
    until(client, headers, case_id, *(stages or ("awaiting_review",)))
    return case_id


def exported(client, headers, case_id) -> dict[str, str]:
    pdf = client.get(f"/api/cases/{case_id}/export?format=pdf", headers=headers)
    word = client.get(f"/api/cases/{case_id}/export?format=docx", headers=headers)
    assert pdf.status_code == word.status_code == 200, pdf.text
    with pdfplumber.open(io.BytesIO(pdf.content)) as opened:
        pages = [page.extract_text() for page in opened.pages]
    document = docx.Document(io.BytesIO(word.content))
    words = "\n".join([document.sections[0].header.paragraphs[0].text, *(line.text for line in document.paragraphs), *(cell.text for table in document.tables for row in table.rows for cell in row.cells), document.sections[0].footer.paragraphs[0].text])
    return {"pdf": "\n".join(pages), "docx": words, "pages": pages, "name": pdf.headers["content-disposition"]}


@pytest.mark.parametrize("words, widths, whole", [(60, [9, 42, 13, 36], True), (150, [9, 42, 13, 36], True), (340, [30, 30, 30, 10], False)])  # The last one is taller than a page
def test_a_table_row_is_not_split_across_two_pages(words, widths, whole):
    from app.export.content import Block, Content, Table
    from app.export.pdf import make_pdf
    rows = [[f"LEN-{number}", "A question", "Verified", f"start{number} " + "word " * words + f"end{number}"] for number in range(1, 16)]
    content = Content("Report", "Example", None, "footer", "Hold", [], [Block("7. Coverage", tables=[("", Table(["ID", "Question", "Status", "What to ask for"], rows, widths))])])
    with pdfplumber.open(io.BytesIO(make_pdf(content))) as opened:
        pages = [page.extract_text() for page in opened.pages]
    joined = "".join("".join(pages).split())
    assert all(f"start{number}" in joined and f"end{number}" in joined for number in range(1, 16))
    assert joined.count("word") >= 15 * words - len(pages)  # Nothing is lost. One word can stand on both sides of a page break
    for page in (page for page in pages if "start" in page):
        assert not whole or page.count("What to ask for") == 1  # The heading once on each page
        for number in range(1, 16):
            assert not whole or (f"start{number} " in page) == (re.search(rf"end{number}\b", page) is not None)


def test_long_text_in_an_export_is_cut_between_words():
    from app.export.content import short
    text = "Provide the internal top-20 counterparty list, or the large-exposure return, for the latest quarter"
    assert short(text, 200) == text
    assert short(text, 70) == "Provide the internal top-20 counterparty list, or the large-exposure …"
    assert short(text, 66) == "Provide the internal top-20 counterparty list, or the …"  # Never "large-exposu"
    assert short("x" * 30 + ", more words", 31) == "x" * 30 + " …"


def test_a_decision_that_waits_for_information_says_so(tmp_path):
    with make_client(tmp_path, ScriptedModels(verdicts=("no_lend_for_now",) * 3)) as client:
        alice = register(client, "alice")
        verdict = client.get(f"/api/cases/{approved_run(client, alice)}/report", headers=alice).json()["verdict"]
        assert (verdict["verdict"], verdict["label"], verdict["step"], verdict["missing_information"]) == ("no_lend_for_now", "No lend for now", "Hold for information", True)


def test_a_bank_is_tested_with_bank_ratios(tmp_path):
    models = ScriptedModels(verdicts=("no_lend_for_now",) * 3)
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        plan = client.get(f"/api/cases/{case_id}/plan", headers=alice).json()
        assert plan["company_type"] == "ordinary"
        assert client.put(f"/api/cases/{case_id}/plan", json={"company": plan["company"], "company_type": "bank"}, headers=alice).json()["company_type"] == "bank"
        client.post(f"/api/cases/{case_id}/plan/approve", headers=alice)
        until(client, alice, case_id, "awaiting_review")
        data = client.get(f"/api/cases/{case_id}/report", headers=alice).json()
    asked = json.loads(models.seen["researcher_financial"][0][1]["content"])
    assert asked["company_type"] == "bank" and {"cet1_ratio", "latest_quarter_profit"} <= set(asked["figure_names"]) and "adjusted_ebitda" not in asked["figure_names"]
    codes = {ratio["code"] for ratio in data["ratios"]}
    assert {f"K{number}" for number in range(1, 10)} <= codes and not any(code.startswith("L") for code in codes)
    assert data["verdict"]["rule_reasons"] == ["K1 can't be calculated"]
    asked_for = " ".join(gap["request"] for gap in data["gaps"])
    # After the second look, the user is asked for each figure once, in plain words and without the advice for the researchers.
    assert asked_for.count("own CET1 requirement with all its buffers") == 1 and "profit or loss of the newest quarter" in asked_for
    assert "cet1_minimum" not in asked_for and "only if the bank" not in asked_for


def test_the_whole_journey(server):
    alice = register(server, "alice")
    case_id = approved_run(server, alice)
    base = f"/api/cases/{case_id}"
    data = server.get(f"{base}/report", headers=alice).json()
    assert data["verdict"]["verdict"] == "lend_with_conditions" and data["verdict"]["label"] == "Lend with conditions" and data["verdict"]["notice"] == "Draft recommendation. Not advice. A person decides."
    assert len(data["report"]["sections"]) == 8 and len(data["coverage"]) == 12 and data["sources"] and data["models"]["research"]
    ratio = next(item for item in data["ratios"] if item["code"] == "L3" and item["variant"] == "main")
    assert ratio["display"] == "6.15x" and ratio["formula"] and ratio["input_fact_ids"]
    assert next(item for item in data["ratios"] if item["code"] == "L18")["level"] == "healthy" and data["findings"][0]["family"] and data["verdict"]["missing_information"] is False
    fact = next(item for item in data["facts"] if item["id"] == ratio["input_fact_ids"][0])
    page = server.get(f"{base}/pages/{fact['page_id']}?fact_id={fact['id']}", headers=alice).json()
    assert page["page"]["text"][page["quote_start"]:page["quote_end"]].replace(" ", "") == fact["quote"].replace(" ", "")

    draft = exported(server, alice, case_id)
    assert all(DRAFT in text for text in draft["pages"]) and DRAFT in draft["docx"] and "DRAFT" in draft["name"]
    for text in (draft["pdf"], draft["docx"]):
        for words in ("Lend with conditions", "6.15x", "Draft levels, not yet reviewed", "Not advice"):
            assert words in text, words

    sentence = next(item for section in data["report"]["sections"] if section["key"] == "analysis" for item in section["sentences"])
    review = lambda **body: server.post(f"{base}/reviews", json=body, headers=alice)  # noqa: E731
    finding = data["findings"][0]["id"]
    assert review(target_type="finding", target_id=finding, action="accept").json()["reviewer"] == "alice"
    edited = review(target_type="sentence", target_id=sentence["id"], action="edit", after="Cash was RMB 14,306.0 million at 31 December 2025.").json()
    assert edited["before"] == sentence["text"]
    final = data["decisions"][-1]["id"]
    assert review(target_type="verdict", target_id=final, action="override", after="no_lend").status_code == 422
    assert review(target_type="verdict", target_id=final, action="override", after="nonsense", reason="No good").status_code == 422
    assert review(target_type="verdict", target_id=final, action="override", after="no_lend", reason="Sector limit reached").json()["before"] == "lend_with_conditions"
    assert review(target_type="finding", target_id="find_madeup", action="accept").status_code == 404
    done = server.post(f"{base}/reviews/finish", headers=alice).json()
    assert done["stage"] == "reviewed" and done["draft_verdict"] == "no_lend"
    assert review(target_type="finding", target_id=finding, action="accept").json()["code"] == "wrong_stage"

    reviewed = exported(server, alice, case_id)
    assert DRAFT not in reviewed["pdf"] and DRAFT not in reviewed["docx"] and "reviewed" in reviewed["name"]
    assert "No lend" in reviewed["pdf"] and "Sector limit reached" in reviewed["docx"] and "31 December 2025" in reviewed["docx"] and "alice" in reviewed["pdf"]
    trail = server.get(f"{base}/reviews", headers=alice).json()
    assert [item["action"] for item in trail] == ["accept", "edit", "override", "accept"]


def test_progress_stream(server):
    alice = register(server, "alice")
    case_id = approved_run(server, alice)
    with server.stream("GET", f"/api/cases/{case_id}/progress", headers=alice) as reply:
        assert reply.headers["content-type"].startswith("text/event-stream")
        text = "".join(reply.iter_text())
    events = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
    assert len(events) > 10 and all(set(event) == {"time", "stage", "agent", "message", "counts"} for event in events)
    assert events[-1]["stage"] == "awaiting_review" and {"questions_answered", "questions_total", "sources_read", "conflicts", "gaps"} <= set(events[-1]["counts"])
    last = [line[4:] for line in text.splitlines() if line.startswith("id: ")][-1]
    with server.stream("GET", f"/api/cases/{case_id}/progress", headers={**alice, "Last-Event-ID": last}) as reply:
        assert "data:" not in "".join(reply.iter_text())  # Nothing is repeated


def test_a_split_result_is_settled_by_a_person(tmp_path):
    with make_client(tmp_path, ScriptedModels(verdicts=("lend_with_conditions", "no_lend_for_now", "lend_with_conditions"))) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice, "needs_person")
        assert client.get(f"/api/cases/{case_id}/export", headers=alice).json()["code"] == "report_not_ready"
        assert client.post(f"/api/cases/{case_id}/decide", json={"verdict": "maybe", "reason": "long enough reason"}, headers=alice).status_code == 422
        assert client.post(f"/api/cases/{case_id}/decide", json={"verdict": "no_lend_for_now", "reason": "The debt list has no dates"}, headers=alice).status_code == 202
        until(client, alice, case_id, "awaiting_review")
        data = client.get(f"/api/cases/{case_id}/report", headers=alice).json()
        assert data["verdict"]["decided_by"] == "person" and data["verdict"]["label"] == "No lend for now"
        assert data["reviews"][0]["reason"] == "The debt list has no dates"


def test_answers_to_the_intake_agent(tmp_path):
    models = ScriptedModels()
    real = models.intake
    models.intake = lambda ctx, agent, messages, turn: real(ctx, agent, messages, turn) if ctx.case.intake.purpose else Reply(calls=[call("ask_user", question="What is the loan for?", field="purpose")])
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        assert client.post(f"/api/cases/{case_id}/answers", json={"answer": "x"}, headers=alice).json()["code"] == "no_question"
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        assert until(client, alice, case_id, "intake")["pending_question"]["question"] == "What is the loan for?"
        assert client.post(f"/api/cases/{case_id}/runs", headers=alice).json()["code"] == "waiting_for_you"
        assert client.post(f"/api/cases/{case_id}/answers", json={"answer": "New data centre"}, headers=alice).status_code == 202
        assert until(client, alice, case_id, "awaiting_approval")["intake"]["purpose"] == "New data centre"


def test_out_of_scope_and_plan_rules(tmp_path):
    from app.schemas import Company
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif([Company(legal_name="Apple Inc.", place_of_registration="US-CA", hong_kong_incorporated=False)])) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice, company_name="Apple Inc.", stock_code=None)
        assert client.post(f"/api/cases/{case_id}/plan/approve", headers=alice).json()["code"] == "wrong_stage"
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        assert "Hong Kong" in until(client, alice, case_id, "out_of_scope")["stage_reason"]
        assert client.post(f"/api/cases/{case_id}/runs", headers=alice).json()["code"] == "out_of_scope"


def test_stop_and_run_again(tmp_path):
    models = ScriptedModels()
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        real, gate = models.cross_checker, {"slow": True}

        def slow(ctx, *rest):
            while gate["slow"] and not ctx.stop.is_set():
                time.sleep(0.02)
            ctx.check_stop()
            return real(ctx, *rest)
        models.cross_checker = slow
        case_id = new_case(client, alice)
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        plan = until(client, alice, case_id, "awaiting_approval") and client.get(f"/api/cases/{case_id}/plan", headers=alice).json()
        client.put(f"/api/cases/{case_id}/plan", json={"company": plan["company"]}, headers=alice)
        client.post(f"/api/cases/{case_id}/plan/approve", headers=alice)
        assert client.post(f"/api/cases/{case_id}/runs", headers=alice).json()["code"] == "already_running"
        time.sleep(1.5)
        assert client.post(f"/api/cases/{case_id}/stop", headers=alice).status_code == 200
        stopped = until(client, alice, case_id, "stopped")
        assert stopped["counts"]["facts"] > 0
        assert client.post(f"/api/cases/{case_id}/stop", headers=alice).json()["code"] == "not_running"
        gate["slow"] = False
        assert client.post(f"/api/cases/{case_id}/runs", headers=alice).status_code == 202
        until(client, alice, case_id, "awaiting_review")


def test_a_run_goes_on_after_logout_and_resumes_after_a_restart(tmp_path):
    models = ScriptedModels()
    real = models.cross_checker
    models.cross_checker = lambda ctx, *rest: time.sleep(0.6) or real(ctx, *rest)
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        case_id = new_case(client, alice)
        client.post(f"/api/cases/{case_id}/runs", headers=alice)
        until(client, alice, case_id, "awaiting_approval")
        plan = client.get(f"/api/cases/{case_id}/plan", headers=alice).json()
        client.put(f"/api/cases/{case_id}/plan", json={"company": plan["company"]}, headers=alice)
        client.post(f"/api/cases/{case_id}/plan/approve", headers=alice)
        client.post("/api/auth/logout", headers=alice)
        assert client.get(f"/api/cases/{case_id}", headers=alice).status_code == 401
        time.sleep(4)
        again = client.post("/api/auth/login", json={"username": "alice", "password": "correct horse battery"}).json()
        client.cookies.clear()
        until(client, {"Authorization": f"Bearer {again['token']}"}, case_id, "awaiting_review")


# ------------------------------------------------------------------ uploads
def upload(client, headers, case_id, content, name="file.pdf", **fields):
    return client.post(f"/api/cases/{case_id}/documents", files={"file": (name, content)}, data={"document_type": "audited_accounts", "published_on": "2026-01-05", **fields}, headers=headers)


def test_uploads_stay_in_memory_and_get_their_tier_from_code(server, monkeypatch):
    alice = register(server, "alice")
    case_id = new_case(server, alice)
    rolled = []
    real = tempfile.SpooledTemporaryFile.rollover
    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", lambda self: rolled.append(1) or real(self))
    big = pdf_file(*[f"Net revenue 11,432.3 page {number}" for number in range(3)]) + b"\n%" + b"0" * (3 * 1024 * 1024)  # Above the default 1 MB
    made = upload(server, alice, case_id, big)
    assert made.status_code == 201 and made.json()["tier"] == "A" and made.json()["page_count"] == 3 and not rolled
    assert upload(server, alice, case_id, big, name="other.pdf").json()["code"] == "duplicate_document"
    assert upload(server, alice, case_id, docx_file(), document_type="loan_application").json()["tier"] == "D"
    assert upload(server, alice, case_id, xlsx_file(), document_type="facility_letter", signed_and_complete="true").json()["tier"] == "A"
    scanned = upload(server, alice, case_id, scanned_pdf("hello"), document_type="other").json()
    page = server.app.state.sessions.owner(alice["Authorization"][7:]).store.pages(case_id, scanned["id"])[0]
    shown = server.get(f"/api/cases/{case_id}/pages/{page.id}", headers=alice).json()
    assert shown["image"].startswith("data:image/png;base64,") and shown["page"]["text"] == "scanned words"
    broken = upload(server, alice, case_id, b"%PDF-1.7 broken").json()
    assert broken["readable"] is False and broken["problem"]
    assert any(item["problem"] for item in server.get(f"/api/cases/{case_id}/documents", headers=alice).json())


def test_uploads_that_are_refused(server):
    alice, bob = register(server, "alice"), register(server, "bob")
    case_id = new_case(server, alice, as_of_date="2025-06-30")
    pdf, early = pdf_file("words"), {"published_on": "2025-01-05"}
    for reply, status, code in ((upload(server, alice, case_id, b"MZ not a document", **early), 415, "unsupported_file"), (upload(server, alice, case_id, pdf, published_on="2025-07-01"), 422, "refused"), (upload(server, alice, case_id, pdf, published_on=""), 422, "refused"),
                                (upload(server, alice, case_id, pdf, document_type="nonsense", **early), 422, "invalid_input"), (upload(server, alice, case_id, pdf, tier="A", **early), 422, "invalid_input"), (upload(server, bob, case_id, pdf, **early), 404, "not_found")):
        assert (reply.status_code, reply.json()["code"]) == (status, code), reply.text
    assert upload(server, alice, case_id, b"%PDF-" + b"0" * (51 * 1024 * 1024)).status_code == 413


# ------------------------------------------------------------------ privacy, errors and the API description
def test_another_user_reaches_nothing(server):
    alice, bob = register(server, "alice"), register(server, "bob")
    case_id = approved_run(server, alice)
    page = server.get(f"/api/cases/{case_id}/report", headers=alice).json()["facts"][0]["page_id"]
    for method, path, body in (("get", "", None), ("get", "/plan", None), ("put", "/plan", {}), ("post", "/plan/approve", None), ("get", "/documents", None), ("get", f"/pages/{page}", None), ("post", "/runs", None), ("get", "/progress", None), ("post", "/answers", {"answer": "x"}),
                               ("post", "/decide", {"verdict": "lend", "reason": "long enough reason"}), ("post", "/stop", None), ("get", "/report", None), ("get", "/export?format=pdf", None), ("get", "/reviews", None), ("post", "/reviews", {"target_type": "verdict", "target_id": "x", "action": "accept"}),
                               ("post", "/reviews/finish", None), ("delete", "", None)):
        reply = server.request(method, f"/api/cases/{case_id}{path}", json=body, headers=bob)
        assert (reply.status_code, reply.json()) == (404, {"code": "not_found", "message": "Not found"}), path
        assert server.request(method, f"/api/cases/{case_id}{path}", json=body).status_code == 401
    assert server.get(f"/api/cases/{case_id}", headers=alice).status_code == 200


def test_no_document_text_or_key_in_logs_files_or_replies(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    with make_client(tmp_path) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice)
        replies = "".join(client.get(path, headers=alice).text for path in (f"/api/cases/{case_id}", f"/api/cases/{case_id}/report", "/api/auth/me", "/openapi.json"))
    logged = "\n".join(record.getMessage() for record in caplog.records)
    raw = b"".join(path.read_bytes() for path in (tmp_path / "var").rglob("*") if path.is_file())
    for secret in ("sk-test-secret", "tvly-test-secret"):
        assert secret not in replies and secret not in logged and secret.encode() not in raw
    for words in ("GDS Holdings", "adjusted_ebitda line", "unqualified opinion", "Lend with conditions"):
        assert words not in logged and words.encode() not in raw, words


def test_errors_cors_and_openapi(server):
    alice = register(server, "alice")
    for reply in (server.get("/api/cases/none", headers=alice), server.get("/api/nothing"), server.post("/api/cases", json={}, headers=alice), server.put("/api/cases", headers=alice), server.get("/api/cases")):
        assert set(reply.json()) == {"code", "message"}
    asked = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    allowed = server.options("/api/cases", headers=asked)
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173" and allowed.headers["access-control-allow-credentials"] == "true"
    assert "access-control-allow-origin" not in server.options("/api/cases", headers={**asked, "Origin": "https://evil.example.com"}).headers
    described = server.get("/openapi.json").json()
    assert described["openapi"].startswith("3.") and "/api/cases/{case_id}/progress" in described["paths"] and "multipart/form-data" in json.dumps(described["paths"]["/api/cases/{case_id}/documents"])


def test_deleting_a_case(server):
    alice = register(server, "alice")
    case_id = approved_run(server, alice)
    assert server.delete(f"/api/cases/{case_id}", headers=alice).status_code == 204
    assert server.get(f"/api/cases/{case_id}", headers=alice).status_code == 404 and server.get("/api/cases", headers=alice).json() == []
