"""Hong Kong stock codes from OpenFIGI, a free service of Bloomberg that is open to automated use: https://www.openfigi.com/api/documentation

Only the typed company name or the stock code is sent. It shortens names ("HAIDILAO INTERNATIONAL HOLDI") and doesn't promise that they are right,
so companies.py checks that a name belongs to the company, and the person still confirms it.

Its search only knows whole words: "lipp" finds nothing. So the list of all companies listed in Hong Kong, about 2,900 rows, is read once a week in the
background and kept in the data folder. A partly typed name is looked up there. A new computer starts with the copy in config/hk_companies.json.
"""
from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from ..data.net import QuotaUsed, ServiceError, tls
from ..settings import CONFIG, config, secrets

STARTER = CONFIG / "hk_companies.json"

_SHARE_CLASS = re.compile(r"\s*-\s*(?:CL(?:ASS)?\s+)?[A-Z]{1,2}$")  # XIAOMI CORP-CLASS B, GDS HOLDINGS LTD-CL A, MIXUE GROUP-H
_CUT_LIMITED = re.compile(r"\s+L(?:I|IM|IMI|IMIT|IMITE)?$")  # LAOPU GOLD CO L
_COMPANIES = ("Common Stock", "REIT", "Unit")  # Not funds, warrants or bonds


@dataclass(frozen=True)
class Listed:
    code: str  # Such as 9992.HK
    name: str  # As OpenFIGI prints it, without the share class


class OpenFigi:
    on = True  # Tests turn it off, so they never ask the real service

    def __init__(self, client: httpx.Client | None = None, key: str | None = None, kept_in: Path | None = None, starter: Path | None = None, sleep: Callable[[float], None] = time.sleep):
        self._client, self._key, self._kept_in, self._sleep = client, key, kept_in, sleep
        self._starter = starter or (STARTER if client is None else None)
        self._own_file = client is None  # A test gives its own client, and then no file is used unless it names one
        self._list: list[Listed] | None = None
        self._read_at = 0.0  # When the list was made, as the clock shows it
        self._reading: threading.Thread | None = None
        self._tried = float("-inf")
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

    # -------------------------------------------------------------- the kept list
    def everyone(self) -> list[Listed]:
        """Every company in the kept list. The newer one of what this computer read and the copy in the repository."""
        if not self.on or (file := self._file()) is None:
            return []
        with self._lock:
            if self._list is None:
                self._read_at, self._list = max((_kept_list(each) for each in (file, self._starter) if each), key=lambda kept: kept[0])
            return self._list

    def list_is_old(self) -> bool:
        return not self.everyone() or time.time() - self._read_at > config()["openfigi"]["list_days"] * 86400

    def keep_list_fresh(self) -> None:
        """Reads the list in the background if it is missing or old. After a failure it waits before it tries again."""
        if not self.on or self._file() is None or not self.list_is_old():
            return
        with self._lock:
            if (self._reading and self._reading.is_alive()) or time.monotonic() - self._tried < config()["openfigi"]["list_retry_seconds"]:
                return
            self._tried = time.monotonic()
            self._reading = threading.Thread(target=self.read_list, name="stock-codes", daemon=True)
            self._reading.start()

    def read_list(self) -> None:
        """Slowly, so the searches of people who are typing keep most of the requests. Only a whole list replaces the old one."""
        rule, found, rows, total = config()["openfigi"], {}, 0, 0
        pause = rule["list_pause_seconds"] if self._has_key() else rule["list_pause_seconds_without_key"]
        try:
            for kind in _COMPANIES:
                start = None
                while True:
                    page = self._page({"exchCode": "HK", "securityType2": kind, **({"start": start} if start else {})}, pause)
                    rows += len(page["data"])
                    for listed in map(_read, page["data"]):
                        if listed and not _in_renminbi(listed.code):
                            found.setdefault(listed.code, listed)
                    self._sleep(pause)
                    if not (start := page.get("next")):
                        break
                total += int(page.get("total") or 0)
        except ServiceError:
            return
        if not found or rows < total * 0.95:
            return
        file, now = self._file(), time.time()
        fresh = file.with_suffix(".new")
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            fresh.write_text(json.dumps({"read_at": now, "companies": [[each.code, each.name] for each in found.values()]}), encoding="utf-8")
            fresh.replace(file)
        except OSError:
            pass  # The list is still used until the server stops
        with self._lock:
            self._list, self._read_at = list(found.values()), now

    def _page(self, body: dict[str, str], pause: float) -> dict[str, Any]:
        for failures in range(1, 7):
            try:
                page = self._ask("filter", body)
                if isinstance(page, dict) and isinstance(page.get("data"), list):
                    return page
            except ServiceError:
                pass
            self._sleep(pause * failures)
        raise ServiceError("api.openfigi.com didn't send its list")

    def _file(self) -> Path | None:
        return self._kept_in or (secrets().data_dir / "hong_kong_companies.json" if self._own_file else None)

    def _has_key(self) -> bool:
        return bool(self._key if self._key is not None else secrets().openfigi_key)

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


def _kept_list(file: Path) -> tuple[float, list[Listed]]:
    """When it was read, and the companies. An unreadable file is an empty list."""
    try:
        kept = json.loads(file.read_text(encoding="utf-8"))
        return float(kept["read_at"]), [Listed(code, name) for code, name in kept["companies"]]
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0, []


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
