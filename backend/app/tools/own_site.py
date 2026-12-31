"""Finds a company's own website, and its newest reports there, by code.

Most Hong Kong companies don't file with the SEC, and the exchange's own site may not be read automatically. Their own website is then the only
place with audited figures. No model decides anything here, and nothing is taken from a site that doesn't name the company.
"""
from __future__ import annotations

import re
import time
from datetime import date
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urljoin, urlsplit

from ..data.net import Blocked, ServiceError, blocked_site
from ..rules.sources import home_of, on_site
from ..settings import config
from .services import SearchHit

if TYPE_CHECKING:
    from ..agents.context import Context

_NOISE = re.compile(r"\b(the|and|of|limited|ltd|holdings?|inc|incorporated|corp|corporation|company|co|group|plc|international)\b|[^\w\s]", re.I)
_SMALL = {"the", "and", "of", "limited", "ltd", "holdings", "holding", "inc", "company", "co", "plc"}
_ENDINGS = {"com", "hk", "cn", "net", "org", "co", "ltd", "mo", "sg", "tw", "uk"}


def site_score(host: str, name: str) -> float:
    """How well a site's name fits the company's: 1 if every distinctive word is in it, 0 if it isn't the company's site. mgmresorts.com is only half of "MGM China"."""
    core = "".join(re.sub(r"[^a-z0-9]", "", label) for label in home_of(host).split(".") if label not in _ENDINGS)
    words = _NOISE.sub(" ", name).casefold().split()
    if not core or not words:
        return 0
    found = [word for word in words if word in core or (len(word) > 5 and word[:4] in core)]
    if len(words[0]) >= 3 and words[0] in core:
        return len(found) / len(words)
    initials = "".join(word[0] for word in re.findall(r"[a-z]+", name.casefold()) if word not in _SMALL)
    return 0.8 if len(initials) >= 3 and core.startswith(initials) else 0


def find_website(ctx: "Context") -> str | None:
    """The company's own site, if a search finds one that carries its name, and a page of it that names the company or its stock code."""
    company = ctx.case.company
    if company.website or not (company.stock_code or company.legal_name):
        return company.website
    code = (company.stock_code or "").split(".")[0].lstrip("0")
    try:
        hits = ctx.services.search.search(f"{company.legal_name} investor relations annual report", news=False, as_of=ctx.case.as_of_date)
    except ServiceError:
        return None
    settings = config()
    others = [*settings["reliable_news"], *settings["social_sites"], *settings["official_hosts"], *settings["rating_agencies"]]
    ranked: dict[str, float] = {}
    unlike: list[str] = []  # Sites whose address doesn't look like the name, such as ttigroup.com for Techtronic Industries
    for hit in hits:
        host = (urlsplit(hit.url).hostname or "").lower()
        if not host or on_site(host, others) or blocked_site(hit.url):
            continue
        said = f"{hit.title} {hit.extract}"
        named = company.legal_name.casefold()[:14] in said.casefold() or bool(code and re.search(rf"(?<!\d)0*{code}(?!\d)", said))
        score = site_score(host, company.legal_name)
        if score < 0.5 and named and home_of(host) not in unlike:
            unlike.append(home_of(host))
        if score >= 0.5 and named:
            ranked[host] = max(ranked.get(host, 0), score + (0.1 if code and re.search(rf"(?<!\d)0*{code}\s*\.?\s*HK|(stock|share)\s+code\W+0*{code}(?!\d)", said, re.I) else 0))
    best = max(ranked, key=ranked.get, default=None)
    if best and ranked[best] >= 0.6:
        return f"www.{home_of(best)}" if best.split(".")[0] in ("static", "media", "cdn", "files", "doc", "download") else best
    return next((f"www.{home}" for home in unlike[:4] if _calls_itself(ctx, home, company.legal_name)), None)


def _calls_itself(ctx: "Context", home: str, name: str) -> bool:
    """Whether the title of a site's own front page is this company's name. The front page of a news or data site never is."""
    words = _NOISE.sub(" ", name).casefold().split()
    try:
        content = ctx.services.web.fetch(f"https://www.{home}/").content[:200000].decode("utf-8", "replace")
    except (Blocked, ServiceError):
        return False
    title = " ".join(re.findall(r"<title[^>]*>([^<]{2,200})|og:site_name[^>]*content=[\"']([^\"']{2,100})", content, re.I)[0]).casefold() if re.search(r"<title|og:site_name", content, re.I) else ""
    return bool(words) and all(re.search(rf"\b{re.escape(word)}\b", title) for word in words[:2])


_REPORTS = (
    ("annual", re.compile(r"annual[\s_-]*report|年[报報](?!告)|年度[报報]告|(?<![a-z])(20\d\d[\s_-]?ar|ar[\s_-]?20\d\d)(?![a-z])", re.I)),
    ("results", re.compile(r"(annual|final|full[\s_-]*year)[\s_-]*results|年度[业業][绩績]|全年[业業][绩績]", re.I)),
    ("interim", re.compile(r"interim[\s_-]*report|half[\s_-]*year(ly)?[\s_-]*report|中期[报報]告|半年度[报報]告|(?<![a-z])(ir[\s_-]?20\d\d|20\d\d[\s_-]?ir)(?![a-z])", re.I)),
    ("quarter", re.compile(r"(third|3rd)[\s_-]*quarter|第三季度|三季[报報度]|pillar\s*3", re.I)),
)
_NOT_ONE = re.compile(r"sustainab|environment|\besg\b|governance|可持[续續]|环境|環境|notice|proxy|circular|summary|presentation|webcast|script|form\b|letter|media|press|transcript|highlights|conference", re.I)
_LEADS = re.compile(r"investor|financial|report|result|announce|filing|投[资資]者|[财財]務|财务|[报報]告|公告|业绩|業績", re.I)


def label_of(words: str, address: str, as_of: date) -> tuple[str, int] | None:
    """(kind, year) of a link to a report, from its words and its file name. None if it isn't one."""
    name = unquote(address.rsplit("/", 1)[-1]).replace("+", " ")
    said = f"{words} {name}"
    if _NOT_ONE.search(said):
        return None
    kind = next((kind for kind, pattern in _REPORTS if pattern.search(said)), None)
    of = lambda text: [int(year) for year in re.findall(r"(?<!\d)(20\d\d)(?!\d)", text) if int(year) <= as_of.year]  # noqa: E731
    years = of(name) or of(words)  # The words around a link can hold the day it was published
    return (kind, max(years)) if kind and years else None


def _published_by(label: tuple[str, int], as_of: date) -> bool:
    """Whether a report of that year can already be out at the cut-off date. Files on a company's site often carry no date."""
    kind, year = label
    if (date.today() - as_of).days <= 45:
        return True
    return year < as_of.year if kind in ("annual", "results") else year < as_of.year or as_of.month >= 10


def links_of(content: bytes, address: str) -> list[tuple[str, str]]:
    """(address, words) of every link. A link without words of its own gets those around it, because reports are often behind an icon."""
    from bs4 import BeautifulSoup

    found: dict[str, str] = {}
    for link in BeautifulSoup(content, "html.parser").find_all("a", href=True):
        target = urljoin(address, link["href"].strip()).split("#")[0]
        if urlsplit(target).scheme not in ("http", "https"):
            continue
        words, box = " ".join(link.get_text(" ").split()), link
        while len(words) < 12 and box.parent is not None and len(around := " ".join(box.parent.get_text(" ").split())) < 160:
            words, box = around, box.parent
        found.setdefault(target, words[:200])
    return list(found.items())


def own_reports(ctx: "Context") -> list[tuple[str, int, str, str]]:
    """The newest annual, interim and quarterly report on the company's own site: (kind, year, address, words)."""
    company, as_of = ctx.case.company, ctx.case.as_of_date
    home = home_of(company.website)
    if not home:
        return []
    until, web = time.monotonic() + config()["limits"]["own_report_seconds"] / 3, ctx.services.web
    start = company.website if "//" in company.website else f"https://{company.website}"
    waiting, seen, reports = [(0, start)], set(), {}

    def take(address: str, words: str) -> None:
        label = label_of(words, address, as_of)
        if label and not _published_by(label, as_of):
            return  # Such as the 2025 annual report for a case fixed at December 2025
        if label and not blocked_site(address) and as_of.year - label[1] <= 2:
            reports.setdefault(label, (address, words))

    while waiting and len(seen) < 14 and time.monotonic() < until:
        waiting.sort(key=lambda entry: entry[0])
        depth, address = waiting.pop(0)
        if address in seen:
            continue
        seen.add(address)
        try:
            page = web.fetch(address)
        except (Blocked, ServiceError):
            continue
        if page.content[:5] == b"%PDF-":
            continue
        for target, words in links_of(page.content, page.url):
            if re.search(r"\.pdf($|\?)", target, re.I) or "/download/" in target:
                take(target, words)
                if not on_site(urlsplit(target).hostname or "", [home]):
                    ctx.own_files.add(target)
            elif depth < 3 and on_site(urlsplit(target).hostname or "", [home]) and _LEADS.search(f"{words} {urlsplit(target).path}") and not _NOT_ONE.search(words):
                close = 0 if re.search(r"annual|interim|financial|report|年|[财財]", f"{words} {urlsplit(target).path}", re.I) else 1
                waiting.append((depth + 1 + close, target))
    if not any(kind in ("annual", "results") for kind, _ in reports):
        try:  # A site that is drawn by scripts shows no links, but a search service has often read its files
            for hit in ctx.services.search.search(f"{company.legal_name} annual report {as_of.year - 1} interim report {as_of.year} site:{home}", news=False, as_of=as_of):
                if on_site(urlsplit(hit.url).hostname or "", [home]) and re.search(r"\.pdf($|\?)", hit.url, re.I):
                    take(hit.url, hit.title)
        except ServiceError:
            pass
    chosen = []
    newest = lambda kind: max((year for found, year in reports if found == kind), default=0)  # noqa: E731
    annual, results = newest("annual"), newest("results")
    first = ("annual", annual) if annual and annual >= results else ("results", results) if results else None
    if first:
        chosen.append(first)
    recent = as_of.year if as_of.month >= 9 else as_of.year - 1
    chosen += [(kind, newest(kind)) for kind in ("interim", "quarter") if newest(kind) > (first[1] if first else 0) and newest(kind) >= recent]
    return [(kind, year, *reports[kind, year]) for kind, year in chosen]


def import_own_reports(ctx: "Context") -> list[Any]:
    """Stores the newest reports, whole, with their real rank as a source. Returns the stored documents."""
    from . import call_tool

    names = {"annual": "annual report", "results": "annual results", "interim": "interim report", "quarter": "quarterly report"}
    before, until, stored = {document.id for document in ctx.store.documents(ctx.case_id)}, time.monotonic() + config()["limits"]["own_report_seconds"], []
    for kind, year, address, _ in own_reports(ctx):
        if time.monotonic() > until:
            break
        ctx.search_hits.setdefault(address, SearchHit(f"{ctx.case.company.legal_name} {names[kind]} {year}", address, "", None))
        answer = call_tool(ctx, "financial", "fetch_page", {"url": address, "about": names[kind]})
        if answer.get("document_id") and answer["document_id"] not in before:
            stored.append(ctx.store.document(ctx.case_id, answer["document_id"]))
    return stored
