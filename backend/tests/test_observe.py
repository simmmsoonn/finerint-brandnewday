"""The internal evaluation logs and the Langfuse traces: what they hold, what they never hold, and that a run never depends on them."""
import json
import logging
import threading
import time
import uuid
from datetime import date
from types import SimpleNamespace

import pytest

from app.agents.context import Context
from app.agents.graph import run_case
from app.agents.models import Models
from app.data.store import OwnerStore
from app.observe import langfuse_sink
from app.observe.__main__ import show_list, show_run
from app.observe.clean import UPLOADED, Cleaner, cited
from app.observe.jsonl import JsonlFile, read
from app.observe.langfuse_sink import LangfuseRun, usage_details
from app.observe.settings import observe_settings
from app.observe.trace import QUIET, open_trace, start_of, tokens_of
from app.tools import call_tool

from .conftest import make_case, register
from .scripted import ALL_WRITERS, ScriptedModels
from .test_m3_workflow import Platform, approve, make_context, start

USAGE = SimpleNamespace(prompt_tokens=1000, completion_tokens=200, total_tokens=1200, prompt_tokens_details=SimpleNamespace(cached_tokens=400), completion_tokens_details=SimpleNamespace(reasoning_tokens=150))


class Counted(Models):
    """The real client code around the scripted answers, so every call is recorded and has a cost."""

    def __init__(self, script=None):
        super().__init__(client=object())
        self.script, self.here = script or ScriptedModels(), threading.local()

    def ask(self, ctx, agent, role, messages, **options):
        self.here.now = (ctx, agent, role)
        return super().ask(ctx, agent, role, messages, **options)

    def complete(self, model, messages, **options):
        reply = self.script.ask(*self.here.now, messages)
        reply.usage, reply.finish, reply.reasoning = USAGE, "stop", "I should compare the two figures first."
        return reply

    def structured(self, *given):
        return self.script.structured(*given)


def logs():
    return sorted(observe_settings().log_dir.glob("*.jsonl"))


def whole(store, script=None):
    ctx = start(store, Counted(script))
    run_case(ctx)
    first = ctx.run_id
    ctx = approve(ctx)
    run_case(ctx)
    assert ctx.run_id == first
    return ctx


# ------------------------------------------------------------------ the local log
def test_a_run_is_fully_written_down(store):
    ctx = whole(store)
    assert ctx.case.stage == "finished", ctx.case.stage_reason
    [path] = logs()  # One file, although the run waited for the approval in between
    assert path.name.endswith(f"_lender_{ctx.case_id}_{ctx.run_id}.jsonl")
    lines = [json.loads(text) for text in path.read_text(encoding="utf-8").splitlines()]
    events = [line["event"] for line in lines]
    assert events[0] == "run_start" and events[-1] == "run_end" and events.count("run_pause") == events.count("run_resume") == 1
    assert [line["seq"] for line in lines] == list(range(1, len(lines) + 1)) or len({line["seq"] for line in lines}) == len(lines)
    assert all(line["time"].endswith("Z") and line["run_id"] == ctx.run_id for line in lines)

    begin = lines[0]
    assert begin["session_id"] == begin["case_id"] == ctx.case_id and begin["goal"] == "lender" and "GDS Holdings" in begin["request"]["text"]
    assert begin["models"]["research"] and begin["rule_version"] == 13 and begin["uploaded_documents"] == []
    steps = [(line["node"], line["next_stage"]) for line in lines if line["event"] == "node_end"]
    assert steps[0] == ("intake", "awaiting_approval") and steps[-1] == ("verifying", "finished") and ("calculating", "deciding") in steps
    assert {"thinking", "agent_start", "agent_end", "agent_step", "node_start"} <= set(events)

    calls = [line for line in lines if line["event"] == "llm"]
    assert calls and all(line["tokens"] == {"input": 1000, "output": 200, "total": 1200, "reasoning": 150, "cached": 400} for line in calls)
    assert all({"agent", "role", "model", "seconds", "reply", "prompt", "attempt", "node"} <= set(line) for line in calls)
    assert any(asked["tool"] == "save_fact" and asked["arguments"]["item"] for line in calls for asked in line["reply"]["tool_calls"])
    tools = [line for line in lines if line["event"] == "tool"]
    assert tools and all(set(line["result"]) == {"ok", "data", "citations", "error"} and line["result"]["ok"] and "seconds" in line for line in tools)
    assert any(line["result"]["citations"] for line in tools)

    end = lines[-1]
    assert (end["status"], end["llm_calls"], end["tool_calls"]) == ("completed", len(calls), sum(line["event"] in ("tool", "tool_error") for line in lines))  # Both parts together
    assert end["tokens"]["total"] == 1200 * len(calls) == sum(used.get("total", 0) for used in end["tokens_by_agent"].values())
    assert {"intake", "supervisor", "researcher_financial", "decision_run_1", "writer_repayment"} <= set(end["tokens_by_agent"])
    assert end["seconds"] >= end["part_seconds"]


def test_the_log_can_be_read_with_one_command(store, capsys):
    whole(store)
    assert show_list() == 0 and show_run(None) == 0
    printed = capsys.readouterr().out
    assert "completed" in printed and "Tokens by agent" in printed and "researcher_financial" in printed


def recorded_ctx(store, platform=None, **case):
    ctx = make_context(store, store.add_case(make_case(**case)), models=Models(platform) if platform else ScriptedModels())
    ctx.run_id = "run_test"
    ctx.trace = open_trace(ctx)
    ctx.trace.run_start(**start_of(ctx))
    return ctx


def test_failed_model_calls_are_traceable(store, monkeypatch):
    import httpx
    import openai
    request = httpx.Request("POST", "https://models.example.com")
    refused = openai.BadRequestError("Error code: 400 - Invalid request parameters", response=httpx.Response(400, request=request), body=None)
    ctx = recorded_ctx(store, Platform(openai.APIConnectionError(message="no answer", request=request), ("fine", "stop"), ("", "length"), ("done", "stop"), refused))
    monkeypatch.setattr(ctx.stop, "wait", lambda seconds: False)
    ask = lambda: ctx.services.models.ask(ctx, "writer", "write", [{"role": "user", "content": "Write it"}])  # noqa: E731
    assert (ask().text, ask().text) == ("fine", "done")
    with pytest.raises(Exception, match="refused"):
        ask()
    ctx.trace.run_end("failed", "The model refused", "ModelRefused")
    lines = read(logs()[0])
    wrong = [line for line in lines if line["event"] == "llm_error"]
    assert [(line["error_type"], line["attempt"]) for line in wrong] == [("APIConnectionError", 1), ("OutOfSpace", 1), ("BadRequestError", 1)]
    assert wrong[2]["status_code"] == 400 and "Invalid request parameters" in wrong[2]["error"] and wrong[2]["tokens"]["input"] == 0 and wrong[2]["prompt"]["messages"] == 1
    assert (lines[-1]["status"], lines[-1]["error_type"], lines[-1]["llm_errors"]) == ("failed", "ModelRefused", 3)


def test_failed_tools_are_traceable(store):
    ctx = recorded_ctx(store)
    call_tool(ctx, "financial", "read_page", {"wrong": 1})
    call_tool(ctx, "financial", "read_page", {"page_id": "page_missing"})
    call_tool(ctx, "financial", "submit_decision", "{}")
    lines = [line for line in read(logs()[0]) if line["event"] == "tool_error"]
    assert [line["error_type"] for line in lines] == ["ValidationError", "ToolProblem", "ToolProblem"]
    assert lines[1]["arguments"] == {"page_id": "page_missing"} and lines[1]["result"]["ok"] is False and lines[1]["error"]


def test_each_line_is_on_disk_at_once_and_a_cut_line_is_skipped(tmp_path):
    file = JsonlFile(tmp_path / "x.jsonl")
    file.write({"event": "one"})
    assert read(file.path) == [{"event": "one"}]  # Not closed yet
    with file.path.open("a", encoding="utf-8") as crash:
        crash.write('{"event": "tw')
    assert read(file.path) == [{"event": "one"}]


def test_a_failed_run_ends_its_log_with_the_error(store):
    ctx = whole(store, ScriptedModels(broken=ALL_WRITERS))
    lines = read(logs()[0])
    assert ctx.case.stage == "failed" and (lines[-1]["event"], lines[-1]["status"], lines[-1]["error_type"]) == ("run_end", "failed", "WritingFailed")
    assert lines[-1]["llm_errors"] >= 1 and any(line["event"] == "node_end" and not line["ok"] for line in lines)


# ------------------------------------------------------------------ what is never written down
PRIVATE = "The director's private bank account at Hang Seng holds eleven million dollars, which nobody else knows."


def test_text_of_uploaded_files_is_never_written(store, monkeypatch):
    for full in ("false", "true"):
        monkeypatch.setenv("EVAL_LOG_FULL", full)
        case = store.add_case(make_case())
        document = store.add_document(case.id, title="Bank letter", kind="upload", document_type="bank_statements", tier="B", content=full.encode(), pages=[{"text": PRIVATE, "label": "1"}], published_on=date(2026, 12, 1))
        page = store.pages(case.id, document.id)[0]
        ctx = make_context(store, case, models=Models(Platform((f"It says: {PRIVATE.upper()}", "stop"))))
        ctx.run_id = f"run_{full}"
        ctx.trace = open_trace(ctx)
        ctx.trace.run_start(**start_of(ctx))
        call_tool(ctx, "financial", "read_page", {"page_id": page.id})
        call_tool(ctx, "financial", "save_fact", {"question_id": "LEN-2", "item": "note", "text_value": "short", "value": "11", "page_id": page.id, "quote": "eleven million"})
        ctx.services.models.ask(ctx, "writer", "write", [{"role": "user", "content": f"Read this. {PRIVATE}"}])
        ctx.trace.run_end("completed")
        text = next(path for path in logs() if path.name.endswith(f"run_{full}.jsonl")).read_text(encoding="utf-8")
        plain = "".join(text.split()).casefold()
        assert "hangseng" not in plain and "elevenmillion" not in plain and UPLOADED in text and "Bank letter" in text and '"tool": "save_fact"' in text


def test_a_scanned_upload_leaves_only_its_tokens(store):
    ctx = make_context(store, store.add_case(make_case()), models=Models(Platform((PRIVATE, "stop"))))
    ctx.run_id = "upload_1"
    ctx.trace = open_trace(ctx, kind="upload")
    assert ctx.services.models.transcribe(ctx, b"picture") == PRIVATE
    ctx.trace.run_end("completed")
    text = logs()[0].read_text(encoding="utf-8")
    assert "Hang Seng" not in text and "base64" not in text and '"event": "llm"' in text


def test_keys_and_pictures_never_appear():
    clean = Cleaner(secrets=["my-secret-value"])
    said = clean.text("Bearer abcdefghijklmnop sk-1234567890abcdef tvly-abcdef1234567890 my-secret-value data:image/png;base64,AAAA====")
    assert said == "[secret] [secret] [secret] [secret] [picture]"
    assert clean.value({"a": "x" * 5000, "b": list(range(50))})["a"].endswith("[5000 characters]") and "44 more" in clean.value(list(range(50)))[-1]
    assert cited({"page_id": "p1"}, {"facts": [{"fact_id": "f1", "source_fact_ids": ["f2", "f3"]}]}) == ["p1", "f1", "f2", "f3"]


def test_users_never_see_the_log(client, app, store):
    """No route serves it, and live progress holds the same fields as before."""
    paths = app.openapi()["paths"]
    assert not [path for path in paths if "log" in path.replace("login", "").replace("logout", "") or "trace" in path or "observe" in path]
    ctx = whole(store)
    shown = json.dumps(ctx.progress.since(ctx.key, 0))
    assert "compare the two figures" not in shown and "tokens" not in shown and set(ctx.progress.since(ctx.key, 0)[0]) == {"id", "time", "stage", "agent", "message", "event", "round", "counts"}
    assert "compare the two figures" not in json.dumps(store.calls(ctx.case_id))
    headers = register(client, "someone")
    assert client.get("/logs/eval", headers=headers).status_code == 404


def test_the_log_of_a_deleted_case_goes_too(client, app):
    headers = register(client, "owner")
    case = client.post("/api/cases", headers=headers, json={"goal": "lender", "company_name": "GDS Holdings Limited", "stock_code": "9698.HK", "as_of_date": "2026-12-29"}).json()
    folder = observe_settings().log_dir
    folder.mkdir(parents=True, exist_ok=True)
    mine, other = folder / f"t_lender_{case['id']}_run_1.jsonl", folder / "t_lender_case_other_run_2.jsonl"
    mine.write_text("{}"), other.write_text("{}")
    assert client.delete(f"/api/cases/{case['id']}", headers=headers).status_code == 204
    assert not mine.exists() and other.exists()


def test_logs_can_be_switched_off(store, monkeypatch):
    monkeypatch.setenv("EVAL_LOG_ENABLED", "false")
    assert open_trace(make_context(store, store.add_case(make_case()))) is QUIET and logs() == []


# ------------------------------------------------------------------ Langfuse
@pytest.mark.parametrize("settings, words", [({"LANGFUSE_ENABLED": "false"}, "switched off"), ({"LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": ""}, "isn't set up")])
def test_without_langfuse_a_run_goes_on_with_its_local_log(store, monkeypatch, caplog, settings, words):
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    langfuse_sink.shutdown()
    with caplog.at_level(logging.WARNING, logger="finerint"):
        assert whole(store).case.stage == "finished"
    warnings = [record.message for record in caplog.records if "Langfuse" in record.message]
    assert len(warnings) == 1 and words in warnings[0] and "local logs" in warnings[0]
    assert read(logs()[0])[-1]["status"] == "completed"


@pytest.fixture
def langfuse(monkeypatch):
    """The real SDK, with spans kept in memory instead of sent."""
    sdk = pytest.importorskip("langfuse")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    kept = InMemorySpanExporter()
    made = sdk.Langfuse(public_key=f"pk-lf-{uuid.uuid4()}", secret_key="sk-lf-test", base_url="http://localhost:9", tracer_provider=TracerProvider(), span_exporter=kept)
    monkeypatch.setattr(langfuse_sink, "client", lambda settings=None: made)
    monkeypatch.setattr(langfuse_sink, "send_soon", made.flush)
    yield kept
    made.shutdown()


def spans_of(kept):
    return {span.context.span_id: span for span in kept.get_finished_spans()}


def test_langfuse_gets_one_nested_trace_with_every_token(store, langfuse):
    ctx = whole(store)
    spans = spans_of(langfuse)
    lines = read(logs()[0])
    kind = lambda span: span.attributes.get("langfuse.observation.type")  # noqa: E731
    assert len({span.context.trace_id for span in spans.values()}) == 1  # Also after the approval
    generations = [span for span in spans.values() if kind(span) == "generation"]
    assert len(generations) == sum(line["event"] == "llm" for line in lines)
    assert len([span for span in spans.values() if kind(span) == "tool"]) == sum(line["event"] in ("tool", "tool_error") for line in lines)
    used = [json.loads(span.attributes["langfuse.observation.usage_details"]) for span in generations]
    assert sum(sum(one.values()) for one in used) == lines[-1]["tokens"]["total"]  # Nothing is counted twice
    assert used[0] == {"input": 600, "input_cached_tokens": 400, "output": 50, "output_reasoning_tokens": 150}

    def chain(span):
        names = []
        while span is not None:
            names.append((kind(span), span.name))
            span = spans.get(span.parent.span_id) if span.parent else None
        return names
    call = next(span for span in generations if span.name == "researcher_financial model call")
    assert chain(call)[1:] == [("agent", "researcher_financial"), ("chain", "researching"), ("agent", "lender run (continued)")]
    assert all(span.attributes.get("session.id") == ctx.case_id and span.attributes.get("user.id") for span in spans.values())
    root = next(span for span in spans.values() if span.name == "lender run")
    assert "goal:lender" in root.attributes["langfuse.trace.tags"] and ctx.run_id in root.attributes["langfuse.trace.metadata.run_id"]


def test_langfuse_gets_no_words_unless_that_is_switched_on(store, langfuse, monkeypatch):
    whole(store)
    sent = json.dumps([dict(span.attributes) for span in spans_of(langfuse).values()], default=str)
    assert "compare the two figures" not in sent and "GDS" not in sent and "unqualified" not in sent
    langfuse.clear()
    monkeypatch.setenv("LANGFUSE_SEND_CONTENT", "true")
    ctx = make_context(store, store.add_case(make_case()), models=Models(Platform(("The answer is here", "stop"))))
    ctx.run_id = "run_words"
    ctx.trace = open_trace(ctx)
    ctx.trace.run_start(**start_of(ctx))
    ctx.services.models.ask(ctx, "writer", "write", [{"role": "user", "content": "Write it"}])
    ctx.trace.run_end("completed")
    assert "The answer is here" in json.dumps([dict(span.attributes) for span in spans_of(langfuse).values()], default=str)


def test_the_whole_way_to_a_langfuse_server(store, monkeypatch):
    """The real client and sender, against a small server on this computer."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    pytest.importorskip("langfuse")
    got = []

    class Server(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.path, self.headers["Authorization"], self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass
    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for name, value in {"LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": f"pk-lf-{uuid.uuid4()}", "LANGFUSE_SECRET_KEY": "sk-lf-real-secret", "LANGFUSE_BASE_URL": f"http://127.0.0.1:{server.server_port}"}.items():
            monkeypatch.setenv(name, value)
        langfuse_sink.shutdown()
        assert whole(store).case.stage == "finished"  # The end of a run sends what is left
        traces = [entry for entry in got if entry[0] == "/api/public/otel/v1/traces"]
        assert traces and all(entry[1].startswith("Basic ") for entry in traces)
        assert "sk-lf-real-secret" not in logs()[0].read_text(encoding="utf-8")
    finally:
        langfuse_sink.shutdown()
        server.shutdown()


def test_errors_are_marked_in_langfuse(store, langfuse):
    ctx = recorded_ctx(store)
    call_tool(ctx, "financial", "read_page", {"page_id": "page_missing"})
    ctx.trace.run_end("failed", "x", "ModelFailed")
    marked = {span.name: span.attributes.get("langfuse.observation.level") for span in spans_of(langfuse).values()}
    assert marked == {"read_page": "ERROR", "lender run": "ERROR"}


def test_a_broken_langfuse_never_stops_a_run(store, monkeypatch, caplog):
    class Broken:
        create_trace_id = staticmethod(lambda seed: "0" * 32)

        def start_observation(self, **_):
            raise RuntimeError("down")
    monkeypatch.setattr(langfuse_sink, "client", lambda settings=None: Broken())
    with caplog.at_level(logging.WARNING, logger="finerint"):
        assert whole(store).case.stage == "finished"
    assert len([record for record in caplog.records if "trace was lost" in record.message]) == 2  # Once for each part
    assert read(logs()[0])[-1]["status"] == "completed"


def test_token_counts_in_both_forms():
    assert tokens_of(None) == {"input": 0, "output": 0, "total": 0}
    assert tokens_of({"prompt_tokens": 5, "completion_tokens": 2}) == {"input": 5, "output": 2, "total": 7}
    assert usage_details({"input": 5, "output": 2, "total": 7}) == {"input": 5, "output": 2}


def test_a_long_case_id_is_no_problem():
    fake = SimpleNamespace(create_trace_id=lambda seed: "0" * 32)
    run = LangfuseRun(fake, run_id="r", case_id="é" * 300, user_id="", goal="lender", kind="run", metadata={})
    assert len(run._about["session_id"]) == 200 and run._about["session_id"].isascii() and run._about["user_id"] == "local"
    assert Context and OwnerStore


def test_nobody_waits_for_langfuse(monkeypatch):
    """The end of a run and every chat answer used to wait up to 15 seconds for it."""
    sent, slow = threading.Event(), threading.Event()
    monkeypatch.setattr(langfuse_sink, "_client", SimpleNamespace(flush=lambda: (slow.wait(5), sent.set()), shutdown=lambda: None))
    began = time.monotonic()
    langfuse_sink.send_soon()
    assert time.monotonic() - began < 0.5 and not sent.is_set()
    slow.set()
    assert sent.wait(5)


def test_a_file_uploaded_during_a_run_is_hidden_too(store):
    case = store.add_case(make_case())
    ctx = make_context(store, case)
    ctx.trace = open_trace(ctx)
    words = "The applicant Chan Siu Ming owes 4,812,773 dollars to three private lenders"
    document = store.add_document(case.id, title="Application", kind="upload", document_type="loan_application", tier="D", content=b"x", published_on=date(2026, 5, 1), pages=[{"text": words}])
    [page] = store.pages(case.id, document.id)
    assert words in call_tool(ctx, "financial", "read_page", {"page_id": page.id})["text"]
    ctx.trace.note("financial", f"I read this: {words}", None)
    ctx.trace.run_end("completed")
    written = ctx.trace.path.read_text(encoding="utf-8")
    assert "Chan Siu Ming" not in written and "4,812,773" not in written and written.count(UPLOADED) >= 2
