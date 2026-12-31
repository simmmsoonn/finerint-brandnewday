from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated, Any, AsyncIterator

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, Header, Request
from fastapi.responses import StreamingResponse

from ..data.encryption import KeyDropped
from ..data.store import NotFound
from ..rules.verdict import VerdictInputs
from .cases import CaseView, view
from .deps import CurrentOwner, session_token
from .errors import ApiError

_WAITING = CapacityLimiter(500)  # Threads of their own for open progress pages. The normal 40 answer every other request

router = APIRouter(prefix="/api/cases/{case_id}", tags=["runs"])


@router.post("/runs", status_code=202)
def start_run(case_id: str, owner: CurrentOwner, request: Request) -> CaseView:
    """Starts the intake step. After a run has ended, starts a new one on the same documents and facts."""
    jobs, case = request.app.state.jobs, owner.store.get_case(case_id)
    if jobs.is_running(owner, case_id):
        raise ApiError(409, "This case is already running", "already_running")
    if case.stage == "awaiting_approval":
        raise ApiError(409, "This case is waiting for you to approve the company and the plan", "waiting_for_you")
    if case.stage in ("stopped", "failed", "finished"):
        approved = case.company.confirmed_by_user and bool(owner.store.questions(case_id))
        owner.store.reset_for_new_run(case_id)
        owner.store.set_stage(case_id, "researching" if approved else "intake")
    elif case.stage == "out_of_scope":
        raise ApiError(409, "This company is out of scope. Create a new case for another company", "out_of_scope")
    jobs.start(owner, case_id)
    return view(owner, owner.store.get_case(case_id))


@router.post("/stop")
def stop_run(case_id: str, owner: CurrentOwner, request: Request) -> CaseView:
    """Stops the run and keeps partial results."""
    case = owner.store.get_case(case_id)
    if not request.app.state.jobs.stop(owner, case_id):
        if case.stage in ("out_of_scope", "finished", "stopped", "failed"):
            raise ApiError(409, "This run has already ended", "not_running")
        owner.store.set_stage(case_id, "stopped", "You stopped this run. Everything found so far is kept.")
        if run := owner.store.latest_run(case_id):
            owner.store.save_run(run["id"], ended=True)
    return view(owner, owner.store.get_case(case_id))


def saved_inputs(owner: Any, case_id: str) -> VerdictInputs:
    for run in reversed(owner.store.runs(case_id)):
        if "verdict_inputs" in run["state"]:
            return VerdictInputs(**run["state"]["verdict_inputs"])
    raise ApiError(409, "Nothing has been calculated for this case yet", "wrong_stage")


@router.get("/progress", response_class=StreamingResponse, responses={200: {"content": {"text/event-stream": {}}, "description": "Events with time, stage, agent, message, event (started, finished or null), round and counts"}})
async def progress(case_id: str, owner: CurrentOwner, request: Request, last_event_id: Annotated[str | None, Header()] = None) -> StreamingResponse:
    case = await to_thread.run_sync(owner.store.get_case, case_id)
    jobs, key = request.app.state.jobs, (owner.user_id, case_id)
    session = session_token(request)
    after = int(last_event_id) if (last_event_id or "").isdecimal() else 0
    if not jobs.progress.last(key) and (saved := await to_thread.run_sync(owner.store.latest_run, case_id)):
        jobs.progress.restore(key, saved["state"].get("log") or [])  # The server was restarted
    if after > jobs.progress.last(key):
        after = 0  # The server was restarted, so the browser's number means nothing here

    def event(body: dict[str, Any]) -> str:
        number = body.pop("id", None)
        return (f"id: {number}\n" if number else "") + f"event: progress\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"

    async def stream(seen: int) -> AsyncIterator[str]:
        yield "retry: 10000\n\n"
        found = await to_thread.run_sync(jobs.progress.since, key, seen)
        if not found and not seen:  # After a restart, or before the first event
            counts, run = await to_thread.run_sync(owner.store.counts, case_id), await to_thread.run_sync(owner.store.latest_run, case_id)
            yield event({"time": datetime.now(UTC).isoformat(timespec="seconds"), "stage": case.stage, "agent": "system", "message": case.stage_reason or f"This case is at: {case.stage.replace('_', ' ')}",
                         "event": None, "round": (run["state"] if run else {}).get("round", 1), "counts": counts})
        quiet = 0
        while True:
            for item in found:
                seen = item["id"]
                yield event(dict(item))
            if await request.is_disconnected() or request.app.state.sessions.owner(session) is None:
                return  # The page was closed, or the person logged out
            running = jobs.is_running(owner, case_id)
            found = await to_thread.run_sync(jobs.progress.wait, key, seen, 1.0, limiter=_WAITING)
            if not found and not running:
                return  # Nothing more will come until the user acts. The browser reconnects by itself
            quiet = 0 if found else quiet + 1
            if quiet >= 15:
                quiet = 0
                yield ": still working\n\n"

    async def guarded() -> AsyncIterator[str]:
        try:
            async for part in stream(after):
                yield part
        except (NotFound, KeyDropped):
            return  # The case was deleted, or the session ended

    return StreamingResponse(guarded(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

