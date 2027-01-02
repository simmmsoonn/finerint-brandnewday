"""Finds companies in public records: GLEIF, SEC EDGAR, OpenFIGI, saved cases, and our own short list of large companies listed in Hong Kong.

The find_company tool and the New case screen (GET /api/companies/lookup) both use this. Nothing here needs a case. Never HKEX's own sites.
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Callable, Iterable
from urllib.parse import urlsplit

from ..data.net import QuotaUsed, ServiceError
from ..data.reader import Unreadable, html_blocks
from ..rules.figures import company_words
from ..schemas import Company
from ..settings import CONFIG, load_yaml
from .openfigi import Listed
from .services import sec_place_name

if TYPE_CHECKING:
    from ..agents.context import Services

FORMS = "6-K,8-K,20-F,10-K"
MOST = 5  # Matches shown on the New case screen
SECONDS = 8  # For one whole lookup. GLEIF and OpenFIGI can each need more than 5 seconds on a slow connection
_SEC_COMPANIES = 3  # Looked up in detail for one name
_A_MOMENT = 3  # Seconds
_FROM_LIST = 20  # Taken from the kept list for one name. "China" fits hundreds


def twice(run: Callable[[], Any]) -> Any:
    """Once more after a service error. SEC's full-text search often fails when two runs start together."""
    try:
        return run()
    except QuotaUsed:
        raise
    except ServiceError:
        time.sleep(0.5)
        return run()


# ------------------------------------------------------------------ one register at a time
def from_edgar(services: "Services", cik: int, title: str) -> Company:
    profile = services.edgar.profile(cik)
    place = sec_place_name(profile.get("stateOfIncorporationDescription"))
    exchanges = ", ".join(sorted({exchange for exchange in profile.get("exchanges") or [] if exchange})) or "no exchange listed"
    return Company(legal_name=title, cik=str(cik), website=profile.get("website") or None, place_of_registration=place, hong_kong_incorporated=True if place and "hong kong" in place.casefold() else None,
                   scope_evidence=f"Files with the SEC as CIK {cik} ({exchanges})")


def _clash(one: Company, two: Company, names: Iterable[str]) -> bool:
    return any(getattr(one, name) and getattr(two, name) and getattr(one, name) != getattr(two, name) for name in names)


def same_record(one: Company, two: Company) -> bool:
    """The same company: the same words in the name, and no identifier that differs."""
    return company_words(one.legal_name) == company_words(two.legal_name) and not _clash(one, two, ("lei", "cik"))


def fill_in(company: Company, other: Company) -> Company:
    """Adds what `other` knows and `company` doesn't. Nothing that is already there changes."""
    values = {name: value for name, value in other.model_dump().items() if value not in (None, False) and getattr(company, name) in (None, False)}
    if values.get("hong_kong_incorporated") and company.place_of_registration and "hong kong" not in company.place_of_registration.casefold():
        del values["hong_kong_incorporated"]  # The register says where. The SEC's list calls Alibaba, a Cayman company, one of Hong Kong
    known = company.scope_evidence or ""
    more = [text for text in (other.scope_evidence or "").split(". ") if text and text not in known]
    values["scope_evidence"] = ". ".join([known, *more] if known else more) or None
    return company.model_copy(update=values)


def merge(matches: list[Company]) -> list[Company]:
    """Joins records of the same company from different registers. Names that differ stay separate."""
    merged: list[Company] = []
    for company in matches:
        for index, other in enumerate(merged):
            if same_record(company, other):
                merged[index] = fill_in(other, company)
                break
        else:
            merged.append(company)
    return merged


# ------------------------------------------------------------------ the Hong Kong listing
_LISTED = re.compile(r"(?:HKEX|SEHK|HKSE|HKG|Hong Kong Stock Exchange|Stock Exchange of Hong Kong(?: Limited)?|stock code|港交所|聯交所|联交所|股份代號|股票代码|股份代码)[^0-9]{0,40}0*(\d{1,5})(?!\d)|(?<!\d)0*(\d{1,5})\.HK\b", re.I)

_A_YEAR = re.compile(r"(?:\b(?:in|since|on|from|during|of|year|by|until)\b|(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\.?,?|\()\s*(?:19[5-9]\d|20[0-4]\d)$", re.I)


def listing_in(text: str, name: str, code: str | None) -> str | None:
    """A Hong Kong stock code printed close to the company's name. If the user gave a code, it has to be that one."""
    from ..agents.scope import hkex_code

    words = company_words(name)
    for match in _LISTED.finditer(text):
        found = hkex_code(match.group(1) or match.group(2))
        if match.group(1) and _A_YEAR.search(match.group(0)):
            continue  # "Listed on the Hong Kong Stock Exchange in 2007" isn't a stock code
        near = text[max(0, match.start() - 160): match.end() + 60]
        if found and words and words <= company_words(near) and (code is None or found == code):
            return found
    return None


@dataclass
class Listing:
    code: str | None = None
    evidence: str | None = None
    problems: list[str] = field(default_factory=list)  # What couldn't be checked. Without a code, the listing is then unknown, not absent
    mentioned: bool = False  # The company's SEC filings name the Hong Kong exchange


def _exhibit_shows(services: "Services", hit: dict[str, Any], cik: int, name: str, code: str | None) -> str | None:
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{hit['accession'].replace('-', '')}/{hit['file']}"
    return listing_in(" ".join(html_blocks(services.edgar.download(url))[:40]), name, code)


def subsidiary_list(services: "Services", name: str, cik: int, as_of: date) -> tuple[dict[str, Any], str | None] | None:
    """The newest list of subsidiaries in the SEC filings of a group that names this company, and the place that the list gives for it."""
    if '"' in name:
        return None
    hits = twice(lambda: services.edgar.full_text(cik, f'"{name}"', "", date(2001, 1, 1), as_of))
    lists = sorted((hit for hit in hits if hit["file_type"].startswith(("EX-21", "EX-8"))), key=lambda hit: hit["filed"], reverse=True)  # EX-8 is the list in a 20-F
    for hit in lists[:3]:
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{hit['accession'].replace('-', '')}/{hit['file']}"
        rows = [row for block in html_blocks(twice(lambda: services.edgar.download(url))) for row in block.split("\n")]
        if row := next((match for row in rows if (match := re.match(rf"\W*{re.escape(name)}\W*\|\W*(?:the )?([^|]+)", row, re.I))), None):
            return hit, row[1].strip()
    return None


def hong_kong_arm(services: "Services", name: str, group: Company, as_of: date) -> str | None:
    """Proof that `name` is a Hong Kong company of `group`, from the group's own list of subsidiaries. None if no list says so.

    Seen live: "Prenetics Limited" has no public record of its own. Its Cayman parent was found instead, and the case was refused."""
    found = subsidiary_list(services, name, int(group.cik), as_of) if group.cik else None
    if found is None or not (found[1] or "").casefold().startswith("hong kong"):
        return None
    return f"A Hong Kong company of {group.legal_name}, in the list of subsidiaries that it filed with the SEC on {found[0]['filed']}"


def _announcements(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted((hit for hit in hits if hit["file_type"].startswith("EX-99")), key=lambda hit: hit["filed"], reverse=True)


def hong_kong_listing(services: "Services", name: str, code: str | None, cik: str | None, as_of: date, *, web: bool = True) -> Listing:
    """The stock code and where it was seen: the company's own SEC announcements, then a web search. One failing source doesn't stop the others."""
    listing = Listing()
    if cik:
        try:
            hits = twice(lambda: services.edgar.full_text(int(cik), '"HKEX" OR "Hong Kong Stock Exchange"', FORMS, as_of - timedelta(days=500), as_of))
        except ServiceError as error:
            hits = []
            listing.problems.append(str(error))
        listing.mentioned = bool(hits)
        for hit in _announcements(hits)[:3]:
            try:
                found = twice(lambda: _exhibit_shows(services, hit, int(cik), name, code))
            except (ServiceError, Unreadable) as error:
                listing.problems.append(str(error))
                continue
            if found:
                return replace(listing, code=found, evidence=f"Listed on HKEX as {found}, stated in the company's SEC filing of {hit['filed']}")
    if web:
        try:
            for hit in twice(lambda: services.search.search(f"{name} {code or ''} Hong Kong Stock Exchange stock code".replace("  ", " "), news=False, as_of=as_of)):
                if found := listing_in(f"{hit.title} {hit.extract}", name, code):
                    return replace(listing, code=found, evidence=f"Listed on HKEX as {found}, seen at {urlsplit(hit.url).hostname}")
        except ServiceError as error:
            listing.problems.append(str(error))
    return listing


# ------------------------------------------------------------------ the lookup on the New case screen
@lru_cache(maxsize=1)
def own_list() -> list[dict[str, Any]]:
    """Large companies listed in Hong Kong. Each row was checked, as the file says."""
    return load_yaml(CONFIG / "hk_listed.yaml")["companies"] or []


_SAME_WORD = {"ltd": "limited", "corp": "corporation", "inc": "incorporated", "co": "company", "holding": "holdings"}


def _words(name: str) -> list[str]:
    words = [_SAME_WORD.get(word, word) for word in re.sub(r"[^\w\s&]", "", name.casefold()).split()]
    return words[1:] if words[:1] == ["the"] and len(words) > 1 else words


def fits(typed: str, name: str) -> bool:
    """True if the typed words can be the start of this name ("CK Hut"), or are whole words of it ("Hutchison"). Never the other way round:
    a company called "Apple" isn't proof of "Apple Bank"."""
    asked, words = _words(typed), _words(name)
    if not asked:
        return False
    if len(asked) <= len(words) and words[:len(asked) - 1] == asked[:-1] and words[len(asked) - 1].startswith(asked[-1]):
        return True
    core = company_words(typed)
    return bool(core) and core <= company_words(name)


_FORM = {"limited", "corporation", "incorporated", "company", "plc"}  # What OpenFIGI leaves out at the end of a name


def printed_as(short: str, legal: str) -> bool:
    """True if OpenFIGI's short name is this company's: "HAIDILAO INTERNATIONAL HOLDI" is Haidilao International Holding Ltd. Never another company of
    the same group: "XIAOMI CORP" isn't Xiaomi Limited, and "TENCENT HOLDINGS LTD" isn't Tencent Limited."""
    printed, words = _words(short), _words(legal)
    if not printed or len(printed) > len(words) or printed[:-1] != words[:len(printed) - 1]:
        return False
    last, whole = printed[-1], words[len(printed) - 1]
    if not set(words[len(printed):]) <= (_FORM if last == whole else _FORM | {"group", "holdings"}):  # Nothing after a cut is printed
        return False
    return last == whole or (len(printed) > 1 and len(short) >= 15 and whole.startswith(last))  # Only a long name is cut off in a word


@dataclass
class Found:
    company: Company
    sources: list[str] = field(default_factory=list)  # Plain names of the records, best first
    exchanges_known: bool = False  # Its SEC record was read, and its filings were searched for a Hong Kong listing
    listed_by: str | None = None  # The record that shows the Hong Kong listing
    names: list[str] = field(default_factory=list)  # Every name that GLEIF has for it


SEC, GLEIF, FIGI, OURS, SAVED = "its SEC filing", "the GLEIF company register", "OpenFIGI", "our own list of large Hong Kong companies", "your saved cases"


@dataclass
class LookupResult:
    found: list[Found]
    problems: list[str]


class _Board:
    """Collects what each source finds, as soon as it is found, so a slow source costs only its own part."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._found: dict[str, Found] = {}
        self._problems: list[str] = []
        self._listed: dict[str, Listed] = {}  # Stock codes from OpenFIGI
        self.resolved = False  # OpenFIGI knew the typed stock code, and GLEIF was asked about that company

    def put_listed(self, listed: Listed) -> None:
        with self._lock:
            self._listed[listed.code] = listed

    def listed(self) -> list[Listed]:
        with self._lock:
            return [*self._listed.values()]

    def put(self, key: str, found: Found) -> None:
        with self._lock:
            self._found[key] = found

    def problem(self, text: str) -> None:
        with self._lock:
            self._problems.append(text)

    def has_code(self, code: str) -> bool:
        with self._lock:
            return any(found.company.stock_code == code for found in self._found.values())

    def take(self) -> tuple[list[Found], list[str]]:
        with self._lock:
            return [replace(found) for found in self._found.values()], list(dict.fromkeys(self._problems))


def _listed(company: Company, code: str, evidence: str) -> Company:
    return company.model_copy(update={"listed_on_hkex": True, "stock_code": code, "scope_evidence": ". ".join(text for text in (evidence, company.scope_evidence) if text)})


def _own(row: dict[str, Any]) -> Found:
    from ..agents.scope import hkex_code

    code = hkex_code(str(row["code"]))
    company = Company(legal_name=row["name"], lei=row.get("lei"), place_of_registration=row["place"], hong_kong_incorporated=row["place"] == "Hong Kong", scope_evidence=f"GLEIF records its place of registration as {row['place']}" if row.get("lei") else None)
    return Found(_listed(company, code, f"Listed on HKEX as {code}, from {OURS}"), [OURS], listed_by=OURS)


def owner_of(code: str | None) -> Company | None:
    """The large company that our own checked list has under this Hong Kong stock code."""
    from ..agents.scope import hkex_code

    row = next((row for row in own_list() if code and hkex_code(str(row["code"])) == code), None)
    return _own(row).company if row else None


def can_hold(company: Company, code: str) -> bool:
    """False if our own list gives this code to another company. A live run read on a web page that 0700.HK was Tencent Music, and the report then doubted that the company was Tencent Holdings."""
    owner = owner_of(code)
    return owner is None or company_words(company.legal_name) <= company_words(owner.legal_name)


def with_codes(found: list[Found], listed: Iterable[Listed], name: str | None, code: str | None) -> list[Found]:
    """Adds OpenFIGI's stock codes to the companies they belong to. A listed company that no register gave is a row of its own."""
    found = list(found)
    for each in listed:
        if not can_hold(Company(legal_name=each.name), each.code) or any(item.company.stock_code == each.code for item in found):
            continue  # A stock code belongs to one company, and a surer record already has it
        same = [index for index, item in enumerate(found) if any(printed_as(each.name, known) for known in (item.company.legal_name, *item.names))]
        if any(found[index].company.stock_code for index in same):
            continue  # Our own list or its SEC filing already has the code, and they are surer
        placed = False
        for source in {found[index].sources[0] for index in same}:
            places = [index for index in same if found[index].sources[0] == source]
            exact = [index for index in places if _words(each.name) == _words(found[index].company.legal_name)]
            if len(exact or places) == 1:
                index, placed = (exact or places)[0], True
                item = found[index]
                found[index] = replace(item, company=_listed(item.company, each.code, f"Listed on HKEX as {each.code}, stated by OpenFIGI"), sources=[*item.sources, FIGI], listed_by=FIGI)
        if not placed and (each.code == code or (name and fits(name, each.name))):
            shown = re.sub(r"\s+HOLD(?:IN?)?$", "", each.name)  # Cut off, so nobody can search for it
            found.append(Found(_listed(Company(legal_name=shown), each.code, f"Listed on HKEX as {each.code}, stated by OpenFIGI"), [FIGI], listed_by=FIGI))
    return found


def _from_list(services: "Services", name: str) -> list[Listed]:
    """Companies in the kept list whose name starts with the typed words, or has them. The closest first."""
    wanted = company_words(name)
    fitting = [each for each in services.figi.everyone() if fits(name, each.name)]
    return sorted(fitting, key=lambda each: (len(company_words(each.name) ^ wanted), len(each.name)))[:_FROM_LIST]


def suggest(services: "Services", name: str) -> list[Found]:
    """Companies listed in Hong Kong for a name that is still being typed. Only from this computer, so it takes a few milliseconds. confirm() adds the rest."""
    services.figi.keep_list_fresh()
    ours = [_own(row) for row in own_list() if any(fits(name, known) for known in (row["name"], *row.get("also", [])))]
    codes = {found.company.stock_code for found in ours}
    kept = [Found(_listed(Company(legal_name=each.name), each.code, f"Listed on HKEX as {each.code}, stated by OpenFIGI"), [FIGI], listed_by=FIGI)
            for each in services.figi.everyone() if each.code not in codes and fits(name, each.name)]
    wanted, first = company_words(name), (_words(name) or [""])[0]
    return sorted([*ours, *kept], key=lambda item: (not _words(item.company.legal_name)[0].startswith(first), len(company_words(item.company.legal_name) ^ wanted), len(item.company.legal_name)))[:MOST]


def confirm(services: "Services", code: str, today: date, seconds: float = SECONDS) -> LookupResult:
    """Everything about the one company that was chosen: its stock code from OpenFIGI, and at the same time its official name and its SEC number, which the
    research needs. Nothing is found if OpenFIGI answers that the code is gone."""
    board, own = _Board(), owner_of(code)
    kept = next((each for each in services.figi.everyone() if each.code == code), None)
    gone = threading.Event()

    def records(listed: Listed) -> None:
        def official() -> None:
            for company, names in twice(lambda: services.gleif.near_home(_for_gleif(listed.name))):
                if any(printed_as(listed.name, each) for each in names):
                    board.put(f"gleif {company.lei}", Found(company, [GLEIF], names=names))

        def filer() -> None:
            for cik, title in twice(lambda: _names_at_the_sec(services, listed.name)):
                if printed_as(listed.name, title) or _words(title) == _words(listed.name):
                    board.put(f"sec {cik}", Found(twice(lambda cik=cik, title=title: from_edgar(services, cik, title)), [SEC]))
        parts = [threading.Thread(target=_together, args=([task], board, source), name="lookup", daemon=True) for source, task in (("GLEIF", official), ("SEC EDGAR", filer)) if not (own and task is official)]
        for part in parts:
            part.start()
        for part in parts:
            part.join()

    def stock_code() -> None:
        try:
            listed = twice(lambda: services.figi.coded(code))
        except ServiceError:
            if kept is None:
                raise
            return  # The kept list came from OpenFIGI too
        if listed is None:
            gone.set()
            return
        board.put_listed(listed)
        if kept is None:
            records(listed)

    tasks: list[tuple[str, Callable[[], None]]] = []
    if own:
        board.put(f"own {code}", _own(next(row for row in own_list() if _own(row).company.stock_code == code)))
        tasks = [("SEC EDGAR", lambda: records(Listed(code, own.legal_name)))]
    else:
        tasks = [("OpenFIGI", stock_code), *([("GLEIF", lambda: records(kept))] if kept else [])]
    running = [threading.Thread(target=_together, args=([task], board, source), name="lookup", daemon=True) for source, task in tasks]
    end = time.monotonic() + seconds
    for thread in running:
        thread.start()
    for (source, _), thread in zip(tasks, running):
        # The kept list has the code already, so OpenFIGI only gets a moment to say that it changed. The other records are worth waiting for
        thread.join(max(0.0, (end - seconds + min(seconds, _A_MOMENT) if kept and source == "OpenFIGI" else end) - time.monotonic()))
    late = any(thread.is_alive() for (source, _), thread in zip(tasks, running) if not (kept and source == "OpenFIGI"))
    found, problems = board.take()
    if gone.is_set():
        return LookupResult([], [])
    listed = board.listed() or ([kept] if kept and not own else [])
    matches = [item for item in join(with_codes(found, listed, None, code)) if item.company.stock_code == code]
    return LookupResult(matches[:1], [*problems, *(["Some public records were too slow to answer"] if late else [])])


def _for_gleif(name: str) -> str:
    """GLEIF looks for whole words, and OpenFIGI writes LTD for LIMITED, or cuts the last word off."""
    return re.sub(r"(?:\s+(?:LTD|LIMITED|CO|CORP|INC|PLC|HOLDI?N?))+$", "", name)


def _look_in_edgar(services: "Services", board: _Board, companies: list[tuple[int, str]], today: date) -> None:
    def one(cik: int, title: str) -> None:
        company = twice(lambda: from_edgar(services, cik, title))
        board.put(f"sec {cik}", Found(company, [SEC]))
        listing = hong_kong_listing(services, title, None, str(cik), today, web=False)
        if listing.code:
            board.put(f"sec {cik}", Found(_listed(company, listing.code, listing.evidence), [SEC], True, SEC))
        elif listing.problems:
            board.problem("SEC EDGAR didn't answer, so a listing in Hong Kong may be missing")
        else:
            board.put(f"sec {cik}", Found(company, [SEC], exchanges_known=not listing.mentioned))
    _together([lambda cik=cik, title=title: one(cik, title) for cik, title in companies], board, "SEC EDGAR")


def _names_at_the_sec(services: "Services", name: str) -> list[tuple[int, str]]:
    """Companies whose SEC name starts with the typed words, or whose ticker they are. Shortest first."""
    seen: dict[int, str] = {}
    for cik, title, ticker in services.edgar.names():
        if cik not in seen and (fits(name, title) or ticker.casefold() == name.strip().casefold()):
            seen[cik] = title
    wanted = company_words(name)
    return sorted(seen.items(), key=lambda row: (len(company_words(row[1]) ^ wanted), len(row[1])))[:_SEC_COMPANIES]


def _look_for_code(services: "Services", board: _Board, code: str, today: date) -> None:
    """Companies whose own SEC announcement prints this Hong Kong stock code beside their name, before any other code."""
    digits = code.split(".")[0].lstrip("0")
    forms = [f'"{label} {number}"' for number in dict.fromkeys((digits, digits.zfill(4), digits.zfill(5))) for label in ("HKEX:", "SEHK:", "stock code:")]
    hits = twice(lambda: services.edgar.full_text(None, " OR ".join(forms), FORMS, today - timedelta(days=500), today))
    newest: dict[tuple[str, str], dict[str, Any]] = {}
    for hit in _announcements(hits):
        for company in zip(hit.get("ciks") or [], hit.get("companies") or []):
            newest.setdefault(company, hit)

    def one(cik: str, title: str, hit: dict[str, Any]) -> None:
        # Others can name this code too: "Tencent (HKEX: 700)" stands in many companies' news. So the first code beside its own name counts.
        if twice(lambda: _exhibit_shows(services, hit, int(cik), title, None)) == code:
            company = twice(lambda: from_edgar(services, int(cik), title))
            board.put(f"sec {int(cik)}", Found(_listed(company, code, f"Listed on HKEX as {code}, stated in the company's SEC filing of {hit['filed']}"), [SEC], True, SEC))
    _together([lambda cik=cik, title=title, hit=hit: one(cik, title, hit) for (cik, title), hit in list(newest.items())[:4]], board, "SEC EDGAR")


def _together(tasks: list[Callable[[], None]], board: _Board, source: str) -> None:
    """Runs tasks at the same time and waits for all of them. A failing service becomes a plain note."""
    def guarded(task: Callable[[], None]) -> None:
        try:
            task()
        except Exception:  # noqa: BLE001 - one source must never end the lookup, whatever it sent back
            board.problem(f"{source} didn't answer")
    threads = [threading.Thread(target=guarded, args=(task,), name="lookup", daemon=True) for task in tasks]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def look_up(services: "Services", name: str | None, code: str | None, today: date, seconds: float = SECONDS) -> LookupResult:
    """Public records only. `code` is a checked Hong Kong stock code such as 9698.HK. Never uses a paid service."""
    board = _Board()
    rows = [row for row in own_list() if (name and any(fits(name, known) for known in (row["name"], *row.get("also", [])))) or (code and _own(row).company.stock_code == code)]
    for row in rows:
        board.put(f"own {row['code']}", _own(row))
    known_by_code = next((row["name"] for row in rows if code and _own(row).company.stock_code == code), None)
    wanted = name or known_by_code

    def gleif(find: Callable[[str], list[tuple[Company, list[str]]]]) -> Callable[[], None]:
        def run() -> None:
            for company, names in twice(lambda: find(wanted)):
                if any(fits(wanted, each) for each in names):
                    board.put(f"gleif {company.lei}", Found(company, [GLEIF], names=names))
        return run

    def by_name() -> None:
        _look_in_edgar(services, board, twice(lambda: _names_at_the_sec(services, wanted)), today)

    def by_code() -> None:
        _look_for_code(services, board, code, today)

    def official(listed: Listed) -> None:
        """GLEIF's record of a company that OpenFIGI named."""
        for company, names in twice(lambda: services.gleif.near_home(_for_gleif(listed.name))):
            if any(printed_as(listed.name, each) for each in names):
                board.put(f"gleif {company.lei}", Found(company, [GLEIF], names=names))

    def figi_by_name() -> None:
        for listed in twice(lambda: services.figi.named(wanted)):
            board.put_listed(listed)

    def figi_by_code() -> None:
        listed = next((each for each in services.figi.everyone() if each.code == code), None) or twice(lambda: services.figi.coded(code))
        if listed is None:
            return
        board.put_listed(listed)
        if not wanted:
            try:
                official(listed)
            except ServiceError:
                board.problem("GLEIF didn't answer")
        board.resolved = True

    def answered() -> bool:
        """Only one company has a stock code, so the rest needn't be waited for."""
        return bool(code and not wanted and (board.has_code(code) or board.resolved))

    tasks = [("GLEIF", gleif(services.gleif.suggest)), ("GLEIF", gleif(services.gleif.near_home)), ("SEC EDGAR", by_name)] if wanted else []
    services.figi.keep_list_fresh()
    kept = _from_list(services, wanted) if wanted else []
    for listed in kept:
        board.put_listed(listed)
    if wanted and not kept:
        tasks.append(("OpenFIGI", figi_by_name))  # A company that was listed after the list was read, or there is no list yet
    # The two closest ones of a partly typed name. GLEIF finds a whole word by itself
    half_typed = [listed for listed in kept if not company_words(wanted) <= company_words(listed.name) and not owner_of(listed.code)][:2]
    tasks += [("GLEIF", lambda listed=listed: official(listed)) for listed in half_typed]
    if code and not known_by_code:
        tasks += [("SEC EDGAR", by_code), ("OpenFIGI", figi_by_code)]
    waiting = [(source, threading.Thread(target=_together, args=([task], board, source), name="lookup", daemon=True)) for source, task in tasks]
    end = time.monotonic() + seconds
    for _, thread in waiting:
        thread.start()
    while any(thread.is_alive() for _, thread in waiting) and time.monotonic() < end and not answered():
        time.sleep(0.02)
    for source, thread in waiting:
        if answered():
            break
        if thread.is_alive():
            board.problem(f"{source} was too slow to answer")
    found, problems = board.take()
    return LookupResult(join(with_codes(found, board.listed(), name, code)), problems)


def join(found: list[Found]) -> list[Found]:
    """One row for each company. If two registers disagree about its place or its identifiers, both rows stay."""
    joined: list[Found] = []
    for one in sorted(found, key=lambda item: item.sources[0] in (SEC, FIGI)):  # These often have a name in capital letters
        def same(other: Found) -> bool:
            by_lei = bool(one.company.lei and one.company.lei == other.company.lei)
            by_code = bool(one.company.stock_code and one.company.stock_code == other.company.stock_code and company_words(one.company.legal_name) == company_words(other.company.legal_name))
            return by_lei or by_code or (same_record(one.company, other.company) and not _clash(one.company, other.company, ("place_of_registration", "stock_code")))
        places = [index for index, other in enumerate(joined) if same(other)]
        # "Tencent Limited" and "Tencent Holdings Limited" are two companies, so the whole name decides between them.
        exact = [index for index in places if joined[index].company.lei == one.company.lei or _words(joined[index].company.legal_name) == _words(one.company.legal_name)]
        if exact or len(places) == 1:
            index = (exact or places)[0]
            other = joined[index]
            joined[index] = Found(fill_in(other.company, one.company), list(dict.fromkeys([*other.sources, *one.sources])), other.exchanges_known or one.exchanges_known,
                                  SEC if SEC in (one.listed_by, other.listed_by) else other.listed_by or one.listed_by)
        else:
            joined.append(one)
    return joined


def scope_of(found: Found) -> bool | None:
    """True: listed on HKEX or registered in Hong Kong. False only if its SEC filings were searched and never name the exchange."""
    from ..agents.scope import in_scope

    if in_scope(found.company.model_copy(update={"confirmed_by_user": False})):
        return True
    return False if found.exchanges_known else None


def proof(found: Found) -> str:
    """Where the company was found, in plain words."""
    company, scope = found.company, scope_of(found)
    where, place = found.listed_by or (SEC if scope is False else found.sources[0]), company.place_of_registration
    if place and (place.endswith("Islands") or place in ("Netherlands", "United Kingdom", "Philippines", "Bahamas", "United Arab Emirates", "Isle of Man")):
        place = f"the {place}"
    if company.listed_on_hkex and company.stock_code:
        first = f"Listed in Hong Kong as {company.stock_code.split('.')[0].lstrip('0').zfill(4)}"
        return f"{first}. {'Known from' if where == SAVED else 'From' if where == OURS else 'Found in'} {where}."
    if scope:
        return f"Registered in Hong Kong. Found in {where}."
    if scope is False:
        return f"Not listed in Hong Kong{f', and registered in {place}' if place else ''}. Found in {where}."
    return f"{f'Registered in {place}. ' if place else ''}Found in {where}. We couldn't check whether it's listed in Hong Kong."


_NEAR = ("Hong Kong", "Cayman Islands", "Bermuda", "China")  # Where most companies listed in Hong Kong are registered


def closest_first(found: list[Found], name: str | None, code: str | None) -> list[Found]:
    """In-scope companies first. Then the one with the typed stock code, the exact name, a listed company, and the fewest extra words."""
    def order(item: Found) -> tuple:
        words, wanted = company_words(item.company.legal_name), company_words(name or "")
        scope = scope_of(item)
        return (scope is not True, code is not None and item.company.stock_code != code, _words(item.company.legal_name) != _words(name or ""), not item.company.listed_on_hkex, words != wanted, item.company.place_of_registration not in _NEAR,
                scope is False, not item.company.cik, len(words ^ wanted), len(item.company.legal_name), item.company.legal_name)
    exact = lambda item: bool(name) and company_words(item.company.legal_name) == company_words(name)  # noqa: E731
    if code and any(item.company.stock_code == code for item in found):  # A stock code belongs to one company
        found = [item for item in found if item.company.stock_code == code]
    if any(exact(item) and scope_of(item) for item in found):  # "GDS" is GDS Holdings here. A French "GDS Elec" only makes the choice harder
        found = [item for item in found if exact(item) or scope_of(item)]
    elif any(scope_of(item) for item in found):  # "Lipp" is Lippo here, not one of the companies in Europe. One with that exact name stays if its records say more
        found = [item for item in found if scope_of(item) or (exact(item) and (scope_of(item) is False or item.company.place_of_registration in _NEAR))]
    ranked = sorted(found, key=order)
    # The company with exactly the typed name is always among the choices, even below many subsidiaries registered in Hong Kong.
    best = next((item for item in ranked if exact(item)), None)
    return ranked[:MOST] if best is None or best in ranked[:MOST] else [*ranked[:MOST - 1], best]
