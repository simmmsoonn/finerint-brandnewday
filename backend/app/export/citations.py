"""Short, clickable citations for every kind of source. The PDF, the Word file and the web app all get theirs from here.

"[ICBC annual report, p. 77 (Tier A)]" opens page 77 of the file. The full name, page, tier and date stay in `detail`, for a tooltip.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date
from typing import Iterable
from urllib.parse import quote, urlsplit

from pydantic import BaseModel

from ..schemas import Document, Fact

_SUFFIX = re.compile(r"[\s,]+(limited|ltd|inc|incorporated|corp|corporation|company|co|holdings?|group|plc|n\.?v|s\.?a|adr|ads)\.?$", re.I)
_SMALL = {"and", "of", "the", "for", "&"}
_KINDS = {"annual_report": "annual report", "audited_accounts": "audited accounts", "results_announcement": "results", "interim_results": "interim results", "company_announcement": "announcement", "prospectus": "prospectus", "loan_agreement": "loan agreement"}
_OWN = {*_KINDS}


class PageLink(BaseModel):
    text: str  # "p. 77", or empty for a web page
    detail: str  # Everything the short text leaves out
    href: str | None  # The page or passage at the source itself. None for an uploaded file
    page_url: str  # The stored page with the quote marked, for the viewer in the web app
    page_id: str
    fact_id: str


class Citation(BaseModel):
    """One source, with every page of it that a sentence uses."""
    label: str
    tier: str
    document_id: str
    text: str  # "ICBC annual report, p. 77, p. 164 (Tier A)"
    pages: list[PageLink]


def short_company(name: str, seen_in: str = "") -> str:
    """"GDS" from "GDS Holdings Limited". Initials such as ICBC only if the evidence uses them, so none are made up."""
    plain = name.strip()
    while (cut := _SUFFIX.sub("", plain)) != plain and cut:
        plain = cut
    words = plain.split()
    main = [word for word in words if word.casefold() not in _SMALL]
    initials = "".join(word[0] for word in main if word[0].isalpha()).upper()
    if len(main) >= 3 and re.search(rf"\b{re.escape(initials)}\b", seen_in):
        return initials
    if plain.isupper():
        words = [word if len(word) <= 3 and word.casefold() not in _SMALL else word.casefold() if word.casefold() in _SMALL else word.capitalize() for word in words]
    kept = words[:6]
    while len(kept) > 1 and kept[-1].casefold() in _SMALL:
        kept.pop()
    return " ".join(kept)


def _day(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def _host(document: Document) -> str:
    return (urlsplit(document.url or "").hostname or "").removeprefix("www.") or document.publisher or "Web page"


def _plain_label(document: Document, company: str) -> str:
    if document.kind == "upload":
        return document.document_type.replace("_", " ").capitalize()
    if document.kind == "figures":
        return f"{company} SEC figures"
    if form := re.search(r"\bForm (\S+)", document.title):
        return f"{company} {form.group(1).rstrip(',')}"
    if document.kind == "filing" and document.document_type in _OWN:
        return f"{company} {_KINDS[document.document_type]}"
    return _host(document)


def source_labels(documents: Iterable[Document], company_name: str, seen_in: str = "") -> dict[str, str]:
    """A short name for each source. Two that would have the same one get their date, or a number."""
    documents = list(documents)
    company = short_company(company_name, seen_in)
    plain = {document.id: _plain_label(document, company) for document in documents}
    dates = {name: [document.published_on for document in documents if plain[document.id] == name] for name in plain.values()}
    count, labels = Counter(), {}
    for document in documents:
        name = plain[document.id]
        count[name] += 1
        alone, apart = len(dates[name]) == 1, None not in dates[name] and len(set(dates[name])) == len(dates[name])
        labels[document.id] = name if alone else f"{name}, {_day(document.published_on)}" if apart else f"{name} #{count[name]}"
    return labels


def _fragment(words: str) -> str:
    """Makes a browser jump to the passage on a web page. Table bars aren't on the real page, so one clean run of words is used."""
    runs = [run.strip() for run in re.split(r"[|\n]", words)]
    run = max((run for run in runs if re.search(r"[^\W\d_]{2}", run)), key=len, default="")
    chosen = run[:24] if re.search(r"[\u3400-\u9fff]", run) else " ".join(run.split()[:8])
    return f"#:~:text={quote(chosen, safe='').replace('-', '%2D')}" if len(chosen) >= 4 else ""


def source_link(document: Document, page: int | None = None, words: str = "") -> str | None:
    """The source itself, at the page or passage. None for an uploaded file, which has no public address."""
    if not document.url or urlsplit(document.url).scheme not in ("http", "https"):
        return None
    if document.kind == "figures" and (cik := re.search(r"CIK0*(\d+)", document.url)):
        return f"https://www.sec.gov/edgar/browse/?CIK={cik.group(1)}"  # The data file itself isn't readable by a person
    address = document.url.split("#")[0]
    if page and urlsplit(address).path.lower().endswith(".pdf"):
        return f"{address}#page={page}"
    return address + _fragment(words)


class Citer:
    """Knows a report's sources, and makes the citations for its facts."""

    def __init__(self, case_id: str, company: str, documents: Iterable[Document], page_of: dict[str, tuple[str, int]], facts: Iterable[Fact]):
        facts = list(facts)
        self._case_id, self._page_of = case_id, page_of
        used = {page_of[fact.page_id][0] for fact in facts if fact.page_id in page_of}
        self.documents = {document.id: document for document in documents if document.id in used}
        self.labels = source_labels(self.documents.values(), company, " ".join([*(document.title for document in self.documents.values()), *(f"{fact.quote} {fact.text_value or ''}" for fact in facts)]))

    def _link(self, fact: Fact) -> PageLink:
        document_id, number = self._page_of[fact.page_id]
        document = self.documents[document_id]
        whole = document.kind in ("web_extract", "figures") and document.page_count <= 1  # One stored extract has no page of its own
        dated = f"published {_day(document.published_on)}" if document.published_on else "no publication date"
        detail = f"{document.title}{'' if whole else f', page {number}'}. Tier {document.tier}, {dated}. {document.publisher or 'Uploaded file'}"
        return PageLink(text="" if whole else f"p. {number}", detail=detail, href=source_link(document, number, fact.quote), page_url=f"/api/cases/{self._case_id}/pages/{fact.page_id}?fact_id={fact.id}", page_id=fact.page_id, fact_id=fact.id)

    def cite(self, facts: Iterable[Fact]) -> list[Citation]:
        """One citation for each source, with each of its pages once."""
        groups: dict[str, dict[str, PageLink]] = {}
        for fact in facts:
            if fact.page_id in self._page_of and self._page_of[fact.page_id][0] in self.documents:
                groups.setdefault(self._page_of[fact.page_id][0], {}).setdefault(fact.page_id, self._link(fact))
        made = []
        for document_id, pages in groups.items():
            links = sorted(pages.values(), key=lambda link: self._page_of[link.page_id][1])
            tier = self.documents[document_id].tier
            made.append(Citation(label=self.labels[document_id], tier=tier, document_id=document_id, pages=links, text=", ".join([self.labels[document_id], *(link.text for link in links if link.text)]) + f" (Tier {tier})"))
        return made
