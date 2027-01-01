"""The report as an editable document. A person's copy is saved beside the agents' report, which never changes."""
from __future__ import annotations

import re
from datetime import datetime

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field

from ..data.sessions import Owner
from ..export.clean import LONGEST, clean
from ..export.designs import DesignName
from ..export.document import EDITED, ORIGINAL, Sheet, draw_sheets, rule_names
from ..export.record import Chart, Content, content_of
from .deps import CurrentOwner
from .errors import ApiError
from .reports import ReportView, as_file, read_version

router = APIRouter(prefix="/api/cases/{case_id}/report/document", tags=["editor"])
_ALL_SHEETS = 1_000_000  # Characters in one person's copy
_LONG_NOTE = re.compile(r"<p>We prepared this report on [^<]* as an independent student project,[^<]*</p>")  # Reports had it until 1 January 2027, so older copies still hold it


class ReportDocument(BaseModel):
    report_id: str
    version: int
    company: str
    kind: str  # Such as "Pre-lending due diligence"
    verdict: str  # The headline
    date: str  # Such as "30 December 2026"
    edited: bool  # True: the sheets are the person's copy
    updated_at: datetime | None
    footnote: str  # Says who wrote it and whether edits were checked
    sheets: list[Sheet]  # The first one is the cover
    charts: list[Chart]  # A sheet only names its charts: <div class="chart" data-chart="results">. Draw them from here


class ReportEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report_id: str  # Refused if a newer report exists
    sheets: list[Sheet] = Field(min_length=1, max_length=40)


def _finished(owner: Owner, case_id: str, version: int | None = None) -> ReportView:
    data = read_version(owner, case_id, version)
    if data.report is None or data.verdict is None or data.case.stage != "finished":
        raise ApiError(409, "The report isn't finished yet", "report_not_ready")
    return data


def _document(owner: Owner, data: ReportView, original: bool = False, content: Content | None = None) -> ReportDocument:
    saved, content = None if original else owner.store.report_edit(data.case.id, data.report.id), content or content_of(owner.store, data)
    return ReportDocument(report_id=data.report.id, version=data.report.version, company=content.title, kind=content.type, verdict=data.verdict.headline, date=content.date, edited=saved is not None, updated_at=saved["updated_at"] if saved else None,
                          footnote=EDITED if saved else ORIGINAL, sheets=[{**sheet, "html": _LONG_NOTE.sub("", sheet["html"])} for sheet in saved["sheets"]] if saved else draw_sheets(content, rule_names(data.ratios)), charts=content.charts)


@router.get("")
def get_document(case_id: str, owner: CurrentOwner, original: bool = False, version: int | None = None) -> ReportDocument:
    """The person's copy if there is one. original=true gives the agents' report. version: an older report. Only the newest can be edited."""
    return _document(owner, _finished(owner, case_id, version), original)


@router.put("")
def save_document(case_id: str, body: ReportEdit, owner: CurrentOwner) -> ReportDocument:
    """Saves the person's copy. The agents' report stays as it is, and the outline keeps its titles."""
    data = _finished(owner, case_id)
    if body.report_id != data.report.id:
        raise ApiError(409, "There is a newer version of this report. Load it before you edit", "report_changed")
    if sum(len(sheet.html) for sheet in body.sheets) > _ALL_SHEETS:
        raise ApiError(413, "The report is too long to save. Make it shorter")
    titles = {sheet.id: sheet.title for sheet in _document(owner, data).sheets}  # Of the person's copy if there is one: it can be from before the report got more sections
    if [sheet.id for sheet in body.sheets] != list(titles):
        raise ApiError(422, "The pages don't match this report. Load it again before you edit", "wrong_sheets")
    cleaned = {sheet.id: clean(sheet.html) for sheet in body.sheets}
    if any(len(html) > LONGEST for html in cleaned.values()):
        raise ApiError(413, "One page of the report is too long to save. Make it shorter")
    owner.store.save_report_edit(case_id, data.report.id, {"sheets": [Sheet(id=name, title=titles[name], html=html).model_dump() for name, html in cleaned.items()]})
    return _document(owner, data)


@router.delete("")
def restore_original(case_id: str, owner: CurrentOwner) -> ReportDocument:
    """Deletes the person's copy and gives the agents' report back."""
    data = _finished(owner, case_id)
    owner.store.delete_report_edit(case_id, data.report.id)
    return _document(owner, data)


def _file(case_id: str, owner: Owner, format: str, design: DesignName, version: int | None) -> Response:
    data = _finished(owner, case_id, version)
    content = content_of(owner.store, data)
    made = _document(owner, data, content=content)
    return as_file(format, data, content, made.sheets, made.footnote, design)


@router.get("/pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def document_pdf(case_id: str, owner: CurrentOwner, design: DesignName = "house", version: int | None = None) -> Response:
    """The person's copy as a PDF if there is one, otherwise the agents' report. design: how it looks. The words are the same in each."""
    return _file(case_id, owner, "pdf", design, version)


@router.get("/docx", response_class=Response, responses={200: {"content": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document": {}}}})
def document_docx(case_id: str, owner: CurrentOwner, design: DesignName = "house", version: int | None = None) -> Response:
    """The same as a Word file."""
    return _file(case_id, owner, "docx", design, version)
