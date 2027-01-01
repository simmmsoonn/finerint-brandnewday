from __future__ import annotations

import threading
import base64
from datetime import date
from typing import Annotated, Any

from anyio import to_thread
from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.formparsers import MultiPartException, MultiPartParser

from ..agents.context import Context
from ..agents.crucial import type_problem
from ..agents.models import ModelFailed
from ..data.quotes import find_quote
from ..data.reader import Unreadable, Unsupported, read_file
from ..data.sessions import Owner
from ..data.store import new_id
from ..observe.trace import QUIET, open_trace
from ..rules.sources import TIERS, origin_of, tier_for
from ..schemas import Document, Page
from ..settings import config
from .deps import CurrentOwner
from .errors import ApiError

router = APIRouter(prefix="/api/cases/{case_id}", tags=["documents"])
_LIMIT = config()["limits"]["upload_mb"] * 1024 * 1024
_SPARE = 64 * 1024  # Room for the other form fields


class InMemoryParser(MultiPartParser):
    """The standard parser writes files above 1 MB to an unencrypted temporary file. This one keeps them in memory."""
    spool_max_size = _LIMIT + _SPARE + 1


class UploadDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_type: str = Field(description="Such as audited_accounts, loan_application or pitch_deck. Code uses it to set the tier")
    published_on: date | None = None
    title: str | None = Field(default=None, max_length=300)
    publisher: str | None = Field(default=None, max_length=200)
    signed_and_complete: bool = False
    from_bank: bool = False
    agrees_with_statements: bool = False


class UploadedDocument(Document):
    looks_like: str | None = Field(default=None, description="Another document type that its first pages show. Ask the person which one is right")


class DocumentEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_type: str


_FORM = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {"type": "object", "required": ["file", "document_type"], "properties": {
    "file": {"type": "string", "format": "binary", "description": "PDF, DOCX, XLSX or PPTX, up to 50 MB"}, "document_type": {"type": "string", "enum": sorted(TIERS)}, "published_on": {"type": "string", "format": "date"},
    "title": {"type": "string"}, "publisher": {"type": "string"}, "signed_and_complete": {"type": "boolean"}, "from_bank": {"type": "boolean"}, "agrees_with_statements": {"type": "boolean"}}}}}}}


async def _limited(request: Request):
    size = 0
    async for part in request.stream():
        size += len(part)
        if size > _LIMIT + _SPARE:
            raise ApiError(413, f"This file is larger than {config()['limits']['upload_mb']} MB")
        yield part


async def _read_form(request: Request) -> tuple[bytes, str, dict[str, Any]]:
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise ApiError(415, "Send the file as multipart/form-data")
    try:
        form = await InMemoryParser(request.headers, _limited(request), max_files=1, max_fields=10).parse()
    except MultiPartException as error:
        raise ApiError(400, "The upload couldn't be read. Try again") from error
    try:
        upload = form.get("file")
        if upload is None or isinstance(upload, str):
            raise ApiError(422, "Choose a file to upload")
        content = await upload.read()
        return content, upload.filename or "Uploaded file", {name: value for name, value in form.items() if name != "file" and value != ""}
    finally:
        await form.close()


@router.post("/documents", status_code=201, openapi_extra=_FORM)
async def upload_document(case_id: str, owner: CurrentOwner, request: Request) -> UploadedDocument:
    await to_thread.run_sync(owner.store.get_case, case_id)
    content, name, fields = await _read_form(request)
    details = UploadDetails(**fields)
    if details.document_type not in TIERS:
        raise ApiError(422, f"Choose one of these document types: {', '.join(sorted(TIERS))}")
    if len(content) > _LIMIT:
        raise ApiError(413, f"This file is larger than {config()['limits']['upload_mb']} MB")
    return await to_thread.run_sync(_import, request.app.state.jobs, owner, case_id, content, name, details)


def _import(jobs: Any, owner: Owner, case_id: str, content: bytes, name: str, details: UploadDetails) -> UploadedDocument:
    case = owner.store.get_case(case_id)
    owner.store.check_date(case, details.published_on)
    ctx = Context(owner.store, case_id, services=jobs.services, progress=jobs.progress, owner_id=owner.user_id)

    scanned = threading.Lock()

    def transcribe(image: bytes) -> str:
        with scanned:  # A file of its own, only if a page really has to be read by a model
            if ctx.trace is QUIET:
                ctx.trace = open_trace(ctx, kind="upload", run_id=new_id("upload"))
                ctx.trace.run_start(models={"vision": config()["models"]["vision"]})
        try:
            return jobs.services.models.transcribe(ctx, image)
        except ModelFailed:
            return ""  # The page keeps its picture, and the list shows that its words are missing

    pages, problem = [], None
    try:
        result = read_file(content, transcribe)
        pages, problem = [page.as_row() for page in result.pages], result.problem
    except Unsupported as error:
        raise ApiError(415, str(error)) from error
    except Unreadable as error:
        problem = str(error)
    finally:
        ctx.trace.run_end("completed")
    tier = tier_for(details.document_type, case.borrower_type, signed_and_complete=details.signed_and_complete, from_bank=details.from_bank, agrees_with_statements=details.agrees_with_statements)
    document = owner.store.add_document(case_id, title=details.title or name, kind="upload", document_type=details.document_type, tier=tier, content=content, pages=pages, published_on=details.published_on, publisher=details.publisher,
                                    file_name=name, problem=problem, origin=origin_of(details.document_type, details.publisher, None))
    return UploadedDocument(**document.model_dump(), looks_like=type_problem(details.document_type, [page["text"] for page in pages]))


@router.get("/documents")
def list_documents(case_id: str, owner: CurrentOwner) -> list[Document]:
    owner.store.get_case(case_id)
    return owner.store.documents(case_id)


@router.patch("/documents/{document_id}")
def change_document(case_id: str, document_id: str, body: DocumentEdit, owner: CurrentOwner, request: Request) -> Document:
    """Corrects what kind of file it is, before the research starts. Code then works out again how far it is trusted."""
    case, document = owner.store.get_case(case_id), owner.store.document(case_id, document_id)
    if body.document_type not in TIERS:
        raise ApiError(422, f"Choose one of these document types: {', '.join(sorted(TIERS))}")
    if request.app.state.jobs.is_running(owner, case_id) or case.stage not in ("intake", "awaiting_approval"):
        raise ApiError(409, "A file's type can only be changed before the research starts", "wrong_stage")
    if document.kind != "upload":
        raise ApiError(409, "Only your own files can be changed", "not_an_upload")
    return owner.store.set_document_type(case_id, document_id, body.document_type, tier_for(body.document_type, case.borrower_type), origin_of(body.document_type, document.publisher, None))


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(case_id: str, document_id: str, owner: CurrentOwner, request: Request) -> None:
    """Takes an uploaded file out of the case before research starts. A search index is built again for every run, so none keeps its pages."""
    case, document = owner.store.get_case(case_id), owner.store.document(case_id, document_id)
    if request.app.state.jobs.is_running(owner, case_id):
        raise ApiError(409, "Wait until the plan is ready, or stop the run first", "already_running")
    if case.stage not in ("intake", "awaiting_approval"):
        raise ApiError(409, "Files can only be removed before the research starts", "wrong_stage")
    if document.kind != "upload":
        raise ApiError(409, "Only your own files can be removed", "not_an_upload")
    owner.store.delete_document(case_id, document_id)


class PageView(BaseModel):
    page: Page
    document: Document
    image: str | None = Field(default=None, description="A data address, for scanned pages")
    quote: str | None = None
    quote_start: int | None = None
    quote_end: int | None = None
    page_count: int = 0
    previous_page_id: str | None = None
    next_page_id: str | None = None


@router.get("/documents/{document_id}/first-page")
def first_page(case_id: str, document_id: str, owner: CurrentOwner) -> PageView:
    """For opening a source from the list, without a fact."""
    owner.store.document(case_id, document_id)
    ids = owner.store.page_ids(case_id, document_id)
    if not ids:
        raise ApiError(404, "This source has no readable pages", "no_pages")
    return get_page(case_id, ids[0], owner)


@router.get("/pages/{page_id}")
def get_page(case_id: str, page_id: str, owner: CurrentOwner, fact_id: Annotated[str | None, Query(description="Finds this fact's quote on the page")] = None, quote: Annotated[str | None, Query(max_length=3000)] = None) -> PageView:
    page = owner.store.page(case_id, page_id)
    if fact_id:
        quote = next((fact.quote for fact in owner.store.facts(case_id) if fact.id == fact_id and fact.page_id == page_id), None)
    place = find_quote(page.text, quote) if quote else None
    image = owner.store.page_image(case_id, page_id)
    ids = owner.store.page_ids(case_id, page.document_id)
    place_in_file = ids.index(page_id)
    return PageView(page=page, document=owner.store.document(case_id, page.document_id), page_count=len(ids), previous_page_id=ids[place_in_file - 1] if place_in_file else None, next_page_id=ids[place_in_file + 1] if place_in_file + 1 < len(ids) else None, image="data:image/png;base64," + base64.b64encode(image).decode() if image else None, quote=quote,
                    quote_start=place[0] if place else None, quote_end=place[1] if place else None)
