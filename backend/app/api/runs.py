from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated, Any, AsyncIterator

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from ..agents.crucial import ShareCount, refresh_without, share_count
from ..agents.graph import begin_run
from ..agents.updating import Details, can_update, fields_for, prepare, unfinished_update
from ..data.encryption import KeyDropped
from ..data.store import NotFound
from ..rules.verdict import VerdictInputs
from .cases import CaseView, check_loan, check_price, view
from .deps import CurrentOwner, session_token
from .errors import ApiError

_WAITING = CapacityLimiter(500)  # Threads of their own for open progress pages. The normal 40 answer every other request

router = APIRouter(prefix="/api/cases/{case_id}", tags=["runs"])


@router.post("/runs", status_code=202)
def start_run(case_id: str, owner: CurrentOwner, request: Request) -> CaseView:
    """Starts the intake step. After a run has ended, starts a new one on the same documents and facts."""
    from .reports import keep_version  # That file needs this one

    jobs, case = request.app.state.jobs, owner.store.get_case(case_id)
    if jobs.is_running(owner, case_id):
        raise ApiError(409, "This case is already running", "already_running")
    if case.stage == "awaiting_approval":
        raise ApiError(409, "This case is waiting for you to approve the company and the plan", "waiting_for_you")
    if case.stage in ("stopped", "failed", "finished"):
        approved = case.company.confirmed_by_user and bool(owner.store.questions(case_id))
        if case.stage == "finished":
            keep_version(owner, case_id)()
        owner.store.reset_for_new_run(case_id)
        refresh_without(owner.store, case_id)
        owner.store.set_stage(case_id, "researching" if approved else "intake")
    elif case.stage == "out_of_scope":
        raise ApiError(409, "This company is out of scope. Create a new case for another company", "out_of_scope")
    jobs.start(owner, case_id)
    return view(owner, owner.store.get_case(case_id))


class UpdateItem(BaseModel):
    gap_id: str
    item: str  # What is missing
    request: str  # What to ask for
    fields: list[str] = Field(description="The details that fill it, such as purpose. Empty: it needs words or a file")


class UpdateForm(BaseModel):
    """What a person can add to a finished report."""
    possible: bool  # False: there is no decision yet, so only a whole run helps
    unfinished: bool  # An update was stopped or failed. Sending nothing new goes on with it
    share_count: ShareCount | None = None  # For price x shares beside the price box
    details: Details  # As they are now
    items: list[UpdateItem]


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gap_id: str
    text: str = Field(min_length=1, max_length=500)


class Update(BaseModel):
    model_config = ConfigDict(extra="forbid")
    details: Details = Field(default_factory=Details)
    answers: list[Answer] = Field(default_factory=list, max_length=40)


@router.get("/update")
def update_form(case_id: str, owner: CurrentOwner) -> UpdateForm:
    """The missing points of a finished report, each with the details that would fill it."""
    case = owner.store.get_case(case_id)
    known = {name: getattr(case.intake, name) for name in Details.model_fields if name != "no_security"}
    return UpdateForm(possible=can_update(owner.store, case), unfinished=unfinished_update(owner.store, case_id) is not None, share_count=share_count(owner.store, case), details=Details(**known), items=[UpdateItem(gap_id=gap.id, item=gap.item, request=gap.request, fields=list(fields_for(case, gap))) for gap in owner.store.gaps(case_id)])


@router.post("/update", status_code=202)
def start_update(case_id: str, body: Update, owner: CurrentOwner, request: Request) -> CaseView:
    """Works the report out again with what was missing, in a few minutes. No web research: the stored facts are kept, and only files added since the last run are read."""
    from .reports import keep_version  # That file needs this one

    jobs, case, store = request.app.state.jobs, owner.store.get_case(case_id), owner.store
    if jobs.is_running(owner, case_id):
        raise ApiError(409, "This case is already running", "already_running")
    if not can_update(store, case):
        raise ApiError(409, "This case has no decision yet. Run the research again instead", "no_decision")
    check_price(body.details.share_price or (case.intake.share_price if body.details.share_price_date else None), body.details.share_price_date, case.as_of_date)
    check_loan(body.details.amount, body.details.interest_rate)
    keep = keep_version(owner, case_id)  # Read first: the next line already changes the case
    if (told := prepare(store, case, body.details, [answer.model_dump() for answer in body.answers])) is None:
        raise ApiError(422, "Fill in at least one point, or add a file", "nothing_new")
    keep()
    begin_run(store, store.get_case(case_id), {"update": told})
    store.set_stage(case_id, "researching")
    jobs.start(owner, case_id)
    return view(owner, store.get_case(case_id))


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

