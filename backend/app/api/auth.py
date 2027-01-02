"""Two ways into one account: Google, or an email address and a password."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Request, Response
from fastapi.responses import HTMLResponse
from limits import parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr
from zxcvbn import zxcvbn

from ..data.accounts import EmailTaken, UnlockedOwner, WrongLogin
from ..data.google import NotGoogle
from ..data.net import ServiceError
from ..settings import config
from .deps import COOKIE, CurrentOwner, session_token
from .errors import ApiError

router = APIRouter(prefix="/api/auth", tags=["auth"])
page = APIRouter(include_in_schema=False)


def _writable(value: SecretStr) -> SecretStr:
    """Half of an emoji, such as a broken copy can leave, is text that can't be hashed. It is a wrong input and not a fault of the server."""
    try:
        value.get_secret_value().encode()
    except UnicodeEncodeError:
        raise ValueError("it has a character that can't be used") from None
    return value


Secret = Annotated[SecretStr, AfterValidator(_writable)]


class GoogleSetup(BaseModel):
    client_id: str
    nonce: str = Field(description="Use it once, within 10 minutes. Give it to Google's button")


class GoogleCredential(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: Secret = Field(min_length=1, max_length=8000, description="What Google's button gives back")


class Forgot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")


class Login(Forgot):
    password: Secret = Field(min_length=1, max_length=200)


class Register(Forgot):
    password: Secret = Field(max_length=200, description="10 characters or more")
    name: str | None = Field(default=None, max_length=120)


class NewPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Secret = Field(max_length=200, description="From the link in the email, after #code=")
    password: Secret = Field(max_length=200, description="10 characters or more")


class Message(BaseModel):
    message: str


class Throttle:
    """Slows down guessing, with the `limits` library. It counts for one address, and for one computer whatever addresses it tries. In memory only, and never logged."""

    def __init__(self) -> None:
        self._limiter = MovingWindowRateLimiter(MemoryStorage())
        self._rules = {name: {who: parse(text) for who, text in rules.items()} for name, rules in config()["sign_in_limits"].items()}

    def check(self, what: str, request: Request, email: str | None = None) -> None:
        """Counts this try before anything else happens, so many guesses at the same moment don't all get through."""
        computer = request.client.host if request.client else "unknown"
        for who, name in (("computer", computer), ("address", email and email.strip().casefold())):
            if name and (rule := self._rules[what].get(who)) and not self._limiter.hit(rule, what, who, name):
                raise ApiError(429, "Too many tries. Wait a few minutes, then try again")

    def forget(self, what: str, email: str) -> None:
        """After the right password."""
        self._limiter.clear(self._rules[what]["address"], what, "address", email.strip().casefold())


class User(BaseModel):
    name: str
    email: str


class LoggedIn(User):
    token: str
    token_type: str = "bearer"
    notice: str | None = None  # Show it once if there is one


def _client_id(request: Request) -> str:
    if not (client_id := request.app.state.keys.google_client_id):
        raise ApiError(503, "Google sign-in isn't set up. Add GOOGLE_CLIENT_ID to backend/.env", "google_not_set_up")
    return client_id


@router.get("/google")
def google_setup(request: Request) -> GoogleSetup:
    """What the Google button needs: the app's client ID and a one-time code."""
    return GoogleSetup(client_id=_client_id(request), nonce=request.app.state.nonces.new())


@router.post("/google")
def google_sign_in(body: GoogleCredential, request: Request, response: Response) -> LoggedIn:
    """Signs in with what Google's button gave back. The first time, this also makes the account."""
    state = request.app.state
    state.throttle.check("google", request)
    try:
        person = state.verify_google(body.credential.get_secret_value(), _client_id(request))
    except NotGoogle as error:
        raise ApiError(401, str(error), "google_refused") from None
    except ServiceError as error:
        raise ApiError(503, str(error), "google_unavailable") from None
    if not state.nonces.use(person.nonce):
        raise ApiError(401, "This Google sign-in was already used or is too old. Try again", "google_refused")
    _may_enter(request, person.email)
    unlocked = state.accounts.sign_in(person)
    if unlocked.password_removed:
        state.sessions.close_user(unlocked.user_id)
    notice = "Your old password for this address no longer works, because the address was never confirmed. Use Google, or set a new password with \"Forgot password?\"" if unlocked.password_removed else None
    return _start(request, response, unlocked, notice)


def _may_enter(request: Request, email: str) -> None:
    allowed = request.app.state.keys.allowed_emails
    if allowed and email.strip().casefold() not in allowed:
        raise ApiError(403, "This account isn't on the list of people who may use this app", "not_allowed")


def _start(request: Request, response: Response, unlocked: UnlockedOwner, notice: str | None = None) -> LoggedIn:
    state = request.app.state
    token = state.sessions.open(unlocked)
    state.jobs.resume_all(state.sessions.owner(token))  # Runs that a server restart interrupted
    response.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=state.keys.cookie_secure, max_age=config()["limits"]["session_hours"] * 3600, path="/")
    return LoggedIn(name=unlocked.name, email=unlocked.email, token=token, notice=notice)


def _strong(password: SecretStr, *about: str | None) -> str:
    """A new password: long enough, and not one that a guessing program tries early, such as "password123" or the person's own name. `about`: what others know of them."""
    text = password.get_secret_value()
    if len(text) < 10:
        raise ApiError(422, "Use a password with 10 characters or more", "password_too_short")
    known = [part for each in about if each for part in [each, *re.split(r"[\W_]+", each)] if len(part) > 2]
    if zxcvbn(text[:72], user_inputs=["fine print", "fineprint", *known])["score"] < 3:  # 0 to 4. Its authors advise against more than 72 characters, and that many are strong anyway
        raise ApiError(422, "This password is easy to guess. Use a few words that don't belong together", "password_too_weak")
    return text


@router.post("/register", status_code=201)
def register(body: Register, request: Request, response: Response) -> LoggedIn:
    """Makes an account with an email address and a password, and signs in."""
    state = request.app.state
    state.throttle.check("register", request)
    password = _strong(body.password, body.email, body.name)
    if state.keys.allowed_emails:  # Anyone can type a listed address, and only Google or an emailed link proves whose it is
        raise ApiError(403, "Only listed people may use this app. Sign in with Google first. After that you can set a password with \"Forgot password?\"", "google_first")
    try:
        unlocked = state.accounts.register(body.email, password, body.name)
    except EmailTaken:
        raise ApiError(409, "This email address already has an account. Sign in, or use Google", "email_taken") from None
    return _start(request, response, unlocked)


@router.post("/login")
def login(body: Login, request: Request, response: Response) -> LoggedIn:
    """Signs in with an email address and a password."""
    state = request.app.state
    state.throttle.check("login", request, body.email)
    try:
        unlocked = state.accounts.login(body.email, body.password.get_secret_value())
    except WrongLogin:
        raise ApiError(401, "The email address or password is wrong. If you made your account with Google, use the Google button", "wrong_login") from None
    state.throttle.forget("login", body.email)
    _may_enter(request, unlocked.email)
    return _start(request, response, unlocked)


@router.post("/forgot", status_code=202)
def forgot_password(body: Forgot, request: Request, later: BackgroundTasks) -> Message:
    """Emails a link for a new password. The answer is the same whether or not the address has an account."""
    state = request.app.state
    if not state.keys.smtp_host:
        raise ApiError(503, "Emails aren't set up on this server, so a password can't be reset yet. Use Google if you can", "email_not_set_up")
    state.throttle.check("forgot", request, body.email)
    if found := state.accounts.find_email(body.email):
        user_id, address = found
        later.add_task(state.send_reset, state.keys, address, f"{state.keys.frontend_origin}/reset-password#code={state.resets.new(user_id)}")
    return Message(message="If this address has an account, an email with a link is on its way")


@router.post("/reset")
def reset_password(body: NewPassword, request: Request, response: Response) -> LoggedIn:
    """Sets a new password with the code from the email, ends all other sessions, and signs in."""
    state = request.app.state
    state.throttle.check("reset", request)
    password = _strong(body.password)
    user_id = state.resets.use(body.code.get_secret_value())
    if user_id is None:
        raise ApiError(401, "This link was already used or is too old. Ask for a new one", "reset_refused")
    unlocked = state.accounts.set_password(user_id, password)
    state.sessions.close_user(user_id)
    _may_enter(request, unlocked.email)
    return _start(request, response, unlocked)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    if token := session_token(request):
        request.app.state.sessions.close(token)
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(owner: CurrentOwner) -> User:
    return User(name=owner.name, email=owner.email)


@page.get("/login", response_class=HTMLResponse)
@page.get("/reset-password", response_class=HTMLResponse)
def login_page() -> HTMLResponse:
    """A plain sign-in page, to try the server before the web app has one."""
    return HTMLResponse((Path(__file__).parent / "login.html").read_text(encoding="utf-8"), headers={"Referrer-Policy": "no-referrer-when-downgrade", "Cache-Control": "no-store"})
