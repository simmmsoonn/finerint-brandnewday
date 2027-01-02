"""Finds a company's own website, and its newest reports there, by code.

Most Hong Kong companies don't file with the SEC, and the exchange's own site may not be read automatically. Their own website is then the only
place with audited figures. No model decides anything here, and nothing is taken from a site that doesn't name the company.
"""
from __future__ import annotations

import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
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


_PLACES = {"china", "hong", "kong", "asia", "pacific", "united", "first", "great", "international", "global"}


def _plain(name: str) -> str:
    """Without accents: Café is Cafe."""
    return "".join(letter for letter in unicodedata.normalize("NFKD", name) if not unicodedata.combining(letter))


def site_score(host: str, name: str) -> float:
    """How well a site's name fits the company's: 1 if every distinctive word is in it, 0 if it isn't the company's site. mgmresorts.com is only half of "MGM China"."""
    core = "".join(re.sub(r"[^a-z0-9]", "", label) for label in home_of(host).split(".") if label not in _ENDINGS)
    words, whole = _NOISE.sub(" ", _plain(name)).casefold().split(), "".join(word for word in re.findall(r"[a-z0-9]+", _plain(name).casefold()) if word not in _SMALL)
    if not core or not words:
        return 0
    if core == whole:  # wh-group.com for WH Group
        return 1
    if re.match(r"(ir|investors?)\.", host.lower()) and core == words[0] and len(core) >= 4 and core not in _PLACES:  # ir.anta.com for ANTA Sports Products
        return 0.6
    found = [word for word in words if word in core or (len(word) > 5 and word[:4] in core)]
    if len(words[0]) >= 3 and words[0] in core:
        return len(found) / len(words)
    initials = "".join(word[0] for word in re.findall(r"[a-z]+", name.casefold()) if word not in _SMALL)
    return 0.8 if len(initials) >= 3 and (core.startswith(initials) or core in (f"hk{initials}", f"{initials}hk")) else 0  # hkbea.com for The Bank of East Asia


_TECHNICAL = re.compile(r"(^|[.-])(api|cdn\d*|static|media|files?|doc|docs|download|downloads|assets?|img|images?|upload|uploads|storage|oss|cos|s3|fds)[.-]", re.I)  # Places that hold files, not a site for people


def find_website(ctx: "Context") -> str | None:
    """The company's own site, if a search finds one that carries its name, and a page of it that names the company or its stock code.

    If the search finds none, or has no credits left, Wikidata is asked, and then addresses that the company would choose are tried."""
    company = ctx.case.company
    if company.website or not (company.stock_code or company.legal_name):
        return company.website
    code = (company.stock_code or "").split(".")[0].lstrip("0")
    try:
        hits = ctx.services.search.search(f"{company.legal_name} investor relations annual report", news=False, as_of=ctx.case.as_of_date)
    except ServiceError:
        hits = []
    settings = config()
    others = [*settings["reliable_news"], *settings["social_sites"], *settings["official_hosts"], *settings["rating_agencies"]]
    ranked: dict[str, float] = {}
    unlike: list[str] = []  # Sites whose address doesn't look like the name, such as ttigroup.com for Techtronic Industries
    for hit in hits:
        host = (urlsplit(hit.url).hostname or "").lower()
        if not host or on_site(host, others) or blocked_site(hit.url):
            continue
        said = f"{hit.title} {hit.extract}"
        named = _plain(company.legal_name).casefold()[:14] in _plain(said).casefold() or bool(code and re.search(rf"(?<!\d)0*{code}(?!\d)", said))
        score = site_score(host, company.legal_name)
        if score < 0.5 and named and home_of(host) not in unlike:
            unlike.append(home_of(host))
        if score >= 0.5 and named:
            ranked[host] = max(ranked.get(host, 0), score + (0.1 if code and re.search(rf"(?<!\d)0*{code}\s*\.?\s*HK|(stock|share)\s+code\W+0*{code}(?!\d)", said, re.I) else 0))
    best = max(ranked, key=lambda host: (ranked[host] >= 0.6 and not _TECHNICAL.search(host), ranked[host]), default=None)  # A site for people before a file server
    if best and ranked[best] >= 0.6:
        if not _TECHNICAL.search(best):
            return best
        labels = best.split(".")
        plain = [".".join(labels[place:]) for place in range(len(labels)) if site_score(".".join(labels[place:]), company.legal_name) >= 0.5]
        return _from_wikidata(ctx) or f"www.{plain[-1]}"  # The reports of Xiaomi lie on cnbj1.fds.api.xiaomi.com, which has no page that lists them
    return _from_wikidata(ctx) or next((f"www.{home}" for home in dict.fromkeys([*unlike[:4], *_likely_homes(company.legal_name)]) if _calls_itself(ctx, home, company.legal_name)), None)


def _from_wikidata(ctx: "Context") -> str | None:
    """Anyone can edit Wikidata. So its website counts only if its address carries the company's name, or its own front page says that it is this company."""
    company = ctx.case.company
    try:
        sites = ctx.services.wikidata.websites(company.legal_name, company.stock_code, company.lei)
    except ServiceError:
        return None
    for site in sites[:3]:
        host = (urlsplit(site).hostname or "").lower()
        if host and not blocked_site(site) and (site_score(host, company.legal_name) >= 0.5 or _calls_itself(ctx, home_of(host), company.legal_name)):
            return host
    return None


def _likely_homes(name: str) -> list[str]:
    """Addresses that a company with this name would choose. Each is used only if its own front page says that it is this company."""
    words = _NOISE.sub(" ", _plain(name)).casefold().split()
    joined = "".join(words)
    return [f"{joined}{ending}" for ending in (".com", ".com.hk", "group.com", "holdings.com")] if len(joined) >= 5 else []


def _calls_itself(ctx: "Context", home: str, name: str) -> bool:
    """Whether the title of a site's own front page is this company's name. The front page of a news or data site never is."""
    words = _NOISE.sub(" ", _plain(name)).casefold().split()
    try:
        content = ctx.services.web.fetch(f"https://www.{home}/").content[:200000].decode("utf-8", "replace")
    except (Blocked, ServiceError):
        return False
    content = _plain(re.sub(r"&copy;|&#169;", "©", content))
    full = re.sub(r"\s+", r"\\s+", re.escape(re.sub(r"\W*\b(limited|ltd)\b\W*$", "", _plain(name), flags=re.I)).replace(r"\ ", " "))
    if len(words) >= 2 and re.search(rf"(©|copyright)[^<>]{{0,60}}{full}", re.sub(r"<[^>]+>", " ", content), re.I):
        return True  # The copyright line of its own front page
    title = " ".join(re.findall(r"<title[^>]*>([^<]{2,200})|og:site_name[^>]*content=[\"']([^\"']{2,100})", content, re.I)[0]).casefold() if re.search(r"<title|og:site_name", content, re.I) else ""
    return bool(words) and all(re.search(rf"\b{re.escape(word)}\b", title) for word in words[:2])


_REPORTS = (
    ("annual", re.compile(r"annual[\s_-]*report|年[报報](?!告)|年度[报報]告|(?<![a-z])(20\d\d[\s_-]?ar|ar[\s_-]?20\d\d)(?![a-z])", re.I)),
    ("results", re.compile(r"(annual|final|full[\s_-]*year)[\s_-]*results|年度[业業][绩績]|全年[业業][绩績]", re.I)),
    ("interim", re.compile(r"interim[\s_-]*report|half[\s_-]*year(ly)?[\s_-]*report|中期[报報]告|半年度[报報]告|(?<![a-z])(ir[\s_-]?20\d\d|20\d\d[\s_-]?ir)(?![a-z])", re.I)),
    ("quarter", re.compile(r"(third|3rd)[\s_-]*quarter|第三季度|三季[报報度]|pillar\s*3", re.I)),
)
_NOT_ONE = re.compile(r"sustainab|environment|\besg\b|governance|可持[续續]|环境|環境|notice|proxy|circular|summary|presentation|webcast|script|form\b|letter|media|press|transcript|highlights|conference|brief", re.I)
_LEADS = re.compile(r"investor|financial|report|result|announce|filing|投[资資]者|[财財]務|财务|[报報]告|公告|业绩|業績", re.I)

# The page that lists the annual reports, such as "Annual/Interim Reports". It is opened before the others
_LIST = re.compile(r"annual\b[^.]{0,25}\breports?\b|年[报報]|年度[报報]告", re.I)
_TAB = re.compile(r"(?:fy\s*)?(20\d\d)(\s*[/-]\s*(?:20)?\d\d)?\s*年?", re.I)


def year_tabs(content: bytes, address: str, home: str, as_of: date) -> list[tuple[str, int | None]]:
    """The three newest year tabs of a page that lists reports, newest first. Lenovo's page opens on 2026/27, and its newest annual report is behind 2025/26.

    The year is given only for a tab such as 2025/26. A tab that says 2026 can mean the day of publication."""
    if not _LEADS.search(urlsplit(address).path):
        return []
    from bs4 import BeautifulSoup

    # The tab's own words. links_of adds those around a short link, and then 2025/26 stands beside the other years
    links = {urljoin(address, link["href"].strip()).split("#")[0]: " ".join(link.get_text(" ").split()) for link in BeautifulSoup(content, "html.parser").find_all("a", href=True)}
    tabs = [(int(match[1]), bool(match[2]), target) for target, words in links.items() if (match := _TAB.fullmatch(words)) and on_site(urlsplit(target).hostname or "", [home]) and not re.search(r"\.pdf($|\?)", target, re.I)]
    return [(target, year if span else None) for year, span, target in sorted(tabs, key=lambda tab: -tab[0]) if year <= as_of.year][:3]


def label_of(words: str, address: str, as_of: date) -> tuple[str, int] | None:
    """(kind, year) of a link to a report, from its words and its file name. None if it isn't one."""
    name = unquote(address.rsplit("/", 1)[-1]).replace("+", " ")
    said = f"{words} {name}"
    if _NOT_ONE.search(said):
        return None
    kind = next((kind for kind, pattern in _REPORTS if pattern.search(said)), None)
    of = lambda text: [int(year) for year in re.findall(r"(?<!\d)(20\d\d)(?!\d)", text) if int(year) <= as_of.year]  # noqa: E731
    pattern = dict(_REPORTS).get(kind)
    beside = pattern and re.search(rf"(20\d\d)(?:\s*[/-]\s*\d\d)?\W{{0,3}}(?:{pattern.pattern})|(?:{pattern.pattern})\W{{0,3}}(?:fy\s*)?(20\d\d)", words, re.I)
    years = of(name) or (of(beside[0]) if beside else []) or of(words)  # The words around a link can hold the day it was published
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


def _forward(content: bytes, address: str) -> str | None:
    """Where a page without links sends its visitors at once."""
    text = content[:20000].decode("utf-8", "replace")
    match = re.search(r"""http-equiv=["']?refresh["']?[^>]*?url=\s*["']?([^"'>\s]+)""", text, re.I) or re.search(r"""location(?:\.href)?\s*(?:=|\.replace\(|\.assign\()\s*["']([^"']+)["']""", text)
    return urljoin(address, match[1]) if match else None


def own_reports(ctx: "Context") -> list[tuple[str, int, str, str]]:
    """The newest annual, interim and quarterly report on the company's own site: (kind, year, address, words)."""
    from ..agents.crucial import expected_years

    company, as_of = ctx.case.company, ctx.case.as_of_date
    home, wanted = home_of(company.website), expected_years(as_of)[0]
    if not home:
        return []
    until, web = time.monotonic() + config()["limits"]["own_report_seconds"] / 3, ctx.services.web
    start = company.website if "//" in company.website else f"https://{company.website}"
    waiting, seen, reports, refused = [(0, 0, start)], set(), {}, []  # waiting: (what comes first, clicks from the start, address)
    newest = lambda kind: max((year for found, year in reports if found == kind), default=0)  # noqa: E731

    guessed: set[str] = set()
    of_tab: dict[str, int] = {}  # The year of a tab such as 2025/26, by its address

    def take(address: str, words: str, tab: int | None = None) -> None:
        label = label_of(words, address, as_of)
        if label and tab and label[1] - 1 == tab:  # ar2026.pdf behind 2025/26. As 2026 it would look newer than the interim report of September 2026
            label = (label[0], tab)
        if label and not _published_by(label, as_of):
            return  # Such as the 2025 annual report for a case fixed at December 2025
        if label and not blocked_site(address) and as_of.year - label[1] <= (3 if label[0] == "annual" else 2):
            reports.setdefault(label, (address, words))

    def crawl(pages: int) -> None:
        while waiting and len(seen) < pages and time.monotonic() < until:
            waiting.sort(key=lambda entry: entry[0])
            turn, depth, address = waiting.pop(0)
            if address in seen or (turn < 0 and newest("annual") >= wanted):  # No other year is needed once the annual report is found
                continue
            seen.add(address)
            try:
                page = web.fetch(address)
            except (Blocked, ServiceError):
                if address in guessed:
                    continue  # Most companies have only one of these addresses
                refused.append(address)
                if len(refused) == len(seen - guessed) >= 2:
                    return  # The site doesn't want automatic visitors
                continue
            if page.content[:5] == b"%PDF-":
                continue
            found = links_of(page.content, page.url)
            if not found and (forward := _forward(page.content, page.url)) and on_site(urlsplit(forward).hostname or "", [home]):
                waiting.append((depth, depth, forward))
            for tab, year in year_tabs(page.content, page.url, home, as_of):
                waiting.append((-1, depth + 1, tab))
                if year:
                    of_tab[tab] = year
            for target, words in found:
                if re.search(r"\.pdf($|\?)", target, re.I) or re.search(r"/(download|static-files)/", target):
                    take(target, words, of_tab.get(address))
                    if not on_site(urlsplit(target).hostname or "", [home]):
                        ctx.own_files.add(target)
                elif depth < 3 and on_site(urlsplit(target).hostname or "", [home]) and _LEADS.search(f"{words} {urlsplit(target).path}") and not _NOT_ONE.search(words):
                    close = 0 if re.search(r"annual|interim|financial|report|年|[财財]", f"{words} {urlsplit(target).path}", re.I) else 1
                    later = depth + 1 + close
                    waiting.append((later - 0.5 if _LIST.search(words) else later, later, target))

    crawl(12)
    if newest("annual") < wanted and len(refused) < 2 and not re.match(r"(ir|investors?)\.", urlsplit(start).hostname or ""):  # Many companies keep their reports on a site of their own, without a link on the main one: ir.mi.com
        guessed.update(f"https://{name}.{home}" for name in ("ir", "investor", "investors", "en"))
        waiting[:0] = [(0, 0, address) for address in sorted(guessed - seen)]
        crawl(len(seen) + 10)
    held = {kind for kind, _ in reports}
    # Annual results aren't enough: only the whole report has the notes, such as when the debt is due
    asked = [f"annual report {wanted}"] * (newest("annual") < wanted) + [f"interim report {as_of.year}"] * ("interim" not in held)
    for words in asked:  # A site that is drawn by scripts shows no links, but a search service has often read its pages and files
        try:
            hits = ctx.services.search.search(f"{company.legal_name} {words}", news=False, as_of=as_of, limit=10, sites=[home])
        except ServiceError:
            break
        for hit in hits:
            if on_site(urlsplit(hit.url).hostname or "", [home]):
                if re.search(r"\.pdf($|\?)", hit.url, re.I):
                    take(hit.url, f"{hit.title} {'' if re.search(r'20[0-9][0-9]', hit.title) else hit.extract[:200]}")
                elif _LEADS.search(f"{hit.title} {urlsplit(hit.url).path}"):
                    waiting.append((0.5 if _LIST.search(hit.title) else 1, 1, hit.url))
    if asked and len(refused) < 2:
        crawl(len(seen) + 8)
    chosen = []
    annual, results = newest("annual"), newest("results")
    first = ("annual", annual) if annual and annual >= results else ("results", results) if results else None
    if first:
        chosen += [("annual", annual)] * (first[0] == "results" and annual >= wanted) + [first]  # The newest whole report, and newer results beside it
    recent = as_of.year if as_of.month >= 9 else as_of.year - 1
    chosen += [(kind, newest(kind)) for kind in ("interim", "quarter") if newest(kind) > (first[1] if first else 0) and newest(kind) >= recent]
    if first and first[0] == "annual" and ctx.case.goal != "startup" and ("annual", first[1] - 1) in reports:
        chosen.append(("annual", first[1] - 1))  # A report prints two years. The rules compare and average three (E1, A4.7)
    return [(kind, year, *reports[kind, year]) for kind, year in chosen]


def import_own_reports(ctx: "Context") -> tuple[list[Any], list[dict[str, Any]]]:
    """Stores the newest reports, whole, with their real rank as a source. Returns the stored documents, and each report that couldn't be read."""
    from . import call_tool

    names = {"annual": "annual report", "results": "annual results", "interim": "interim report", "quarter": "quarterly report"}
    before, until, stored = {document.id for document in ctx.store.documents(ctx.case_id)}, time.monotonic() + config()["limits"]["own_report_seconds"], []
    unread: list[dict[str, Any]] = []
    found = own_reports(ctx)

    def fetch(entry: tuple[str, int, str, str]) -> dict[str, Any] | None:
        kind, year, address, _ = entry
        if time.monotonic() > until:
            return None
        ctx.search_hits.setdefault(address, SearchHit(f"{ctx.case.company.legal_name} {names[kind]} {year}", address, "", None))
        return call_tool(ctx.child(), "financial", "fetch_page", {"url": address, "about": names[kind]})

    with ThreadPoolExecutor(max(len(found), 1), thread_name_prefix="reports") as pool:  # A person waits for the plan, and most of the time is the network
        answers = list(pool.map(fetch, found))
    newest = max((year for kind, year, *_ in found if kind == "annual"), default=0)
    for (kind, year, address, _), answer in zip(found, answers):
        if answer is None:
            continue
        if kind == "annual" and year < newest and "error" in answer:
            continue  # Only a help. Nobody has to be asked for it
        if answer.get("document_id") and answer["document_id"] not in before:
            stored.append(ctx.store.document(ctx.case_id, answer["document_id"]))
        elif "error" in answer:
            unread.append({"kind": kind, "year": year, "url": address, "words": f"the {names[kind]} for {year}"})
    return stored, unread
