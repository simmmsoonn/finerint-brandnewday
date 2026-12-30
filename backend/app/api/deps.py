"""The one place that decides who is asking. The owner comes only from the login session (PRD 7.7)."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from ..data.sessions import Owner
from .errors import ApiError

COOKIE = "finerint_session"


def session_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.cookies.get(COOKIE)


def current_owner(request: Request) -> Owner:
    owner = request.app.state.sessions.owner(session_token(request))
    if owner is None:
        raise ApiError(401, "Log in first")
    return owner


CurrentOwner = Annotated[Owner, Depends(current_owner)]
