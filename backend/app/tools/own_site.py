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
from ..data.reader import Unreadable, read_file
from ..rules.figures import same_company
from ..rules.sources import home_of, on_site
from ..settings import config
from .report_files import another_company, in_chinese, made_for, made_for_mainland, period_end, why_unread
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


def _full_name(name: str) -> str:
    """A pattern for the whole name, with or without Limited. "China Resources" alone would also fit a sister company."""
    short = re.sub(r"\W*\b(limited|ltd|inc|plc)\b\W*$", "", _plain(name).strip(), flags=re.I) or _plain(name).strip()
    return r"[\s,.&-]+".join(re.escape(word) for word in re.split(r"[\s,.&-]+", short) if word)


def _names(text: str, name: str) -> bool:
    return bool(re.search(_full_name(name), _plain(text), re.I))


_TECHNICAL = re.compile(r"(^|[.-])(api|cdn\d*|static|media|files?|doc|docs|download|downloads|assets?|img|images?|upload|uploads|storage|oss|cos|s3|fds)[.-]", re.I)  # Places that hold files, not a site for people


def find_website(ctx: "Context") -> str | None:
    """The company's own site, if a search finds one that carries its name, and a page of it that names the company or its stock code.

    Searches are made with its name and with its stock code, because a name in Chinese finds other pages than one in English.
    If the search finds none, or has no credits left, Wikidata is asked, and then addresses that the company would choose are tried.
    """
    company = ctx.case.company
    if company.website or not (company.stock_code or company.legal_name):
        return company.website
    code = (company.stock_code or "").split(".")[0].lstrip("0")
    listed = f" stock code {code.zfill(4)}" if code and (company.stock_code or "").upper().endswith(".HK") else f" {company.stock_code}" if company.stock_code else ""
    chinese = bool(re.search(r"[\u3400-\u9fff]", company.legal_name))
    words = [f"{company.legal_name} investor relations annual report", f"{company.legal_name}{listed} {'官方網站 投資者關係 年報' if chinese else 'official website'}"]
    settings = config()
    others = [*settings["reliable_news"], *settings["social_sites"], *settings["official_hosts"], *settings["rating_agencies"]]
    ranked: dict[str, float] = {}
    unlike: list[str] = []  # Sites whose address doesn't look like the name, such as ttigroup.com for Techtronic Industries
    for query in words:
        try:
            hits = ctx.services.search.search(query, news=False, as_of=ctx.case.as_of_date)
        except ServiceError as error:
            ctx.search_problem = str(error)
            break
        for hit in hits:
            host = (urlsplit(hit.url).hostname or "").lower()
            if not host or on_site(host, others) or blocked_site(hit.url):
                continue
            said = f"{hit.title} {hit.extract}"
            named = _names(said, company.legal_name) or bool(code and re.search(rf"(?<!\d)0*{code}(?!\d)", said))
            score = site_score(host, company.legal_name)
            if score < 0.5 and named and home_of(host) not in unlike:
                unlike.append(home_of(host))
            if score >= 0.5 and named:
                ranked[host] = max(ranked.get(host, 0), score + (0.1 if code and re.search(rf"(?<!\d)0*{code}\s*\.?\s*HK|(stock|share)\s+code\W+0*{code}(?!\d)", said, re.I) else 0))
        if max(ranked.values(), default=0) >= 0.6:
            break
    for best in sorted(ranked, key=lambda host: (ranked[host] >= 0.6 and not _TECHNICAL.search(host), ranked[host]), reverse=True):  # A site for people before a file server
        if ranked[best] < 0.6:
            break
        found = best
        if _TECHNICAL.search(best):  # The reports of Xiaomi lie on cnbj1.fds.api.xiaomi.com, which has no page that lists them
            labels = best.split(".")
            plain = [".".join(labels[place:]) for place in range(len(labels)) if site_score(".".join(labels[place:]), company.legal_name) >= 0.5]
            found = _from_wikidata(ctx) or f"www.{plain[-1]}"
        if not _of_another(ctx, found, company.legal_name):
            return found
    return _from_wikidata(ctx) or next((f"www.{home}" for home in dict.fromkeys([*unlike[:4], *_likely_homes(company.legal_name)]) if _calls_itself(ctx, home, company.legal_name, code)), None)


_OWNER_LINE = re.compile(r"(?:©|copyright)[\s©()c]*(?:20\d\d)?(?:\s*[-–]\s*20\d\d)?[\s,.]*(?:by\s+)?([A-Z][\w&.,'’ -]{3,90}?\b(?:Limited|Ltd|Inc|plc|Corporation|Company(?!,?\s+(?:Limited|Ltd))))\b", re.I)


def _of_another(ctx: "Context", host: str, name: str) -> bool:
    """Whether a site's own front page says that it belongs to another company, such as a sister company with almost the same name."""
    try:
        content = ctx.services.web.fetch(host if "//" in host else f"https://{host}").content[:300000].decode("utf-8", "replace")
    except (Blocked, ServiceError):
        return False
    text = re.sub(r"<[^>]+>", " ", re.sub(r"&copy;|&#169;", "©", content))
    if _names(text, name):
        return False
    owner = _OWNER_LINE.search(re.sub(r"\s+", " ", _plain(text)))
    return bool(owner) and not re.search(r"[\u3400-\u9fff]", name) and not same_company(owner[1], name)


def _from_wikidata(ctx: "Context") -> str | None:
    """Anyone can edit Wikidata. So its website counts only if its address carries the company's name, or its own front page says that it is this company."""
    company = ctx.case.company
    try:
        sites = ctx.services.wikidata.websites(company.legal_name, company.stock_code, company.lei)
    except ServiceError:
        return None
    for site in sites[:3]:
        host = (urlsplit(site).hostname or "").lower()
        if host and not blocked_site(site) and (site_score(host, company.legal_name) >= 0.5 or _calls_itself(ctx, home_of(host), company.legal_name, (company.stock_code or "").split(".")[0].lstrip("0"))):
            if not _of_another(ctx, host, company.legal_name):
                return host
    return None


def _likely_homes(name: str) -> list[str]:
    """Addresses that a company with this name would choose. Each is used only if its own front page says that it is this company."""
    words = _NOISE.sub(" ", _plain(name)).casefold().split()
    joined = "".join(words)
    return [f"{joined}{ending}" for ending in (".com", ".com.hk", "group.com", "holdings.com")] if len(joined) >= 5 else []


def _calls_itself(ctx: "Context", home: str, name: str, code: str = "") -> bool:
    """Whether the title of a site's own front page is this company's name. The front page of a news or data site never is."""
    words = _NOISE.sub(" ", _plain(name)).casefold().split()
    try:
        content = ctx.services.web.fetch(f"https://www.{home}/").content[:200000].decode("utf-8", "replace")
    except (Blocked, ServiceError):
        return False
    content = _plain(re.sub(r"&copy;|&#169;", "©", content))
    text, full = re.sub(r"<[^>]+>", " ", content), _full_name(name)
    chinese = bool(re.search(r"[\u3400-\u9fff]{4}", name))
    if (len(words) >= 2 or chinese) and re.search(rf"(©|copyright|版[权權]所有)[^<>]{{0,60}}{full}|{full}.{{0,20}}版[权權]所有", text, re.I):
        return True  # The copyright line of its own front page
    if code and re.search(full, text, re.I) and re.search(rf"(stock|share)\s+code\W{{0,4}}0*{code}(?!\d)|股[份票]代[号號碼码]\W{{0,4}}0*{code}(?!\d)|(?<!\d)0*{code}\.HK", text, re.I):
        return True  # It gives its full name beside its own stock code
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
    soup = BeautifulSoup(content, "html.parser")
    links = {urljoin(address, link["href"].strip()).split("#")[0]: " ".join(link.get_text(" ").split()) for link in soup.find_all("a", href=True)}
    links |= dict(_choices(soup, address))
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
    if kind in ("annual", "results") and (year, 1) >= (as_of.year, as_of.month - 1):
        return False  # That year has hardly ended, or not at all. A live site already linked to the next annual report, and the link was dead
    if (date.today() - as_of).days <= 45:
        return True
    return year < as_of.year if kind in ("annual", "results") else year < as_of.year or as_of.month >= 10


def _choices(soup: Any, address: str) -> list[tuple[str, str]]:
    """(address, words) of each choice in a dropdown, such as a list of years: its value is an address, or belongs to a form that opens one."""
    found = []
    for choice in soup.find_all("option"):
        value, words, menu = (choice.get("value") or "").strip(), " ".join(choice.get_text(" ").split()), choice.find_parent("select")
        if not value or not words:
            continue
        form = menu.find_parent("form") if menu else None
        if re.match(r"(https?:)?/|\?|[\w./-]+\.(pdf|html?|php|aspx?|jsp)\b", value, re.I):
            found.append((urljoin(address, value).split("#")[0], words))
        elif form is not None and menu.get("name") and (form.get("method") or "get").casefold() == "get" and re.fullmatch(r"[\w-]{1,30}", value):
            found.append((urljoin(address, (form.get("action") or "").split("?")[0] or urlsplit(address).path) + f"?{menu['name']}={value}", words))
    return found


_IN_CODE = re.compile(r"""["'(]((?:https?:)?[^"'()\s<>]{0,400}?\.pdf(?:\?[^"'()\s<>]{0,200})?)["')]""", re.I)


def _in_page_data(content: bytes, address: str) -> list[tuple[str, str]]:
    """PDF files named in a page's own data. A page that a script draws has no links, but often carries its list of files."""
    text = content[:4_000_000].decode("utf-8", "replace").replace("\\/", "/").replace("\\u002F", "/").replace("&quot;", '"')
    found = []
    for match in _IN_CODE.finditer(text):
        before, after = text[max(0, match.start() - 400): match.start()], text[match.end(): match.end() + 400]
        box = before[max(before.rfind("{"), before.rfind("<")) + 1:] + " " + after[:min((place for place in (after.find("}"), after.find("<")) if place >= 0), default=200)]
        words = " ".join(said for said in re.findall(r""":\s*["']([^"']{2,160})["']""", box) if not re.fullmatch(r"(?!20\d\d/\d\d$)\S*/\S*", said))
        found.append((urljoin(address, match[1]).split("#")[0], " ".join(re.sub(r"<[^>]+>", " ", words).split())[:200]))
        if len(found) >= 400:
            break
    return found


def links_of(content: bytes, address: str) -> list[tuple[str, str]]:
    """(address, words) of every link, also those behind a button, in a dropdown, in a frame or in the page's own data. A link without words of its own gets those around it, because reports are often behind an icon."""
    from bs4 import BeautifulSoup

    found: dict[str, str] = {}
    soup = BeautifulSoup(content, "html.parser")

    def add(value: str, link: Any, words: str | None = None) -> None:
        try:
            target = urljoin(address, value.strip()).split("#")[0]
        except ValueError:
            return
        if urlsplit(target).scheme not in ("http", "https"):
            return
        words, box = " ".join(link.get_text(" ").split()) if words is None else words, link
        while link is not None and len(words) < 12 and box.parent is not None and len(around := " ".join(box.parent.get_text(" ").split())) < 160:
            words, box = around, box.parent
        found.setdefault(target, words[:200])

    for link in soup.find_all("a", href=True):
        add(link["href"], link)
    for link in soup.find_all(lambda tag: any(tag.has_attr(name) for name in ("data-href", "data-url", "data-link", "data-file", "data-pdf", "onclick"))):
        for name in ("data-href", "data-url", "data-link", "data-file", "data-pdf"):
            if link.get(name) and re.search(r"[/.]", str(link[name])):
                add(str(link[name]), link)
        for value in re.findall(r"""(?:open|href|location|assign|replace)\s*[(=]\s*["']([^"']{3,400})["']""", str(link.get("onclick") or "")):
            add(value, link)
    for target, words in _choices(soup, address):
        add(target, None, words)
    for frame in soup.find_all(["iframe", "embed", "object"]):
        if value := frame.get("src") or frame.get("data"):
            add(str(value), None, str(frame.get("title") or ""))
    for target, words in _in_page_data(content, address):
        add(target, None, words)
    return list(found.items())


def _forward(content: bytes, address: str) -> str | None:
    """Where a page without links sends its visitors at once."""
    text = content[:20000].decode("utf-8", "replace")
    match = re.search(r"""http-equiv=["']?refresh["']?[^>]*?url=\s*["']?([^"'>\s]+)""", text, re.I) or re.search(r"""location(?:\.href)?\s*(?:=|\.replace\(|\.assign\()\s*["']([^"']+)["']""", text)
    return urljoin(address, match[1]) if match else None


_INVESTOR = re.compile(r"investors?\b|shareholder\s+(information|centre|center)|投[资資]者|股東|股东", re.I)
_IN_CHINESE = re.compile(r"(?<![a-z])(tc|sc|chi|chn|cht|chs|zh|zh[-_]\w+|c)(?=[._/-]|$)|繁[體体]|[简簡][體体]|中文", re.I)
_CHAPTER = re.compile(r"chapter|section|\bpart[\s_-]*\d|chairman|corporate[\s_-]*(info|profile)|(?<!and )(?<!& )financial[\s_-]*(statements|highlights)|notes[\s_-]*to|directors|contents|\bcover\b|five[\s_-]*year|p(ages?)?[\s_-]*\d+\s*[-–]\s*\d+|摘要", re.I)
_WHOLE_FILE = re.compile(r"\b(full|complete|entire|whole)\b|全文|完整", re.I)
_MAINLAND = re.compile(r"(?<![a-z])A[\s_-]*shares?\b|A\s*股|mainland|PRC[\s_-]*(GAAP|version|standards)|\b(SSE|SZSE)\b|上海|深圳|上交所|深交所", re.I)
_HONG_KONG = re.compile(r"(?<![a-z])H[\s_-]*shares?\b|H\s*股|hong\s*kong|\b(HKEX|SEHK|HKFRS|IFRS)\b|香港|港交所", re.I)


def version_rank(words: str, address: str, stock_code: str | None) -> int:
    """Which of several files for the same year is opened first, lowest first: the whole report before a chapter, the version for the case's own stock exchange, and English before Chinese."""
    name = unquote(address.rsplit("/", 1)[-1])
    said, code = f"{words} {name}", (stock_code or "").upper()
    here, there = (_MAINLAND, _HONG_KONG) if code.endswith((".SS", ".SZ", ".SH")) else (_HONG_KONG, _MAINLAND)
    wrong_place = bool(code) and bool(there.search(said)) and not here.search(said)
    chinese = bool(_IN_CHINESE.search(f"{unquote(urlsplit(address).path)} {words}")) or (bool(re.search(r"[\u3400-\u9fff]{3}", words)) and not re.search(r"[a-z]{4}", words, re.I))
    return 8 * bool(_CHAPTER.search(said) and not _WHOLE_FILE.search(said)) + 4 * wrong_place + 2 * chinese - bool(_WHOLE_FILE.search(said)) - bool(code and here.search(said))


def read_site(web: Any, address: str) -> Any:
    """One page or file, with one more try if the site didn't answer. A site that refuses us isn't asked again."""
    try:
        return web.fetch(address)
    except ServiceError as error:
        if re.search(r"HTTP (4\d\d|5[67]\d)", str(error)):
            raise
        time.sleep(0.5)
        return web.fetch(address)


class Found:
    """What the company's own site offers: every file by kind and year, and the reports that exist only as an online flipbook."""

    def __init__(self) -> None:
        self.files: dict[tuple[str, int], list[tuple[int, int, str, str]]] = {}  # label -> (rank, order of discovery, address, words)
        self.early: set[tuple[str, int]] = set()  # Perhaps published after the cut-off date. Only their own pages can tell
        self.flipbooks: dict[tuple[str, int], str] = {}

    def add(self, label: tuple[str, int], rank: int, address: str, words: str) -> None:
        entries = self.files.setdefault(label, [])
        if address not in [entry[2] for entry in entries]:
            entries.append((rank, len(entries), address, words))
            entries.sort()

    def newest(self, kind: str, *, early: bool = False) -> int:
        return max((label[1] for label in self.files if label[0] == kind and (early or label not in self.early)), default=0)


def find_reports(ctx: "Context") -> Found:
    """Reads the company's own site, its investor site elsewhere, and what a search service has seen of them."""
    from ..agents.crucial import expected_years

    company, as_of = ctx.case.company, ctx.case.as_of_date
    home, wanted, found = home_of(company.website), expected_years(as_of)[0], Found()
    if not home:
        return found
    until, web = time.monotonic() + config()["limits"]["own_report_seconds"] / 2, ctx.services.web
    start = company.website if "//" in company.website else f"https://{company.website}"
    waiting, seen, refused = [(0, 0, start)], set(), []  # waiting: (what comes first, clicks from the start, address)
    code = (company.stock_code or "").split(".")[0].lstrip("0")
    guessed: set[str] = set()  # Addresses that nobody linked to, such as ir.example.com
    of_tab: dict[str, int] = {}  # The year of a tab such as 2025/26, by its address
    of_link: dict[str, tuple[tuple[str, int], str]] = {}  # A link that says "Annual Report 2025" but doesn't end in .pdf: it can be the file, a page about it, or a flipbook
    rooms: list[str] = []  # The company's pages on another site, such as its investor relations service
    strangers: set[str] = set()  # Linked investor pages that still have to name the company

    def ours(target: str) -> bool:
        return on_site(urlsplit(target).hostname or "", [home]) or any(target.startswith(room) for room in rooms)

    def take(address: str, words: str, tab: int | None = None, told: tuple[str, int] | None = None, rank: int = 0) -> None:
        label = label_of(words, address, as_of) or (told if told and not _NOT_ONE.search(unquote(address.rsplit("/", 1)[-1])) else None)
        named = label  # The year in the file's own name is the one in which the financial year ends
        if label and tab and label[1] - 1 == tab:  # ar2026.pdf behind 2025/26. As 2026 it would look newer than the interim report of September 2026
            label = (label[0], tab)
        if label and not blocked_site(address) and as_of.year - label[1] <= (3 if label[0] == "annual" else 2):
            if not _published_by(label, as_of) or (label[0] in ("annual", "results") and not _published_by(named, as_of)):
                found.early.add(label)  # Such as the 2025 annual report for a case fixed at December 2025, unless its year ends in June
            found.add(label, rank + version_rank(words, address, company.stock_code), address, words)
            if not on_site(urlsplit(address).hostname or "", [home]):
                ctx.own_files.add(address)

    def crawl(pages: int) -> None:
        while waiting and len(seen) < pages and time.monotonic() < until:
            waiting.sort(key=lambda entry: entry[0])
            turn, depth, address = waiting.pop(0)
            if address in seen or (turn < 0 and found.newest("annual") >= wanted):  # No other year is needed once the annual report is found
                continue
            seen.add(address)
            told = of_link.get(address)
            try:
                page = read_site(web, address)
            except (Blocked, ServiceError) as error:
                if address in guessed:
                    continue  # Most companies have only one of these addresses
                refused.append(address)
                ctx.site_problem = ctx.site_problem or str(error)
                if len(refused) == len(seen - guessed) >= 2:
                    return  # The site doesn't want automatic visitors
                continue
            if page.content[:5] == b"%PDF-":
                if told:
                    ctx.ready_files[address] = (page, None)
                    take(address, told[1], of_tab.get(address), told[0])
                continue
            words = re.sub(r"<[^>]+>", " ", page.content[:400000].decode("utf-8", "replace"))
            if address in strangers:
                if not (_names(words, company.legal_name) or (code and re.search(rf"(stock|share)\s+code\W{{0,4}}0*{code}(?!\d)|(?<!\d)0*{code}\.HK", words, re.I))):
                    continue  # An investor page of somebody else, such as the parent's
                rooms.append(_room(page.url, company.legal_name))
            elif address == start and not ours(page.url) and not blocked_site(page.url):
                rooms.append(_room(page.url, company.legal_name))  # The address in the register now leads to a new one
            links = links_of(page.content, page.url)
            if not links and (forward := _forward(page.content, page.url)) and ours(forward):
                waiting.append((depth, depth, forward))
            for tab, year in year_tabs(page.content, page.url, home_of(page.url), as_of):
                waiting.append((-1, depth + 1, tab))
                if year:
                    of_tab[tab] = year
            files = [link for link in links if re.search(r"\.pdf($|\?)", link[0], re.I) or re.search(r"/(download|static-files)/", link[0])]
            captions = [words for _, words in files]
            for target, words in files:
                shared = words and captions.count(words) > 1 and _NOT_ONE.search(words)
                # Two icons under "Annual Report / ESG Report": both are opened, and the one that is the annual report is kept
                take(target, _NOT_ONE.sub(" ", words) if shared else words, of_tab.get(address), told[0] if told else None, 1 if shared else 0)
            if told and not files:
                found.flipbooks.setdefault(told[0], page.url)
            for target, words in links:
                if (target, words) in files or target in seen:
                    continue
                label, path, ending = label_of(words, target, as_of), urlsplit(target).path, re.search(r"\.(jpe?g|png|gif|svg|css|js|zip|xlsx?|mp4)$", urlsplit(target).path, re.I)
                if ending or blocked_site(target):
                    continue
                if label and as_of.year - label[1] <= 2 and target not in of_link and len(words) < 90:
                    of_link[target] = (label, words)
                    waiting.append((-0.6 if label[0] == "annual" and label[1] >= wanted else 0.4, depth + 1, target))
                elif ours(target):
                    if depth < 5 and _LEADS.search(f"{words} {path}") and not _NOT_ONE.search(words):
                        close = 0 if re.search(r"annual|interim|financial|report|年|[财財]", f"{words} {path}", re.I) else 1
                        later = depth + 1 + close
                        waiting.append((later - 0.5 if _LIST.search(words) else later, depth + 1, target))
                elif depth <= 1 and target not in strangers and _INVESTOR.search(words) and not on_site(urlsplit(target).hostname or "", [*config()["social_sites"], *config()["reliable_news"]]):
                    strangers.add(target)
                    waiting.append((depth + 0.5, depth + 1, target))

    crawl(12)
    if found.newest("annual") < wanted and len(refused) < 2 and not re.match(r"(ir|investors?)\.", urlsplit(start).hostname or ""):  # Many companies keep their reports on a site of their own, without a link on the main one: ir.mi.com
        guessed.update(f"https://{name}.{home}" for name in ("ir", "investor", "investors", "en"))
        waiting[:0] = [(0, 0, address) for address in sorted(guessed - seen)]
        crawl(len(seen) + 10)
    held = {kind for kind, _ in found.files}
    # Annual results aren't enough: only the whole report has the notes, such as when the debt is due
    asked = [f"annual report {wanted}"] * (found.newest("annual") < wanted) + [f"interim report {as_of.year}"] * ("interim" not in held)
    for words in asked:  # A site that is drawn by scripts shows no links, but a search service has often read its pages and files
        try:
            hits = ctx.services.search.search(f"{company.legal_name} {words}", news=False, as_of=as_of, limit=10, sites=[home, *(urlsplit(room).hostname for room in rooms)])
        except ServiceError as error:
            ctx.search_problem = str(error)
            break
        for hit in hits:
            if ours(hit.url):
                if re.search(r"\.pdf($|\?)", hit.url, re.I):
                    take(hit.url, f"{hit.title} {'' if re.search(r'20[0-9][0-9]', hit.title) else hit.extract[:200]}")
                elif _LEADS.search(f"{hit.title} {urlsplit(hit.url).path}"):
                    waiting.append((0.5 if _LIST.search(hit.title) else 1, 1, hit.url))
    if asked and len(refused) < 2:
        crawl(len(seen) + 8)
        if found.newest("annual") < wanted and len(refused) < len(seen):
            crawl(len(seen) + 15)
    return found


def _room(address: str, name: str) -> str:
    """How far a company's pages on another site go: the whole site if its address has the company's name, else only the folder of this page. Many companies share one investor relations service."""
    parts = urlsplit(address)
    whole = f"{parts.scheme}://{parts.netloc}/"
    return whole if site_score(parts.hostname or "", name) >= 0.5 else f"{whole.rstrip('/')}{parts.path.rsplit('/', 1)[0]}/"


def _choose(found: Found, as_of: date) -> list[tuple[str, int]]:
    """The newest annual, interim and quarterly report, by their names."""
    chosen = []
    from ..agents.crucial import expected_years

    annual, results = found.newest("annual"), found.newest("results")
    first = ("annual", annual) if annual and annual >= results else ("results", results) if results else None
    if first:
        chosen += [("annual", annual)] * (first[0] == "results" and annual >= expected_years(as_of)[0]) + [first]  # The newest whole report, and newer results beside it
    return chosen + _newer(found, first[1] if first else 0, as_of)


def _newer(found: Found, year: int, as_of: date, *, same_year: bool = False) -> list[tuple[str, int]]:
    recent = as_of.year if as_of.month >= 9 else as_of.year - 1
    return [(kind, newest) for kind in ("interim", "quarter") if (newest := found.newest(kind)) >= recent and (newest > year or (same_year and newest == year))]


def _year_before(ctx: "Context", found: Found, chosen: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """The annual report before the newest one. A report prints two years, and the rules compare and average three (E1, A4.7)."""
    newest = next((year for kind, year in chosen if kind == "annual"), None)
    return [("annual", newest - 1)] if newest and ctx.case.goal != "startup" and ("annual", newest - 1) in found.files else []


def own_reports(ctx: "Context") -> list[tuple[str, int, str, str]]:
    """The newest annual, interim and quarterly report on the company's own site: (kind, year, address, words)."""
    found = find_reports(ctx)
    chosen = _choose(found, ctx.case.as_of_date)
    return [(*label, *found.files[label][0][2:]) for label in [*chosen, *_year_before(ctx, found, chosen)]]


_REPORT_NAMES = {"annual": "annual report", "results": "annual results", "interim": "interim report", "quarter": "quarterly report"}


def _open(ctx: "Context", address: str) -> list[str]:
    """Downloads and reads one file, once. fetch_page then stores the same copy."""
    from .research import by_hand_only, closed_to_us, words_of

    site = (urlsplit(address).hostname or "").lower()
    page, result = ctx.ready_files.get(address, (None, None))
    if page is None:
        if by_hand_only(address) or site in ctx.refused_sites:
            raise Blocked("This site has already refused automatic access in this run")
        try:
            page = read_site(ctx.services.web, address)
        except (Blocked, ServiceError) as error:
            if closed_to_us(error):
                ctx.refused_sites.add(site)
            raise
    if result is None:
        if page.content[:5] != b"%PDF-":
            raise Unreadable("This is a web page and not the file")
        result = read_file(page.content, words_of(ctx), limit_mb=config()["limits"]["filing_mb"])
        if result.problem:
            raise Unreadable(result.problem)
        ctx.ready_files[address] = (page, result)
    return [item.text for item in result.pages]


def import_own_reports(ctx: "Context") -> tuple[list[Any], list[dict[str, Any]]]:
    """Stores the newest reports, whole, with their real rank as a source. Returns the stored documents, and each report that couldn't be read, with the reason."""
    from ..agents.crucial import expected_years
    from ..rules.engine import tested_company
    from . import call_tool
    from .research import is_annual_report

    case, found = ctx.case, find_reports(ctx)
    as_of, company = case.as_of_date, case.company
    before, until, stored = {document.id for document in ctx.store.documents(ctx.case_id)}, time.monotonic() + config()["limits"]["own_report_seconds"], []
    unread: list[dict[str, Any]] = []
    chosen = _choose(found, as_of)

    def ahead(label: tuple[str, int]) -> None:
        try:
            _open(ctx, found.files[label][0][2])
        except Exception:  # noqa: S110  The same error comes again below, where it is explained
            pass

    with ThreadPoolExecutor(4, thread_name_prefix="reports") as pool:  # Side by side, so a slow annual report never costs the interim report
        list(pool.map(ahead, [*chosen, *_year_before(ctx, found, chosen)]))

    def judged(kind: str, pages: list[str], after: date | None) -> tuple[int, str | None, date | None]:
        """(how good: 0 is best, why it can't be used, the last day of its period)"""
        end = period_end(pages, whole_year=kind in ("annual", "results"))
        if other := another_company(pages, company.legal_name, tested_company(case)):
            return 9, f"This is the report of {other}", end
        if end and end > as_of:
            return 9, "It is for a period after the cut-off date", end
        if after and end and end <= after:
            return 9, "older", end
        code = (company.stock_code or "").upper()
        poor = 4 * (kind == "annual" and not is_annual_report(pages) and not (in_chinese(pages) and made_for(pages))) + 2 * (code.endswith(".HK") and made_for_mainland(pages)) + in_chinese(pages)
        return poor, None, end

    def bring(kind: str, year: int, after: date | None = None) -> tuple[date | None, int] | None:
        best, problem = None, None
        for tried, (_, _, address, _) in enumerate(found.files[kind, year][:4]):
            if tried and time.monotonic() > until:
                break
            try:
                pages = _open(ctx, address)
            except (Blocked, ServiceError, Unreadable) as error:
                problem = problem or (address, str(error))
                continue
            poor, why, end = judged(kind, pages, after)
            if why:
                problem = problem or (address, why)
                ctx.ready_files.pop(address, None)
            elif best is None or poor < best[0]:
                best = (poor, address, end, pages)
            if best and best[0] == 0:
                break
        if best:
            poor, address, end, pages = best
            real = year if end is None or year == end.year or (end.month <= 6 and year == end.year - 1) else end.year  # The year inside, not the one in the file name
            version = " (mainland China version)" if (company.stock_code or "").upper().endswith(".HK") and made_for_mainland(pages) else ""
            ctx.search_hits[address] = SearchHit(f"{company.legal_name} {_REPORT_NAMES[kind]} {real}{version}", address, "", None)
            answer = call_tool(ctx, "financial", "fetch_page", {"url": address, "about": _REPORT_NAMES[kind]})
            if answer.get("document_id"):
                if answer["document_id"] not in before and answer["document_id"] not in [document.id for document in stored]:
                    stored.append(ctx.store.document(ctx.case_id, answer["document_id"]))
                return end, real
            problem = (address, str(answer.get("error", "")))
        if problem and problem[1] != "older":
            unread.append({"kind": kind, "year": year, "url": problem[0], "words": f"the {_REPORT_NAMES[kind]} for {year}", "reason": why_unread(problem[1])})
        return None

    end, year = None, 0
    for kind, newest in [label for label in chosen if label[0] in ("annual", "results")]:
        early = [(kind, later) for later in sorted({label[1] for label in found.early if label[0] == kind and label[1] > newest}, reverse=True)]
        older = [(kind, before) for before in sorted({label[1] for label in found.files if label[0] == kind and label[1] < newest}, reverse=True)]
        for label in [*early, (kind, newest), *older]:  # An older report is better than none, and the note about the newer one stays
            count = len(unread)
            if got := bring(*label):
                end, year = max(filter(None, (end, got[0])), default=None), max(year, got[1])
                if label in older and newest > expected_years(as_of)[0]:
                    unread[:] = [entry for entry in unread if (entry["kind"], entry["year"]) != (kind, newest) or "doesn't work" not in entry["reason"]]  # A dead link to a report that needn't be out yet
                break
            if label in early:
                del unread[count:]  # It wasn't out yet. The older one is the right one
        year = year or newest
    for label in _newer(found, year, as_of, same_year=bool(end and end.month != 12)):
        bring(*label, after=end)
    count = len(unread)
    for label in _year_before(ctx, found, chosen) if any(document.document_type == "annual_report" for document in stored) and time.monotonic() < until else ():
        if found.files[label][0][2] not in ctx.search_hits:  # Not if it already took the place of a newer one
            bring(*label)
    del unread[count:]  # Only a help. Nobody has to be asked for it
    if not any(document.document_type == "annual_report" for document in stored) and not any(entry["kind"] == "annual" for entry in unread):
        if book := max((label for label in found.flipbooks if label[0] == "annual"), default=None):
            unread.append({"kind": "annual", "year": book[1], "url": found.flipbooks[book], "words": f"the annual report for {book[1]}", "reason": why_unread("flipbook")})
    ctx.ready_files.clear()
    return stored, unread
