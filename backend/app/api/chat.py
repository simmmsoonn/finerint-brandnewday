"""The chat about one case. Answers come only from what the case has stored (CHATBOT_RESPONSE_GUIDE.md)."""
from __future__ import annotations

import re
import threading
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from ..agents.chat import answer
from ..agents.context import Context, Stopped
from ..agents.models import ModelFailed
from ..data.store import now
from ..observe.trace import recorded
from ..settings import config
from .deps import CurrentOwner
from .errors import ApiError
from .reports import collect

router = APIRouter(prefix="/api/cases/{case_id}/chat", tags=["chat"])


class ChatSource(BaseModel):
    fact_id: str  # The part after "source:" in a link in the text
    label: str  # Such as "Annual report, p. 96"
    page_id: str


class ChatMessage(BaseModel):
    id: str
    created_at: datetime
    role: Literal["user", "assistant"]
    text: str  # Markdown for the assistant, as in section 3 of the guide. Plain text for the user
    sources: list[ChatSource] = Field(default_factory=list)


class ChatQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


class ChatTurn(BaseModel):
    question: ChatMessage
    answer: ChatMessage


_answering: set[tuple[str, str]] = set()  # One question at a time for each case
_lock = threading.Lock()


@router.get("")
def history(case_id: str, owner: CurrentOwner) -> list[ChatMessage]:
    owner.store.get_case(case_id)
    messages = [ChatMessage(**message) for message in owner.store.messages(case_id)]
    known = {fact.id for fact in owner.store.facts(case_id)} if any(message.sources for message in messages) else set()
    return [_without_lost_sources(message, known) for message in messages]


def _without_lost_sources(message: ChatMessage, known: set[str]) -> ChatMessage:
    """A deleted file takes its facts with it. The words of an old answer stay, but its links to that file don't."""
    if all(source.fact_id in known for source in message.sources):
        return message
    text = re.sub(r"\[([^\]]*)\]\(source:([^)]+)\)", lambda link: link.group(0) if link.group(2) in known else f"{link.group(1)} (deleted)", message.text)
    return message.model_copy(update={"text": text, "sources": [source for source in message.sources if source.fact_id in known]})


@router.post("", status_code=201)
def ask(case_id: str, body: ChatQuestion, owner: CurrentOwner, request: Request) -> ChatTurn:
    """Answers one question. The answer is checked before it is saved and sent, so it arrives whole."""
    store, jobs, sessions, key = owner.store, request.app.state.jobs, request.app.state.sessions, (owner.user_id, case_id)
    case, text = store.get_case(case_id), body.text.strip()
    if not text:
        raise ApiError(422, "Write a question first", "empty_question")
    if jobs.is_running(owner, case_id) or case.stage not in ("finished", "stopped", "failed"):
        raise ApiError(409, "You can ask questions when the research has ended", "still_running")
    if not store.counts(case_id)["facts"]:
        raise ApiError(409, "This case has no stored facts yet, so there is nothing to answer from. Run the research first", "no_evidence")
    with _lock:
        if key in _answering:
            raise ApiError(409, "Wait for the answer to your last question", "already_answering")
        _answering.add(key)
    asked_at, stop = now().isoformat(), threading.Event()
    timer = threading.Timer(config()["chat"]["seconds"], stop.set)
    timer.daemon = True
    sessions.hold(owner)  # A logout in another tab doesn't close the store halfway
    ctx = Context(store, case_id, stop, jobs.services, jobs.progress, owner.user_id)
    try:
        timer.start()
        with recorded(ctx, "chat"):
            found = answer(ctx, collect(owner, case_id), store.messages(case_id), text)
        # Both are saved only now, so a failure never leaves a question without an answer.
        question = store.add_message(case_id, {"role": "user", "text": text, "sources": [], "created_at": asked_at})
        reply = store.add_message(case_id, {"role": "assistant", "text": found.text, "sources": found.sources})
        return ChatTurn(question=ChatMessage(**question), answer=ChatMessage(**reply))
    except (ModelFailed, Stopped) as error:
        raise ApiError(503, "The answer didn't arrive. Your question wasn't saved, so please send it again", "chat_unavailable") from error
    finally:
        timer.cancel()
        ctx.close()
        with _lock:
            _answering.discard(key)
        sessions.release(owner)


@router.delete("", status_code=204)
def clear(case_id: str, owner: CurrentOwner) -> None:
    """Removes the whole conversation about this case. The case itself doesn't change."""
    owner.store.get_case(case_id)
    with _lock:
        if (owner.user_id, case_id) in _answering:
            raise ApiError(409, "Wait for the answer to your last question", "already_answering")
    owner.store.clear_messages(case_id)
