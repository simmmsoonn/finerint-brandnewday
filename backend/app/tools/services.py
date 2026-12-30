"""SEC EDGAR, GLEIF and Tavily. Keys are read from settings and never appear in an error or a log."""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx

from ..data.net import QuotaUsed, RateLimit, ServiceError, blocked_site, tls
from ..data.reader import to_date
from ..rules.figures import company_words, same_company
from ..schemas import Company
from ..settings import config, secrets


def _get(client: httpx.Client, url: str, **options: Any) -> httpx.Response:
    try:
        reply = client.get(url, **options)
    except httpx.HTTPError as error:
        raise ServiceError(f"{httpx.URL(url).host} didn't answer ({type(error).__name__})") from None
    if reply.status_code != 200:
        raise ServiceError(f"{httpx.URL(url).host} answered with HTTP {reply.status_code}")
    return reply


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
        return json.loads(self.get(url, **options).text, parse_float=Decimal)

    def names(self) -> list[tuple[int, str, str]]:
        if self._names is None:
            self._names = [(row["cik_str"], row["title"], row["ticker"]) for row in self.json("https://www.sec.gov/files/company_tickers.json").values()]
        return self._names

    def find(self, name: str) -> list[tuple[int, str, str]]:
        """Companies whose name matches, closest first, one row for each CIK."""
        wanted, seen, found = company_words(name), set(), []
        for cik, title, ticker in self.names():
            if cik not in seen and (same_company(title, name) or ticker.casefold() == name.strip().casefold()):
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

    def full_text(self, cik: int, words: str, forms: str, start: date, end: date) -> list[dict[str, Any]]:
        """Full-text search. Each hit names the exact exhibit."""
        reply = self.json("https://efts.sec.gov/LATEST/search-index", params={"q": words, "ciks": f"{cik:010d}", "forms": forms, "dateRange": "custom", "startdt": start.isoformat(), "enddt": end.isoformat()})
        hits = []
        for hit in reply["hits"]["hits"]:
            accession, _, name = hit["_id"].partition(":")
            source = hit["_source"]
            hits.append({"accession": accession, "file": name, "form": source["form"], "filed": source["file_date"], "file_type": source.get("file_type") or "", "period": source.get("period_ending"),
                         "description": source.get("file_description") or ""})
        return hits

    def reported_figures(self, cik: int) -> dict[str, Any]:
        return self.json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")


# ------------------------------------------------------------------ GLEIF
class Gleif:
    def __init__(self, client: httpx.Client | None = None):
        self._client = client

    def find(self, name: str) -> list[Company]:
        client = self._client or httpx.Client(verify=tls(), timeout=25, headers={"Accept": "application/vnd.api+json"})
        try:
            found: dict[str, Company] = {}
            for field in ("entity.legalName", "entity.names"):
                reply = _get(client, "https://api.gleif.org/api/v1/lei-records", params={f"filter[{field}]": name, "page[size]": "6"}).json()
                for record in reply.get("data", []):
                    entity = record["attributes"]["entity"]
                    if not same_company(entity["legalName"]["name"], name) and not any(same_company(other["name"], name) for other in entity.get("otherNames") or []):
                        continue
                    place = entity.get("jurisdiction")
                    found[record["id"]] = Company(legal_name=entity["legalName"]["name"], lei=record["id"], registration_number=entity.get("registeredAs"), place_of_registration="Hong Kong" if place == "HK" else place,
                                                  hong_kong_incorporated=place == "HK" if place else None, scope_evidence=f"GLEIF records its place of registration as {place}" if place else None)
                if found:
                    break
            return list(found.values())[:5]
        finally:
            if self._client is None:
                client.close()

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

    def search(self, query: str, *, news: bool, as_of: date, limit: int = 6) -> list[SearchHit]:
        key = secrets().tavily_api_key
        if not key and self._client is None:
            raise ServiceError("Web search isn't set up: TAVILY_API_KEY is missing")
        if time.monotonic() < self._resting_until:
            raise QuotaUsed(QUOTA)  # Without another call. It is tried again after half an hour
        settings = config()
        body: dict[str, Any] = {"query": query, "max_results": limit, "search_depth": settings["search_depth"], "topic": "news" if news else "general", "exclude_domains": [*settings["blocked_sites"], *settings["blocked_mirrors"], *settings["social_sites"]]}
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
        hits = [SearchHit(row.get("title") or row["url"], row["url"], (row.get("content") or "")[:cut], to_date(row.get("published_date"))) for row in reply.json().get("results", [])]
        # Never trust the service to respect the exclusions, or the cut-off date.
        return [hit for hit in hits if not blocked_site(hit.url) and (hit.published is None or hit.published <= as_of)]


_ID_NUMBER = re.compile(r"\b[A-Z]{1,2}\d{6}\(?[0-9A]\)?(?![0-9A-Za-z])")


def has_id_number(text: str) -> bool:
    """Hong Kong identity card numbers are never extracted (PRD section 6, rule 4)."""
    return bool(_ID_NUMBER.search(text))
