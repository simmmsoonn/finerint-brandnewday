"""Hong Kong stock codes from OpenFIGI, a free service of Bloomberg that is open to automated use: https://www.openfigi.com/api/documentation

Only the typed company name or the stock code is sent. It shortens names ("HAIDILAO INTERNATIONAL HOLDI") and doesn't promise that they are right,
so companies.py checks that a name belongs to the company, and the person still confirms it.
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..data.net import QuotaUsed, ServiceError, tls
from ..settings import config, secrets

_SHARE_CLASS = re.compile(r"\s*-\s*(?:CL(?:ASS)?\s+)?[A-Z]{1,2}$")  # XIAOMI CORP-CLASS B, GDS HOLDINGS LTD-CL A, MIXUE GROUP-H
_CUT_LIMITED = re.compile(r"\s+L(?:I|IM|IMI|IMIT|IMITE)?$")  # LAOPU GOLD CO L
_COMPANIES = ("Common Stock", "REIT", "Unit")  # Not funds, warrants or bonds


@dataclass(frozen=True)
class Listed:
    code: str  # Such as 9992.HK
    name: str  # As OpenFIGI prints it, without the share class


class OpenFigi:
    on = True  # Tests turn it off, so they never ask the real service

    def __init__(self, client: httpx.Client | None = None, key: str | None = None):
        self._client, self._key = client, key
        self.on = self.on or client is not None
        self._lock = threading.Lock()
        self._rests_until = 0.0  # After "too many requests"

    def named(self, name: str) -> list[Listed]:
        """Companies listed in Hong Kong whose name has these words. Each has one code, the one traded in Hong Kong dollars."""
        kind = "REIT" if re.search(r"\breit\b", name, re.I) else "Common Stock"
        body = self._ask("search", {"query": name, "exchCode": "HK", "securityType2": kind})
        rows = body.get("data") or [] if isinstance(body, dict) else None
        if rows is None:
            raise ServiceError("api.openfigi.com sent something other than data")
        found: dict[str, Listed] = {}
        for listed in map(_read, rows):
            if listed and not _in_renminbi(listed.code):
                found.setdefault(listed.name, listed)
        return list(found.values())

    def coded(self, code: str) -> Listed | None:
        """The company with this stock code, such as 9992.HK."""
        body = self._ask("mapping", [{"idType": "TICKER", "idValue": code.split(".")[0].lstrip("0"), "exchCode": "HK", "marketSecDes": "Equity"}])
        if not isinstance(body, list) or (body and not isinstance(body[0], dict)):
            raise ServiceError("api.openfigi.com sent something other than data")
        rows = (body[0].get("data") or []) if body else []
        return next((listed for listed in map(_read, rows) if listed and listed.code == code), None)

    def _ask(self, what: str, body: Any) -> Any:
        if not self.on:
            return {} if what == "search" else []
        if time.monotonic() < self._rests_until:
            raise QuotaUsed("api.openfigi.com has no requests left for now")
        rule, key = config()["openfigi"], self._key if self._key is not None else secrets().openfigi_key
        try:
            reply = self._kept_open().post(f"{rule['url']}{what}", json=body, headers={"X-OPENFIGI-APIKEY": key} if key else {})
        except httpx.HTTPError as error:
            raise ServiceError(f"api.openfigi.com didn't answer ({type(error).__name__})") from None
        if reply.status_code == 429:
            wait = reply.headers.get("retry-after", "")
            self._rests_until = time.monotonic() + (min(int(wait), 300) if wait.isdigit() else rule["rest_seconds"])
            raise QuotaUsed("api.openfigi.com has no requests left for now")
        if reply.status_code != 200:
            raise ServiceError(f"api.openfigi.com answered with HTTP {reply.status_code}")
        try:
            return reply.json()
        except ValueError:
            raise ServiceError("api.openfigi.com sent something other than data") from None

    def _kept_open(self) -> httpx.Client:
        """One connection for everyone. Opening a new one each time costs up to a second while someone waits."""
        with self._lock:
            if self._client is None:
                self._client = httpx.Client(verify=tls(), timeout=config()["openfigi"]["timeout_seconds"], trust_env=False)
            return self._client


def _in_renminbi(code: str) -> bool:
    """81810 is Xiaomi's second counter, traded in renminbi. Its stock code is 1810."""
    number = code.split(".")[0]
    return len(number) == 5 and number.startswith("8")


def _read(row: Any) -> Listed | None:
    from ..agents.scope import hkex_code

    if not isinstance(row, dict) or row.get("exchCode") != "HK" or row.get("securityType2") not in _COMPANIES:
        return None
    code, name = hkex_code(str(row.get("ticker") or "")), _CUT_LIMITED.sub("", _SHARE_CLASS.sub("", str(row.get("name") or "").strip()))
    return Listed(code, name) if code and name else None
