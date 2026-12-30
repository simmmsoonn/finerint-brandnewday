from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from ..agents.deciding import final_decision, person_decides
from ..data.sessions import Owner
from ..data.store import NotFound
from ..rules.verdict import RANKED, SEVERITIES
from ..schemas import Review
from .cases import CaseView, view
from .deps import CurrentOwner
from .errors import ApiError
from .runs import saved_inputs

router = APIRouter(prefix="/api/cases/{case_id}/reviews", tags=["reviews"])


class NewReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_type: Literal["finding", "sentence", "verdict", "conflict", "claim", "action"]
    target_id: str = Field(max_length=80, description="The record's ID. For an action, its section and position, such as actions:0")
    action: Literal["accept", "edit", "reject", "override"]
    after: Any = None
    reason: str | None = Field(default=None, max_length=2000)


def _current(owner: Owner, case_id: str, body: NewReview) -> Any:
    """What the record says now. The server fills this in, so the audit record can't be wrong about it."""
    store = owner.store
    if body.target_type == "verdict":
        decision = final_decision(store, case_id)
        if decision is None:
            raise NotFound("verdict not found")
        return decision.final_draft_verdict
    if body.target_type == "sentence":
        found = next((sentence.text for section in store.report(case_id).sections for sentence in section.sentences if sentence.id == body.target_id), None)
    elif body.target_type == "action":
        found = _action(owner, case_id, body.target_id)
    else:
        records = {"finding": store.findings, "conflict": store.conflicts, "claim": store.claims}[body.target_type](case_id)
        record = next((record for record in records if record.id == body.target_id), None)
        found = None if record is None else {"finding": lambda: record.severity_after, "conflict": lambda: record.state, "claim": lambda: record.label}[body.target_type]()
    if found is None:
        raise NotFound("record not found")
    return found


def _action(owner: Owner, case_id: str, target: str) -> dict[str, Any] | None:
    key, _, index = target.partition(":")
    section = next((section for section in owner.store.report(case_id).sections if section.key == key), None)
    return section.actions[int(index)].model_dump() if section and index.isdigit() and int(index) < len(section.actions) else None


def _apply(owner: Owner, case_id: str, body: NewReview) -> None:
    """Edits and overrides change the draft. The earlier value stays in the audit record."""
    store, new = owner.store, body.after
    if body.target_type == "verdict":
        goal = store.get_case(case_id).goal
        if new not in RANKED[goal]:
            raise ApiError(422, f"Choose one of: {', '.join(RANKED[goal])}")
        person_decides(store, case_id, saved_inputs(owner, case_id), new, body.reason or "")
    elif body.target_type == "sentence":
        if not isinstance(new, str) or len(new.strip()) < 2:
            raise ApiError(422, "Give the new sentence")
        store.update_sentence(case_id, body.target_id, text=new.strip(), citation_result=None, citation_reason=f"Edited by {owner.username}. Not checked again")
    elif body.target_type == "finding":
        if new not in SEVERITIES:
            raise ApiError(422, f"Choose one of: {', '.join(SEVERITIES)}")
        store.set_finding_severity(case_id, body.target_id, new)
    elif body.target_type == "conflict":
        if new not in ("explained", "open"):
            raise ApiError(422, "Choose explained or open")
        store.update_conflict(case_id, body.target_id, state=new)
    elif body.target_type == "claim":
        store.update_claim(case_id, body.target_id, label=new, reason=body.reason)
    else:
        key, _, index = body.target_id.partition(":")
        report = store.report(case_id)
        actions = {section.key: [action.model_dump(mode="json") for action in section.actions] for section in report.sections}
        from ..schemas import Action
        actions[key][int(index)] = Action(**(new if isinstance(new, dict) else {})).model_dump(mode="json")
        store.update_actions(case_id, report.id, actions)


@router.post("", status_code=201)
def add_review(case_id: str, body: NewReview, owner: CurrentOwner) -> Review:
    case = owner.store.get_case(case_id)
    if case.stage != "awaiting_review":
        raise ApiError(409, "This report isn't open for review", "wrong_stage")
    if body.action == "override" and not (body.reason or "").strip():
        raise ApiError(422, "An override always needs a reason")
    if body.action in ("edit", "override") and body.after is None:
        raise ApiError(422, "Give the new value")
    before = _current(owner, case_id, body)
    if body.target_type == "verdict" and body.action == "edit":
        raise ApiError(422, "Use override to change the verdict, and give a reason")
    if body.action in ("edit", "override"):
        _apply(owner, case_id, body)
    return owner.store.add_review(case_id, target_type=body.target_type, target_id=body.target_id, action=body.action, before=before, after=body.after, reason=body.reason, reviewer=owner.username)


@router.get("")
def list_reviews(case_id: str, owner: CurrentOwner) -> list[Review]:
    """The audit record: every accept, edit, reject and override, with who and when."""
    owner.store.get_case(case_id)
    return owner.store.reviews(case_id)


@router.post("/finish")
def finish_review(case_id: str, owner: CurrentOwner) -> CaseView:
    """Marks the report as reviewed. Exports lose their draft mark only after this."""
    case, report = owner.store.get_case(case_id), owner.store.report(case_id)
    if case.stage != "awaiting_review" or report is None:
        raise ApiError(409, "This report isn't open for review", "wrong_stage")
    decision = final_decision(owner.store, case_id)
    rejected = [review for review in owner.store.reviews(case_id) if review.target_type == "verdict"]
    if rejected and rejected[-1].action == "reject":
        raise ApiError(409, "You rejected the verdict. Override it with your own before you finish", "verdict_rejected")
    owner.store.add_review(case_id, target_type="verdict", target_id=decision.id, action="accept", before=decision.final_draft_verdict, after=decision.final_draft_verdict, reason="Review finished", reviewer=owner.username)
    owner.store.set_report_state(case_id, report.id, "reviewed")
    owner.store.set_stage(case_id, "reviewed")
    return view(owner, owner.store.get_case(case_id))
