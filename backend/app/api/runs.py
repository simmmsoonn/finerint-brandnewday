from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated, Any, AsyncIterator

from anyio import to_thread
from fastapi import APIRouter, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..agents.deciding import person_decides
from ..data.encryption import KeyDropped
from ..data.store import NotFound
from ..rules.verdict import RANKED, VerdictInputs, label
from ..schemas import Intake
from .cases import CaseView, view
from .deps import CurrentOwner
from .errors import ApiError

router = APIRouter(prefix="/api/cases/{case_id}", tags=["runs"])


@router.post("/runs", status_code=202)
def start_run(case_id: str, owner: CurrentOwner, request: Request) -> CaseView:
    """Starts the intake step. After a run has ended, starts a new one on the same documents and facts."""
    jobs, case = request.app.state.jobs, owner.store.get_case(case_id)
    if jobs.is_running(owner, case_id):
        raise ApiError(409, "This case is already running", "already_running")
    if case.stage in ("awaiting_approval", "needs_person") or case.pending_question:
        raise ApiError(409, "This case is waiting for your answer, approval or decision", "waiting_for_you")
    if case.stage in ("stopped", "failed", "awaiting_review", "reviewed"):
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
        if case.stage in ("out_of_scope", "reviewed", "awaiting_review", "stopped", "failed"):
            raise ApiError(409, "This run has already ended", "not_running")
        owner.store.set_stage(case_id, "stopped", "You stopped this run. Everything found so far is kept.")
        if run := owner.store.latest_run(case_id):
            owner.store.save_run(run["id"], ended=True)
    return view(owner, owner.store.get_case(case_id))


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str | None = Field(default=None, max_length=2000, description="Leave out if you don't know")


@router.post("/answers", status_code=202)
def answer_question(case_id: str, body: Answer, owner: CurrentOwner, request: Request) -> CaseView:
    case = owner.store.get_case(case_id)
    asked = case.pending_question
    if not asked:
        raise ApiError(409, "No question is waiting for an answer", "no_question")
    intake, text, note = case.intake, (body.answer or "").strip(), None
    if text and asked.get("field") in Intake.model_fields:
        try:
            intake = Intake(**{**case.intake.model_dump(), asked["field"]: text})
        except ValidationError:
            note = f"Asked: {asked['question']} Answer: {text}"
    elif text:
        note = f"Asked: {asked['question']} Answer: {text}"
    else:
        note = f"Not known: {asked['question']}"
    owner.store.update_case(case_id, intake=intake, pending_question=None, assumptions=[*case.assumptions, *([note] if note else [])])
    if run := owner.store.latest_run(case_id):
        owner.store.save_run(run["id"], state={**run["state"], "answers": run["state"].get("answers", 0) + 1})
    request.app.state.jobs.start(owner, case_id)
    return view(owner, owner.store.get_case(case_id))


class PersonDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: str
    reason: str = Field(min_length=10, max_length=2000)


def saved_inputs(owner: Any, case_id: str) -> VerdictInputs:
    for run in reversed(owner.store.runs(case_id)):
        if "verdict_inputs" in run["state"]:
            return VerdictInputs(**run["state"]["verdict_inputs"])
    raise ApiError(409, "Nothing has been calculated for this case yet", "wrong_stage")


@router.post("/decide", status_code=202)
def decide(case_id: str, body: PersonDecision, owner: CurrentOwner, request: Request) -> CaseView:
    """A person settles a split or unclear result. The reason is kept in the audit record."""
    case = owner.store.get_case(case_id)
    if case.stage != "needs_person":
        raise ApiError(409, "This case isn't waiting for a decision", "wrong_stage")
    if body.verdict not in RANKED[case.goal]:
        raise ApiError(422, f"Choose one of: {', '.join(RANKED[case.goal])}")
    decision = person_decides(owner.store, case_id, saved_inputs(owner, case_id), body.verdict, body.reason)
    owner.store.add_review(case_id, target_type="verdict", target_id=decision.id, action="override", before=None, after=body.verdict, reason=body.reason, reviewer=owner.username)
    owner.store.set_stage(case_id, "writing")
    request.app.state.jobs.progress.add((owner.user_id, case_id), {"time": datetime.now(UTC).isoformat(timespec="seconds"), "stage": "writing", "agent": "person", "message": f"{owner.username} decided: {label(case.goal, body.verdict)}", "counts": owner.store.counts(case_id)})
    request.app.state.jobs.start(owner, case_id)
    return view(owner, owner.store.get_case(case_id))


@router.get("/progress", response_class=StreamingResponse, responses={200: {"content": {"text/event-stream": {}}, "description": "Events with time, stage, agent, message and counts"}})
async def progress(case_id: str, owner: CurrentOwner, request: Request, last_event_id: Annotated[str | None, Header()] = None) -> StreamingResponse:
    case = await to_thread.run_sync(owner.store.get_case, case_id)
    jobs, key = request.app.state.jobs, (owner.user_id, case_id)
    after = int(last_event_id) if (last_event_id or "").isdigit() else 0

    def event(body: dict[str, Any]) -> str:
        number = body.pop("id", None)
        return (f"id: {number}\n" if number else "") + f"event: progress\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"

    async def stream(seen: int) -> AsyncIterator[str]:
        yield "retry: 10000\n\n"
        found = await to_thread.run_sync(jobs.progress.since, key, seen)
        if not found and not seen:  # After a restart, or before the first event
            counts = await to_thread.run_sync(owner.store.counts, case_id)
            yield event({"time": datetime.now(UTC).isoformat(timespec="seconds"), "stage": case.stage, "agent": "system", "message": case.stage_reason or f"This case is at: {case.stage.replace('_', ' ')}", "counts": counts})
        quiet = 0
        while True:
            for item in found:
                seen = item["id"]
                yield event(dict(item))
            if await request.is_disconnected():
                return
            running = jobs.is_running(owner, case_id)
            found = await to_thread.run_sync(jobs.progress.wait, key, seen, 1.0)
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

