from __future__ import annotations

import threading
import time

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from ..data.accounts import UsernameTaken, WrongLogin
from ..settings import config, secrets
from .deps import COOKIE, CurrentOwner, session_token
from .errors import ApiError

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=120, pattern=r"^[\w.@+-]+$")
    password: SecretStr = Field(min_length=1, max_length=200)


class Register(Login):
    password: SecretStr = Field(min_length=10, max_length=200)


class User(BaseModel):
    username: str


class LoggedIn(User):
    token: str
    token_type: str = "bearer"


class Throttle:
    """Slows down password guessing: five wrong tries for one name lock it for a minute."""

    def __init__(self, tries: int = 5, seconds: int = 60):
        self._tries, self._seconds = tries, seconds
        self._failed: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, name: str) -> None:
        with self._lock:
            recent = [at for at in self._failed.get(name.casefold(), []) if at > time.monotonic() - self._seconds]
            self._failed[name.casefold()] = recent
            if len(recent) >= self._tries:
                raise ApiError(429, "Too many wrong tries. Wait a minute, then try again")

    def failed(self, name: str) -> None:
        with self._lock:
            self._failed.setdefault(name.casefold(), []).append(time.monotonic())


def _start(request: Request, response: Response, name: str, password: str) -> LoggedIn:
    unlocked = request.app.state.accounts.login(name, password)
    token = request.app.state.sessions.open(unlocked)
    owner = request.app.state.sessions.owner(token)
    request.app.state.jobs.resume_all(owner)  # Runs that a server restart interrupted
    response.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=secrets().cookie_secure, max_age=config()["limits"]["session_hours"] * 3600, path="/")
    return LoggedIn(username=unlocked.username, token=token)


@router.post("/register", status_code=201)
def register(body: Register, request: Request, response: Response) -> LoggedIn:
    try:
        request.app.state.accounts.register(body.username, body.password.get_secret_value())
    except UsernameTaken:
        raise ApiError(409, "That username is taken", "username_taken") from None
    return _start(request, response, body.username, body.password.get_secret_value())


@router.post("/login")
def login(body: Login, request: Request, response: Response) -> LoggedIn:
    throttle: Throttle = request.app.state.throttle
    throttle.check(body.username)
    try:
        return _start(request, response, body.username, body.password.get_secret_value())
    except WrongLogin as error:
        throttle.failed(body.username)
        raise ApiError(401, "The username or password is wrong", "wrong_login") from error


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    if token := session_token(request):
        request.app.state.sessions.close(token)
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(owner: CurrentOwner) -> User:
    return User(username=owner.username)
