"""Every error leaves the server as {"code": "...", "message": "..."} in plain words."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from ..data.encryption import DecryptionError, KeyDropped
from ..data.store import DuplicateDocument, NotFound, OldDatabase, Refused

log = logging.getLogger("finerint")
_CODES = {400: "bad_request", 401: "not_logged_in", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 409: "conflict", 413: "too_large", 415: "unsupported_file", 422: "invalid_input", 429: "too_many_requests"}


class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str | None = None):
        super().__init__(message)
        self.status, self.message, self.code = status, message, code or _CODES.get(status, "error")


def reply(status: int, message: str, code: str | None = None) -> JSONResponse:
    return JSONResponse({"code": code or _CODES.get(status, "error"), "message": message}, status_code=status)


def _plain(errors: list) -> str:
    """Names the field and the problem, without repeating what was sent."""
    parts = []
    for error in errors[:3]:
        place = ".".join(str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path"))
        parts.append(f"{place}: {error.get('msg', 'is invalid')}" if place else str(error.get("msg", "is invalid")))
    return "; ".join(parts) or "The request isn't valid"


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, error: ApiError):
        return reply(error.status, error.message, error.code)

    @app.exception_handler(HTTPException)
    async def _http(_: Request, error: HTTPException):
        return reply(error.status_code, str(error.detail))

    @app.exception_handler(RequestValidationError)
    async def _request(_: Request, error: RequestValidationError):
        return reply(422, _plain(error.errors()))

    @app.exception_handler(ValidationError)
    async def _validation(_: Request, error: ValidationError):
        return reply(422, _plain(error.errors()))

    @app.exception_handler(NotFound)
    async def _missing(_: Request, __: NotFound):
        return reply(404, "Not found")  # The same words whether it is missing or someone else's

    @app.exception_handler(Refused)
    async def _refused(_: Request, error: Refused):
        return reply(422, str(error), "refused")

    @app.exception_handler(OldDatabase)
    async def _old(_: Request, __: OldDatabase):
        return reply(409, "This account's cases were saved by an older version of the app and can't be opened. Nothing was changed. The README says what to do", "old_data")

    @app.exception_handler(DuplicateDocument)
    async def _duplicate(_: Request, __: DuplicateDocument):
        return reply(409, "This file is already in the case", "duplicate_document")

    @app.exception_handler(KeyDropped)
    async def _locked(_: Request, __: KeyDropped):
        return reply(401, "Your session has ended. Log in again")

    @app.exception_handler(DecryptionError)
    async def _damaged(_: Request, error: DecryptionError):
        log.error("stored data was refused: %s", error)  # Names the table and column, never the content
        return reply(500, "Stored data failed its integrity check, so it isn't shown", "data_changed")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, error: Exception):
        log.error("unexpected %s", type(error).__name__)  # The message could hold document text
        return reply(500, "Something went wrong on the server", "server_error")
