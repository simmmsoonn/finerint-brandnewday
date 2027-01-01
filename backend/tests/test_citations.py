"""Short, clickable sources: the same for PDFs, filings, web pages, SEC figures and uploads, in the PDF, the Word file and the API."""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date
from types import SimpleNamespace

import pytest

from app.api.reports import collect
from app.data.store import now
from app.export.citations import Citer, short_company, source_labels, source_link
from app.export.document import draw_sheets
from app.export.record import build_content
from app.export.sheets_docx import make_sheets_docx
from app.export.sheets_pdf import make_sheets_pdf
from app.schemas import Document

from .builders import fact
from .conftest import make_case

ICBC = "INDUSTRIAL AND COMMERCIAL BANK OF CHINA LIMITED"
REPORT = "https://v.icbc.com.cn/2025AnnualReport.pdf"


def source(name, kind, document_type, url=None, tier="A", published=date(2026, 3, 27), title=ICBC, pages=300, **rest) -> Document:
    return Document(id=name, title=title, kind=kind, document_type=document_type, url=url, tier=tier, published_on=published, retrieved_at=now(), fingerprint="x", page_count=pages, **rest)


@pytest.mark.parametrize("name, seen, expected", [
    (ICBC, "ICBC reported a profit", "ICBC"), (ICBC, "", "Industrial and Commercial Bank of China"), ("GDS Holdings Limited", "", "GDS"), ("Hang Seng Bank Limited", "", "Hang Seng Bank"),
    ("The Hongkong and Shanghai Banking Corporation Limited", "HSBC", "The Hongkong and Shanghai Banking")])  # Initials are never made up
def test_company_names_are_short(name, seen, expected):
    assert short_company(name, seen) == expected


def test_every_kind_of_source_has_a_short_name():
    documents = [source("a", "filing", "annual_report", REPORT), source("b", "filing", "company_announcement", "https://v.icbc.com.cn/1.pdf", published=None), source("c", "filing", "company_announcement", "https://v.icbc.com.cn/2.pdf"),
                 source("d", "filing", "annual_report", "https://www.sec.gov/x.htm", title="GDS Holdings Limited: Form 20-F for the year to 2025-12-31"), source("e", "figures", "annual_report", "https://data.sec.gov/api/xbrl/companyfacts/CIK0001526125.json"),
                 source("f", "web_extract", "news", "https://www.reuters.com/a", published=date(2026, 9, 1)), source("g", "web_extract", "news", "https://www.reuters.com/b", published=date(2026, 9, 2)), source("h", "upload", "loan_application")]
    assert list(source_labels(documents, ICBC, "ICBC").values()) == ["ICBC annual report", "ICBC announcement #1", "ICBC announcement #2", "ICBC 20-F", "ICBC SEC figures", "reuters.com, 1 Sep 2026", "reuters.com, 2 Sep 2026", "Loan application"]


def test_a_link_opens_the_exact_place():
    assert source_link(source("a", "filing", "annual_report", REPORT), 77) == f"{REPORT}#page=77"
    web = source("b", "web_extract", "news", "https://www.reuters.com/a#top")
    assert source_link(web, 1, "Net profit rose 3.3% year-on-year | 173 | 168") == "https://www.reuters.com/a#:~:text=Net%20profit%20rose%203.3%25%20year%2Don%2Dyear"
    assert source_link(source("c", "figures", "annual_report", "https://data.sec.gov/api/xbrl/companyfacts/CIK0001526125.json"), 1) == "https://www.sec.gov/edgar/browse/?CIK=1526125"
    assert source_link(source("d", "upload", "loan_application"), 3) is None
    assert source_link(source("e", "web_extract", "news", "javascript:alert(1)")) is None  # Only real web addresses become links


def test_pages_of_one_source_are_grouped():
    case = make_case(name=ICBC)
    facts = [fact("revenue", "1", case=case, page=name, id=name) for name in ("p164", "p77", "p77", "web")]
    citer = Citer("case_1", ICBC, [source("a", "filing", "annual_report", REPORT), source("w", "web_extract", "news", "https://www.reuters.com/a", tier="C", pages=1)], {"p77": ("a", 77), "p164": ("a", 164), "web": ("w", 1)}, facts)
    one, two = citer.cite(facts)
    assert (one.text, two.text) == ("Industrial and Commercial Bank of China annual report, p. 77, p. 164 (Tier A)", "reuters.com (Tier C)")
    assert [page.href for page in one.pages] == [f"{REPORT}#page=77", f"{REPORT}#page=164"]
    assert one.pages[0].detail == f"{ICBC}, page 77. Tier A, published 27 Mar 2026. Uploaded file" and one.pages[0].page_url == "/api/cases/case_1/pages/p77?fact_id=p77"


def test_the_report_uses_short_links_everywhere(store):
    from pypdf import PdfReader

    from .scripted import ScriptedModels
    from .test_m3_workflow import whole_run

    ctx = whole_run(store, ScriptedModels())
    data = collect(SimpleNamespace(store=store, user_id="u"), ctx.case_id)
    cited = [sentence for section in data.report.sections if section.key not in ("coverage", "sources") for sentence in section.sentences if sentence.fact_ids]
    assert cited and all(data.citations[sentence.id] for sentence in cited) and all(item.citation.text and item.citation.pages[0].href.startswith("https://www.sec.gov/") for item in data.facts)
    given = {"company": "GDS", "kind": "Report", "verdict": data.verdict.headline, "day": "1 January 2027", "footnote": "AI-generated"}
    html = {sheet.id: sheet.html for sheet in draw_sheets(build_content(data))}
    assert '<a href="#source-1">1, p.1</a>' in html["borrower"] + html["repayment"] and data.facts[0].document_title not in html["repayment"]  # Short in the text, in full in the list
    assert 'id="source-1"' in html["sources"] and 'href="https://www.sec.gov/' in html["sources"]

    # An upload has no public address, so its row in the list is plain words
    uploaded = data.facts[0].document_id
    data.sources = [document.model_copy(update={"url": None, "kind": "upload"}) if document.id == uploaded else document for document in data.sources]
    sheets = draw_sheets(build_content(data))
    row = next(row for row in re.findall(r"<tr id=.*?</tr>", next(sheet.html for sheet in sheets if sheet.id == "sources")) if "GDS" in row)
    assert "<a " not in row

    links = [found.get_object() for page in PdfReader(io.BytesIO(make_sheets_pdf(sheets, **given, review_status="Draft"))).pages for found in page.get("/Annots") or []]
    word = zipfile.ZipFile(io.BytesIO(make_sheets_docx(sheets, **given))).read("word/document.xml").decode()
    html = "".join(sheet.html for sheet in sheets)
    assert word.count("<w:hyperlink") == html.count("<a href") and len(links) >= html.count("<a href") and 'w:anchor="source_1"' in word and 'w:name="source_1"' in word
