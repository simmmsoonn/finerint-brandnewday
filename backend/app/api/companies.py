"""Finds a company in public records before a case is made, so the user can confirm it on the New case screen."""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from ..agents.scope import hkex_code
from ..schemas import Company
from ..tools.companies import MOST, SAVED, Found, LookupResult, closest_first, confirm, fits, join, look_up, proof, scope_of, suggest
from ..tools.market import NoPrice
from .deps import CurrentOwner
from .errors import ApiError

router = APIRouter(prefix="/api/companies", tags=["companies"])
KEEP_SECONDS, KEEP_MOST = 600, 300
NOT_A_CODE = "That isn't a Hong Kong stock code. It has up to 5 digits, such as 9698"


class _WithoutSearch(logging.Filter):
    """The web server's log shows each address. What someone searched for is left out of it."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5 and re.search(r"/companies/(lookup|price|suggest|confirm)\?", str(record.args[2])):
            record.args = (*record.args[:2], str(record.args[2]).partition("?")[0], *record.args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(_WithoutSearch())


class CompanyMatch(BaseModel):
    company: Company  # Send this back as "company" in POST /cases
    proof: str = Field(description="Where it was found, in plain words. Such as: Listed in Hong Kong as 9698. Found in its SEC filing.")
    in_scope: bool | None = Field(description="Listed on HKEX or registered in Hong Kong. Null if the records don't show it")


class CompanyLookup(BaseModel):
    matches: list[CompanyMatch]  # Closest first, at most 5
    problem: str | None = None  # Set if a record service didn't answer, or a stock code couldn't be resolved, so an empty list doesn't mean "no such company"


class Lookups:
    """Answers from public records, kept in memory for 10 minutes. Nothing from anyone's saved cases is kept here."""

    def __init__(self) -> None:
        self._kept: dict[tuple[str, str], tuple[float, LookupResult]] = {}
        self._lock = threading.Lock()

    def get(self, services: Any, name: str | None, code: str | None) -> LookupResult:
        key, now = (" ".join((name or "").casefold().split()), code or ""), time.monotonic()
        with self._lock:
            kept = self._kept.get(key)
        if kept and kept[0] > now:
            return kept[1]
        result = look_up(services, name, code, date.today())
        if not result.problems:  # A failed service is asked again
            with self._lock:
                self._kept = {old: entry for old, entry in self._kept.items() if entry[0] > now}
                while len(self._kept) >= KEEP_MOST:
                    del self._kept[next(iter(self._kept))]
                self._kept[key] = (now + KEEP_SECONDS, result)
        return result


class SharePriceView(BaseModel):
    """The last price on or before a date, for the price boxes. The person can always change it."""
    available: bool  # False: show empty boxes, and `reason`
    price: str | None = None
    currency: str | None = None
    day: date | None = None
    source: str | None = None
    reason: str | None = None


@router.get("/price")
def share_price(owner: CurrentOwner, request: Request, stock_code: Annotated[str, Query(max_length=20)], as_of: Annotated[date | None, Query()] = None) -> SharePriceView:
    """From Yahoo Finance, or the backup service. Never an error: without an answer, the person types the price."""
    code, day = hkex_code(stock_code), min(as_of or date.today(), date.today())
    if not code:
        return SharePriceView(available=False, reason="Add the Hong Kong stock code first")
    try:
        quote = request.app.state.jobs.services.market.closing_price(code, day)
    except NoPrice as problem:
        return SharePriceView(available=False, reason=str(problem))
    return SharePriceView(available=True, price=quote.price, currency=quote.currency, day=quote.day, source=quote.source)


def _shown(found: list[Found]) -> list[CompanyMatch]:
    return [CompanyMatch(company=item.company.model_copy(update={"confirmed_by_user": False}), proof=proof(item), in_scope=scope_of(item)) for item in found]


def _saved(owner: Any, fitting: Any) -> list[Found]:
    """Companies that this user confirmed in an earlier case."""
    return [Found(company, [SAVED], listed_by=SAVED if company.listed_on_hkex else None) for company in owner.store.company_names() if company.confirmed_by_user and fitting(company)]


@router.get("/suggest")
def suggestions(owner: CurrentOwner, request: Request, name: Annotated[str, Query(max_length=300)]) -> CompanyLookup:
    """Listed companies for a name that is still being typed, in a few milliseconds. No outside service is asked. Send the chosen one's stock code to /confirm."""
    name = name.strip()
    if len(name) < 2:
        return CompanyLookup(matches=[])
    found = suggest(request.app.state.jobs.services, name)
    known = {item.company.stock_code for item in found}
    mine = [item for item in _saved(owner, lambda company: fits(name, company.legal_name)) if item.company.stock_code is None or hkex_code(item.company.stock_code) not in known]
    return CompanyLookup(matches=_shown([*found, *mine][:MOST]))


@router.get("/confirm")
def confirmation(owner: CurrentOwner, request: Request, stock_code: Annotated[str, Query(max_length=20)]) -> CompanyLookup:
    """The chosen company with its stock code from OpenFIGI, its official name and its other records. One match, or none with the reason."""
    code = hkex_code(stock_code)
    if not code:
        return CompanyLookup(matches=[], problem=NOT_A_CODE)
    result = confirm(request.app.state.jobs.services, code, date.today())
    if result.found:
        return CompanyLookup(matches=_shown(result.found), problem=". ".join(result.problems) or None)
    number = code.split(".")[0]
    return CompanyLookup(matches=[], problem=f"{'. '.join(result.problems)}. Try again in a moment" if result.problems else f"OpenFIGI says that no company is listed in Hong Kong as {number} any more")


@router.get("/lookup")
def lookup(owner: CurrentOwner, request: Request, name: Annotated[str | None, Query(max_length=300)] = None, stock_code: Annotated[str | None, Query(max_length=20)] = None) -> CompanyLookup:
    """Looks in GLEIF, SEC EDGAR, this user's confirmed companies and our own short list of large Hong Kong companies. Give a name, a stock code or both."""
    name, typed_code = (name or "").strip() or None, (stock_code or "").strip() or None
    if not name and not typed_code:
        raise ApiError(422, "Give a company name or a stock code")
    code = hkex_code(typed_code)
    if name and len(name) < 2:
        name = None
    if not name and not code:
        return CompanyLookup(matches=[], problem=NOT_A_CODE if typed_code else None)
    kept: Lookups = getattr(request.app.state, "company_lookups", None) or _start(request.app)
    result = kept.get(request.app.state.jobs.services, name, code)
    saved = _saved(owner, lambda company: (name and fits(name, company.legal_name)) or (code and hkex_code(company.stock_code) == code))
    # Public records first, so a company that is already in them keeps their proof.
    found = closest_first(join([*result.found, *saved]), name, code)
    problem = None
    if result.problems:
        problem = f"{'. '.join(result.problems)}. Try again in a moment"
    elif typed_code and not code:
        problem = NOT_A_CODE
    elif code and not any(item.company.stock_code == code for item in found):
        number = code.split(".")[0].lstrip("0")
        problem = f"None of the records we can read show which company has the stock code {number}. " + ("Check the code" if found else "Type the company's name instead")
    return CompanyLookup(matches=_shown(found), problem=problem)


def _start(app: Any) -> Lookups:
    app.state.company_lookups = Lookups()
    return app.state.company_lookups
