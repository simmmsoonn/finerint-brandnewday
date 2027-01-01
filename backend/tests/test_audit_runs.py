"""Bugs that an audit of the backend found in how runs start, end and recover."""
import json
import threading
import time
from datetime import date
from types import SimpleNamespace

import anyio
import pytest

from app.agents.context import Context, Progress, Stopped
from app.agents.jobs import Jobs
from app.agents.models import ModelRefused, Reply, ToolCall, run_agent
from app.data.encryption import KeyDropped
from app.tools import call_tool
from app.tools.base import TOOLS, Tool

from .conftest import make_case, make_questions
from .fakes import make_context
from .scripted import ScriptedModels
from .test_m3_workflow import approve, run_case, start


def test_a_run_that_is_out_of_time_still_writes_its_report(store):
    """The limit is there to end the research. It used to stop the writer too, so a slow run lost its report."""
    ctx = start(store)
    run_case(ctx)
    ctx = approve(ctx)
    real = ctx.services.models.cross_checker

    def slow(*rest):
        ctx.deadline = time.monotonic() - 1  # 40 minutes are over while sources are compared
        return real(*rest)
    ctx.services.models.cross_checker = slow
    run_case(ctx)
    assert ctx.case.stage == "finished", ctx.case.stage_reason
    assert len(store.report(ctx.case_id).sections) == 11 and store.latest_run(ctx.case_id)["state"]["round"] == 1


def test_an_approval_that_comes_while_the_last_step_is_closing_is_not_lost():
    """The plan is shown as ready a moment before the run's thread ends. An approval in that moment used to start nothing, and the case hung."""
    closing, may_close, stages, runs = threading.Event(), threading.Event(), {"case": "intake"}, []
    store = SimpleNamespace(get_case=lambda case_id: SimpleNamespace(stage=stages["case"]))
    owner = SimpleNamespace(user_id="user", store=store)

    def runner(ctx):
        runs.append(stages["case"])
        if stages["case"] == "intake":
            stages["case"] = "awaiting_approval"
            closing.set()
            may_close.wait(5)
        else:
            stages["case"] = "finished"
    jobs = Jobs(SimpleNamespace(hold=lambda owner: None, release=lambda owner: None), services=SimpleNamespace(), runner=runner)
    jobs.start(owner, "case")
    assert closing.wait(5)
    stages["case"] = "researching"  # What approve_plan does
    jobs.start(owner, "case")
    may_close.set()
    until = time.monotonic() + 5
    while stages["case"] != "finished" and time.monotonic() < until:
        time.sleep(0.01)
    assert runs == ["intake", "researching"]


def test_a_fault_inside_a_tool_is_an_answer_and_not_the_end_of_the_run(store, monkeypatch):
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender"))
    ctx = make_context(store, case)

    def broken(ctx, agent, arguments):
        raise RecursionError("a page nested 5,000 levels deep, with private words")
    tool = TOOLS["get_progress"]
    monkeypatch.setitem(TOOLS, "get_progress", Tool(tool.name, tool.text, tool.arguments, broken))
    answer = call_tool(ctx, "supervisor", "get_progress", {})
    assert "RecursionError" in answer["error"] and "private words" not in answer["error"]
    for error in (KeyDropped("gone"), Stopped("stop")):
        def ends(ctx, agent, arguments, error=error):
            raise error
        monkeypatch.setitem(TOOLS, "get_progress", Tool(tool.name, tool.text, tool.arguments, ends))
        with pytest.raises(type(error)):
            call_tool(ctx, "supervisor", "get_progress", {})


def test_a_broken_tool_call_in_the_conversation_can_be_repaired(store):
    """Some platforms refuse a whole conversation if one earlier tool call isn't valid JSON."""
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender"))
    ctx = make_context(store, case)
    sent = []

    class Strict:
        def ask(self, ctx, agent, role, messages, **options):
            sent.append(json.loads(json.dumps(messages)))
            for message in messages:
                for call in message.get("tool_calls", []):
                    try:
                        assert isinstance(json.loads(call["function"]["arguments"]), dict)
                    except (ValueError, AssertionError):
                        raise ModelRefused("HTTP 400") from None
            return Reply(calls=[ToolCall("call_1", "get_progress", '{"half": ')]) if len(sent) == 1 else Reply(text="done")
    ctx.services.models = Strict()
    run_agent(ctx, "supervisor", "check", "system", "user", steps=5, finished=lambda: False, unfinished=lambda: None)
    assert len(sent) == 3 and "weren't valid JSON" in sent[-1][-1]["content"]  # The reason is still there for the model


def test_an_event_is_only_checked_once(store):
    """A second round used to ask a model again about events it had already confirmed, which costs time and can change the answer."""
    from app.agents.checking import confirm_events
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender"))
    document = store.add_document(case.id, title="News", published_on=date(2026, 3, 4), kind="web_extract", document_type="reliable_news", tier="C", content=b"x", pages=[{"text": "The auditor resigned on 3 March 2026."}])
    page = store.pages(case.id, document.id)[0]
    asked = []

    class Models(ScriptedModels):
        def structured(self, ctx, agent, role, messages, answer):
            asked.append(agent)
            return answer(happened=True, about_this_company=True, reason="It says so")
    ctx = make_context(store, case, models=Models())
    store.add_fact(case.id, question_id="LEN-5", company=case.company.legal_name, scope="group", item="auditor", text_value="The auditor resigned", page_id=page.id, quote="The auditor resigned", event_rule="auditor_resigned", saved_by="test")
    confirm_events(ctx)
    confirm_events(ctx)
    assert len(asked) == 1


def test_waiting_progress_streams_leave_the_threads_free():
    """Each open progress page used to hold one of the 40 threads that answer every other request."""
    from app.api import runs

    async def go():
        progress = Progress()
        jobs = SimpleNamespace(progress=progress, is_running=lambda owner, case_id: True)
        store = SimpleNamespace(get_case=lambda case_id: SimpleNamespace(stage="researching", stage_reason=None), latest_run=lambda case_id: None, counts=lambda case_id: {})

        async def connected():
            return False
        sessions = SimpleNamespace(owner=lambda token: token)
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(jobs=jobs, sessions=sessions)), is_disconnected=connected, headers={"authorization": "Bearer x"}, cookies={})
        response = await runs.progress("case", SimpleNamespace(user_id="u", store=store), request, "²")  # A number that int() can't read
        body = response.body_iterator
        await body.__anext__(), await body.__anext__()
        most = 0
        async with anyio.create_task_group() as group:
            async def listen():
                await body.__anext__()
            group.start_soon(listen)
            for _ in range(10):
                await anyio.sleep(0.02)
                most = max(most, anyio.to_thread.current_default_thread_limiter().borrowed_tokens)
            progress.add(("u", "case"), {"message": "hello"})
        return most
    assert anyio.run(go) == 0
