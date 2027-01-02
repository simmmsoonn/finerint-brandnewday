"""SEC EDGAR, GLEIF and Tavily. Keys are read from settings and never appear in an error or a log."""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

import httpx

from ..data.net import QuotaUsed, RateLimit, ServiceError, blocked_site, tls
from ..data.reader import to_date
from ..rules.figures import company_words, similar_company
from ..schemas import Company
from ..settings import CONFIG, config, load_yaml, secrets


@lru_cache(maxsize=1)
def _places() -> dict[str, dict[str, str]]:
    return load_yaml(CONFIG / "places.yaml")


def place_name(code: str | None) -> str | None:
    """'Cayman Islands' from GLEIF's 'KY', and 'California, United States' from 'US-CA'."""
    if not code:
        return None
    country, _, part = code.partition("-")
    name = _places()["countries"].get(country, country)
    state = _places()["us_states"].get(part) if country == "US" else None
    return f"{state}, {name}" if state else name


def sec_place_name(text: str | None) -> str | None:
    """The SEC writes out foreign places, and gives two letters for a US state. Its DE is Delaware, not Germany."""
    text, places = (text or "").strip(), _places()
    return f"{places['us_states'][text]}, {places['countries']['US']}" if text in places["us_states"] else places["sec_names"].get(text, text) or None


def _get(client: httpx.Client, url: str, **options: Any) -> httpx.Response:
    try:
        reply = client.get(url, **options)
    except httpx.HTTPError as error:
        raise ServiceError(f"{httpx.URL(url).host} didn't answer ({type(error).__name__})") from None
    if reply.status_code != 200:
        raise ServiceError(f"{httpx.URL(url).host} answered with HTTP {reply.status_code}")
    return reply


def _data(reply: httpx.Response, **options: Any) -> Any:
    """The JSON of an answer. A maintenance page with HTTP 200 is a failed service, not a fault of ours."""
    try:
        return json.loads(reply.text, **options)
    except ValueError:
        raise ServiceError(f"{reply.url.host} sent something other than data") from None


# ------------------------------------------------------------------ SEC EDGAR
@dataclass(frozen=True)
class Filing:
    cik: int
    form: str
    filed: date
    period: date | None
    accession: str
    main_document: str
    description: str = ""

    @property
    def folder(self) -> str:
        return f"https://www.sec.gov/Archives/edgar/data/{self.cik}/{self.accession.replace('-', '')}"


ANNUAL_FORMS = ("20-F", "20-F/A", "10-K", "10-K/A", "40-F")
FILE_LIMIT = config()["limits"]["filing_mb"] * 1024 * 1024


class Edgar:
    """At most 10 requests a second in total, always with the team's contact email."""

    _limit = RateLimit(min(10, config()["limits"]["edgar_requests_per_second"]))

    def __init__(self, client: httpx.Client | None = None):
        self._client = client
        self._names: list[tuple[int, str, str]] | None = None
        self._lock = threading.Lock()

    def _open(self) -> httpx.Client:
        with self._lock:
            if self._client is None:
                email = secrets().sec_contact_email
                if not email:
                    raise ServiceError("SEC_CONTACT_EMAIL is missing, and SEC EDGAR refuses requests without it")
                self._client = httpx.Client(headers={"User-Agent": f"Finerint Research {email}", "Accept-Encoding": "gzip, deflate"}, verify=tls(), timeout=60, follow_redirects=True)
            return self._client

    def get(self, url: str, **options: Any) -> httpx.Response:
        if httpx.URL(url).host not in ("www.sec.gov", "data.sec.gov", "efts.sec.gov"):
            raise ServiceError("Only SEC EDGAR addresses are read here")
        self._limit.wait()
        return _get(self._open(), url, **options)

    def json(self, url: str, **options: Any) -> Any:
        return _data(self.get(url, **options), parse_float=Decimal)

    def names(self) -> list[tuple[int, str, str]]:
        if self._names is None:
            self._names = [(row["cik_str"], row["title"], row["ticker"]) for row in self.json("https://www.sec.gov/files/company_tickers.json").values()]
        return self._names

    def find(self, name: str) -> list[tuple[int, str, str]]:
        """Companies whose name matches, closest first, one row for each CIK."""
        wanted, seen, found = company_words(name), set(), []
        for cik, title, ticker in self.names():
            if cik not in seen and (similar_company(title, name) or ticker.casefold() == name.strip().casefold()):
                seen.add(cik)
                found.append((cik, title, ticker))
        return sorted(found, key=lambda row: len(company_words(row[1]) ^ wanted))[:5]

    def profile(self, cik: int) -> dict[str, Any]:
        return self.json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")

    def filings(self, cik: int, as_of: date) -> list[Filing]:
        """Every filing up to the cut-off date, newest first."""
        profile = self.profile(cik)
        blocks = [profile["filings"]["recent"]]
        if blocks[0]["filingDate"] and to_date(blocks[0]["filingDate"][-1]) and to_date(blocks[0]["filingDate"][-1]) > as_of - timedelta(days=550):
            blocks += [self.json(f"https://data.sec.gov/submissions/{part['name']}") for part in profile["filings"].get("files", [])[:4]]
        rows = [Filing(cik, form, to_date(filed), to_date(period), accession, document, description or "") for block in blocks for form, filed, period, accession, document, description
                in zip(block["form"], block["filingDate"], block["reportDate"], block["accessionNumber"], block["primaryDocument"], block["primaryDocDescription"])]
        return [filing for filing in rows if filing.filed and filing.filed <= as_of]

    def files(self, filing: Filing) -> list[str]:
        return [item["name"] for item in self.json(f"{filing.folder}/index.json")["directory"]["item"]]

    def download(self, url: str) -> bytes:
        content = self.get(url).content
        if len(content) > FILE_LIMIT:
            raise ServiceError("This filing is too large")
        return content

    def full_text(self, cik: int | None, words: str, forms: str, start: date, end: date) -> list[dict[str, Any]]:
        """Full-text search. Each hit names the exact exhibit. Without a CIK it searches every company's filings."""
        only = {"ciks": f"{cik:010d}"} if cik is not None else {}
        ask = lambda: self.json("https://efts.sec.gov/LATEST/search-index", params={"q": words, **only, "forms": forms, "dateRange": "custom", "startdt": start.isoformat(), "enddt": end.isoformat()})  # noqa: E731
        try:
            reply = ask()
        except ServiceError:  # The first call for new words often gives HTTP 500, and the next one works
            time.sleep(0.3)
            reply = ask()
        hits = []
        for hit in reply["hits"]["hits"]:
            accession, _, name = hit["_id"].partition(":")
            source = hit["_source"]
            hits.append({"accession": accession, "file": name, "form": source["form"], "filed": source["file_date"], "file_type": source.get("file_type") or "", "period": source.get("period_ending"),
                         "description": source.get("file_description") or "", "ciks": source.get("ciks") or [], "companies": [re.sub(r"\s*\((?:CIK )?[^()]*\)", "", name).strip() for name in source.get("display_names") or []]})
        return hits

    def reported_figures(self, cik: int) -> dict[str, Any]:
        return self.json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")


# ------------------------------------------------------------------ GLEIF
def _gleif_company(record: dict[str, Any], name: str | None = None) -> Company:
    entity = record["attributes"]["entity"]
    place = entity.get("jurisdiction")
    return Company(legal_name=name or entity["legalName"]["name"], lei=record["id"], registration_number=entity.get("registeredAs"), place_of_registration=place_name(place),
                   hong_kong_incorporated=place == "HK" if place else None, scope_evidence=f"GLEIF records its place of registration as {place_name(place)}" if place else None)


def _with_names(record: dict[str, Any]) -> tuple[Company, list[str]]:
    """The company under its English name if it has one, because its filings and the news are read in English. Tencent's record is in Chinese."""
    entity = record["attributes"]["entity"]
    legal, others = entity["legalName"]["name"], [*(entity.get("otherNames") or []), *(entity.get("transliteratedOtherNames") or [])]
    english = next((other["name"] for other in others if other.get("type") in ("ALTERNATIVE_LANGUAGE_LEGAL_NAME", "PREFERRED_ASCII_TRANSLITERATED_LEGAL_NAME") and other["name"].isascii()), None)
    shown = legal if re.search(r"[A-Za-z]{2}", legal) or not english else english
    return _gleif_company(record, shown), [legal, *(other["name"] for other in others if other.get("type") != "PREVIOUS_LEGAL_NAME")]


class Gleif:
    def __init__(self, client: httpx.Client | None = None):
        self._client = client
        self._typing: httpx.Client | None = None
        self._lock = threading.Lock()

    def find(self, name: str) -> list[Company]:
        client = self._client or httpx.Client(verify=tls(), timeout=25, headers={"Accept": "application/vnd.api+json"})
        try:
            found: dict[str, Company] = {}
            for field in ("entity.legalName", "entity.names"):
                reply = _data(_get(client, "https://api.gleif.org/api/v1/lei-records", params={f"filter[{field}]": name, "page[size]": "6"}))
                for record in reply.get("data", []):
                    entity = record["attributes"]["entity"]
                    if not similar_company(entity["legalName"]["name"], name) and not any(similar_company(other["name"], name) for other in entity.get("otherNames") or []):
                        continue
                    found[record["id"]] = _gleif_company(record)
                if found:
                    break
            return list(found.values())[:5]
        finally:
            if self._client is None:
                client.close()

    def _kept_open(self) -> httpx.Client:
        """One connection for the lookups while someone types. Opening a new one each time costs up to a second."""
        with self._lock:
            if self._client is None and self._typing is None:
                self._typing = httpx.Client(verify=tls(), timeout=10, headers={"Accept": "application/vnd.api+json"})
            return self._client or self._typing

    def suggest(self, name: str) -> list[tuple[Company, list[str]]]:
        """For a name that is still being typed: active companies, each with every name that GLEIF has for it. The caller checks that a name fits."""
        client = self._kept_open()
        plain = {"filter[entity.status]": "ACTIVE", "filter[entity.category]": "GENERAL"}
        offered = _data(_get(client, "https://api.gleif.org/api/v1/autocompletions", params={"field": "fulltext", "q": name})).get("data", [])
        leis = [link["id"] for row in offered if (link := ((row.get("relationships") or {}).get("lei-records") or {}).get("data"))]
        records = _data(_get(client, "https://api.gleif.org/api/v1/lei-records", params={"filter[lei]": ",".join(dict.fromkeys(leis)), **plain, "page[size]": "20"})).get("data", []) if leis else []
        return [_with_names(record) for record in records]

    def near_home(self, name: str) -> list[tuple[Company, list[str]]]:
        """The same, by whole words, only in the places where most companies listed in Hong Kong are registered. "GDS" alone matches 56 companies worldwide."""
        client = self._kept_open()
        reply = _data(_get(client, "https://api.gleif.org/api/v1/lei-records", params={"filter[entity.names]": name, "filter[entity.jurisdiction]": "HK,KY,BM,CN", "filter[entity.status]": "ACTIVE", "filter[entity.category]": "GENERAL", "page[size]": "20"}))
        return [_with_names(record) for record in reply.get("data", [])]

    def parent(self, lei: str) -> str | None:
        client = self._client or httpx.Client(verify=tls(), timeout=25)
        try:
            reply = client.get(f"https://api.gleif.org/api/v1/lei-records/{lei}/ultimate-parent")
            return reply.json()["data"]["attributes"]["entity"]["legalName"]["name"] if reply.status_code == 200 else None
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return None
        finally:
            if self._client is None:
                client.close()


# ------------------------------------------------------------------ Wikidata
class Wikidata:
    """A company's own website from Wikidata, a free public database: https://www.wikidata.org/wiki/Wikidata:Data_access

    It is the second way to find the website, for when the web search finds nothing or has no credits left. Anyone can edit it, so a match needs the company's
    Hong Kong stock code or its LEI, and own_site.py also checks that the site is the company's. Only the company's name, code or LEI is sent."""
    on = True  # Tests turn it off, so they never ask the real service

    def __init__(self, client: httpx.Client | None = None):
        self._client = client
        self.on = self.on or client is not None

    def websites(self, name: str, code: str | None, lei: str | None) -> list[str]:
        """The official websites of the one company with this code or LEI, the preferred one first."""
        settings = config()["wikidata"]
        words = " ".join(word for word in re.findall(r"[^\W_]+", name) if word.casefold() in company_words(name))  # Wikidata's "Bank of East Asia" has no "Limited"
        asks = [f"haswbstatement:P1278={lei}"] * bool(lei and re.fullmatch(r"[A-Z0-9]{20}", lei)) + [f"haswbstatement:P414={settings['hong_kong_exchange']} {words}"] * bool(code and words)
        if not self.on or not asks:
            return []
        client = self._client or httpx.Client(verify=tls(), timeout=settings["timeout_seconds"], headers={"User-Agent": "due-diligence-student-project/1.0"})
        try:
            for ask in asks:
                found = _data(_get(client, settings["url"], params={"action": "query", "list": "search", "srsearch": ask, "srlimit": "5", "format": "json"}))
                if not (ids := [hit["title"] for hit in found.get("query", {}).get("search", [])]):
                    continue
                items = _data(_get(client, settings["url"], params={"action": "wbgetentities", "ids": "|".join(ids), "props": "claims", "format": "json"})).get("entities", {})
                for claims in (items.get(each, {}).get("claims", {}) for each in ids):
                    if (lei and lei in _values(claims, "P1278")) or (code and code in _hong_kong_codes(claims, settings["hong_kong_exchange"])):
                        return _values(claims, "P856")
            return []
        finally:
            if self._client is None:
                client.close()


def _stated(claims: dict[str, Any], what: str) -> list[dict[str, Any]]:
    """What Wikidata says now, the preferred first. Left out: what it marks as wrong, or as ended (P582)."""
    now = [claim for claim in claims.get(what, []) if claim.get("rank") != "deprecated" and "P582" not in claim.get("qualifiers", {})]
    return sorted(now, key=lambda claim: claim.get("rank") != "preferred")


def _value(snak: dict[str, Any]) -> Any:
    return snak.get("datavalue", {}).get("value")


def _values(claims: dict[str, Any], what: str) -> list[str]:
    return [value for claim in _stated(claims, what) if isinstance(value := _value(claim.get("mainsnak", {})), str)]


def _hong_kong_codes(claims: dict[str, Any], exchange: str) -> set[str]:
    """Written as 992, 0992 or 0992.HK. Each becomes 0992.HK."""
    listed = [claim for claim in _stated(claims, "P414") if (_value(claim.get("mainsnak", {})) or {}).get("id") == exchange]
    printed = [str(_value(snak) or "") for claim in listed for snak in claim.get("qualifiers", {}).get("P249", [])]
    return {f"{int(match[1]):04d}.HK" for text in printed if (match := re.fullmatch(r"\s*0*(\d{1,5})(?:\.HK)?\s*", text, re.I))}


# ------------------------------------------------------------------ Tavily
@dataclass(frozen=True)
class SearchHit:
    title: str
    url: str
    extract: str
    published: date | None


QUOTA = "Web search is unavailable, because the search service's plan has no credits left"


class Tavily:
    def __init__(self, client: httpx.Client | None = None):
        self._client = client
        self._resting_until = 0.0

    def search(self, query: str, *, news: bool, as_of: date, limit: int = 6, sites: list[str] | None = None) -> list[SearchHit]:
        key = secrets().tavily_api_key
        if not key and self._client is None:
            raise ServiceError("Web search isn't set up: TAVILY_API_KEY is missing")
        if time.monotonic() < self._resting_until:
            raise QuotaUsed(QUOTA)  # Without another call. It is tried again after half an hour
        settings = config()
        body: dict[str, Any] = {"query": query, "max_results": limit, "search_depth": settings["search_depth"], "topic": "news" if news else "general", "exclude_domains": [*settings["blocked_sites"], *settings["blocked_mirrors"], *settings["social_sites"]]}
        if sites:
            body["include_domains"] = sites
        if as_of < date.today():
            body["end_date"] = as_of.isoformat()
        if news:
            body["start_date"] = (as_of - timedelta(days=365)).isoformat()
        client = self._client or httpx.Client(verify=tls(), timeout=40)
        try:
            reply = client.post("https://api.tavily.com/search", json=body, headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as error:
            raise ServiceError(f"Web search didn't answer ({type(error).__name__})") from None
        finally:
            if self._client is None:
                client.close()
        if reply.status_code in (432, 433):
            self._resting_until = time.monotonic() + 1800
            raise QuotaUsed(QUOTA)
        if reply.status_code != 200:
            raise ServiceError(f"Web search answered with HTTP {reply.status_code}")
        cut = settings["limits"]["news_extract_characters"]
        hits = [SearchHit(row.get("title") or row["url"], row["url"], (row.get("content") or "")[:cut], to_date(row.get("published_date"))) for row in _data(reply).get("results", [])]
        # Never trust the service to respect the exclusions, or the cut-off date.
        return [hit for hit in hits if not blocked_site(hit.url) and (hit.published is None or hit.published <= as_of)]


_ID_NUMBER = re.compile(r"\b[A-Z]{1,2}\d{6}\(?[0-9A]\)?(?![0-9A-Za-z])")


def has_id_number(text: str) -> bool:
    """Hong Kong identity card numbers are never extracted (PRD section 6, rule 4)."""
    return bool(_ID_NUMBER.search(text))
