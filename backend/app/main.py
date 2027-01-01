"""Starts the server: uvicorn app.main:app --port 8000"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .agents.context import Services
from .agents.jobs import Jobs
from .api import auth, cases, chat, companies, documents, editor, market, reports, runs
from .api.errors import add_error_handlers
from .data.accounts import AccountStore
from .data.google import GoogleUser, Nonces, verify_google
from .data.mail import ResetCodes, send_reset
from .data.sessions import SessionStore
from .observe import langfuse_sink
from .settings import Secrets, config, secrets
from .tools.board import Board


def create_app(keys: Secrets | None = None, services: Services | None = None, verify: Callable[[str, str], GoogleUser] = verify_google, send: Callable[[Secrets, str, str], None] = send_reset) -> FastAPI:
    keys = keys or secrets()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        langfuse_sink.client()  # Says in the server's log once if Langfuse isn't used
        yield
        app.state.jobs.close()
        app.state.sessions.close_all()
        langfuse_sink.shutdown()  # The last spans are sent before the server ends

    app = FastAPI(title="Goal-Based Due Diligence Agent", version="1.0.0", lifespan=lifespan)
    app.state.accounts = AccountStore(keys.data_dir, keys.master_key)
    app.state.sessions = SessionStore(keys.master_key, config()["limits"]["session_hours"])
    app.state.keys, app.state.nonces, app.state.verify_google = keys, Nonces(), verify
    app.state.throttle, app.state.resets, app.state.send_reset = auth.Throttle(), ResetCodes(), send
    app.state.jobs = Jobs(app.state.sessions, services)
    app.state.board = Board(app.state.jobs.services.market, keys.data_dir)
    app.add_middleware(CORSMiddleware, allow_origins=[keys.frontend_origin], allow_credentials=True, allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Disposition"])
    add_error_handlers(app)
    app.include_router(editor.looks)
    app.include_router(market.router)
    for part in (auth, companies, cases, documents, runs, reports, editor, chat):
        app.include_router(part.router)
    app.include_router(auth.page)

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def __getattr__(name: str):
    # Built on first use, so importing this module in a test never needs real secrets.
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
