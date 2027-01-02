"""Guarded web requests. Blocks HKEX sites and mirrors, other protocols, and internal addresses, also after a redirect."""
from __future__ import annotations

import ipaddress
import re
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable
from urllib.parse import unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
import truststore

from ..rules.sources import on_site
from ..settings import config

AGENT = "FinerintResearch/1.0"
MAX_BYTES = config()["limits"]["filing_mb"] * 1024 * 1024  # Annual reports of Hong Kong companies often have more than 30 MB
MAX_REDIRECTS = 5


class Blocked(Exception):
    """This address is never fetched. Trying again won't help."""


class ServiceError(Exception):
    """An outside service failed. Worth one more try."""


@lru_cache(maxsize=1)
def tls() -> ssl.SSLContext:
    """Verifies certificates against the computer's own trust store."""
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def resolve(host: str) -> list[str]:
    try:
        return list({info[4][0] for info in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)})
    except (OSError, UnicodeError) as error:
        raise ServiceError(f"The address {host} wasn't found") from error


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address):
        inner = ip.ipv4_mapped or ip.sixtofour or (ip.teredo[1] if ip.teredo else None)
        if inner is not None and not inner.is_global:
            return False
        if ip in ipaddress.ip_network("64:ff9b::/96"):  # IPv4 carried inside IPv6
            return ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF).is_global
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_unspecified)


class QuotaUsed(ServiceError):
    """The service's plan has no credits left. Trying again doesn't help until it resets or is topped up."""


def blocked_site(url: str) -> bool:
    """HKEX sites, their subdomains, mirrors, look-alike hosts, and proxies that carry an HKEX address in their link."""
    settings = config()
    parts = urlsplit(url)
    try:
        host = (parts.hostname or "").encode("idna").decode().lower().rstrip(".")
    except UnicodeError:
        return True
    sites = [*settings["blocked_sites"], *settings["blocked_mirrors"]]
    if on_site(host, sites) or any(word in host for word in settings["blocked_host_keywords"]):
        return True
    rest = unquote(unquote(f"{parts.path}?{parts.query}#{parts.fragment}")).lower()
    return any(site in rest or site.replace(".", "-") in host for site in settings["blocked_sites"])


def check_url(url: str) -> tuple[str, str]:
    """Raises Blocked, or returns the host and one checked public address to connect to."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise Blocked("This isn't a valid web address") from error
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Blocked("Only HTTP and HTTPS pages can be read")
    if parts.username or parts.password:
        raise Blocked("Addresses with a login in them aren't allowed")
    if port not in (None, 80, 443):
        raise Blocked("Only the normal web ports are allowed")
    if on_site(parts.hostname.lower(), config()["no_automated_reading"]):  # Here, so a redirect can't lead to one either
        raise Blocked("This site doesn't allow automated collection. Use another source")
    if blocked_site(url):
        raise Blocked("This site isn't accessed automatically: its terms forbid it. Ask the user to upload the document")
    addresses = resolve(parts.hostname)
    # Every address must be public. One internal address among several is enough to refuse.
    if not addresses or not all(_public(address) for address in addresses):
        raise Blocked("This address points inside a private network")
    return parts.hostname, sorted(addresses, key=lambda address: ":" in address)[0]


@dataclass(frozen=True)
class Fetched:
    url: str
    content: bytes
    content_type: str


Sender = Callable[[str, str, str, dict[str, str]], httpx.Response]


def _send(url: str, host: str, address: str, headers: dict[str, str]) -> httpx.Response:
    """Connects to the address that was checked, so a second DNS answer can't point somewhere else."""
    parts = urlsplit(url)
    pinned = parts._replace(netloc=(f"[{address}]" if ":" in address else address) + (f":{parts.port}" if parts.port else "")).geturl()
    with httpx.Client(verify=tls(), timeout=httpx.Timeout(20, connect=8), follow_redirects=False, trust_env=False) as client:
        request = client.build_request("GET", pinned, headers={**headers, "Host": parts.netloc}, extensions={"sni_hostname": host})
        with client.stream("GET", pinned, headers=request.headers, extensions={"sni_hostname": host}) as reply:
            body = bytearray()
            for part in reply.iter_bytes():
                body += part
                if len(body) > MAX_BYTES:
                    raise Blocked("This file is too large")
            return httpx.Response(reply.status_code, headers={name: value for name, value in reply.headers.items() if name.lower() not in ("content-encoding", "content-length", "transfer-encoding")}, content=bytes(body))


def _at(url: str, problem: Exception) -> Exception:
    """Remembers where a link led, also if the page itself couldn't be read. A source needs its real address (Y9)."""
    problem.address = url
    return problem


# Links of search services and short links. They send a visitor on, and can stop working, so they are never the address of a source
_SENDS_ON = re.compile(r"^(vertexaisearch\.cloud\.google\.com|(www\.)?google\.[a-z.]+/url|news\.google\.com/(rss/)?(articles|read)|(www\.)?bing\.com/(ck/a|news/apiclick)|(r\.search\.)yahoo\.com|duckduckgo\.com/l/|t\.co/|bit\.ly/|lnkd\.in/|tinyurl\.com/|ow\.ly/|buff\.ly/)", re.I)


def sends_on(url: str) -> bool:
    parts = urlsplit(url)
    return bool(_SENDS_ON.match(f"{parts.hostname or ''}{parts.path}"))


class WebReader:
    """Reads public pages, checking every hop and each site's robots.txt."""

    def __init__(self, send: Sender = _send):
        self._send = send
        self._robots: dict[str, RobotFileParser | None] = {}
        self._lock = threading.Lock()

    def _follow(self, url: str, headers: dict[str, str], polite: bool = False) -> Fetched:
        cookies: dict[str, dict[str, str]] = {}  # By host, for this one request. Some sites forward to the same page again until their cookie comes back
        for _ in range(MAX_REDIRECTS + 1):
            host, address = check_url(url)
            try:
                kept = "; ".join(f"{name}={value}" for name, value in cookies.get(host, {}).items())
                reply = self._send(url, host, address, {**headers, "Cookie": kept} if kept else headers)
            except httpx.HTTPError as error:
                raise _at(url, ServiceError(f"{host} didn't answer ({type(error).__name__})")) from error
            if reply.status_code in (301, 302, 303, 307, 308) and reply.headers.get("location"):
                for line in reply.headers.get_list("set-cookie"):
                    name, _, value = line.split(";")[0].partition("=")
                    cookies.setdefault(host, {})[name.strip()] = value.strip()
                url = urljoin(url, reply.headers["location"])
                if polite and not blocked_site(url) and not self._allowed(url):  # The next site has rules of its own
                    raise _at(url, Blocked("This site's robots.txt doesn't allow automatic access"))
                continue
            if reply.status_code in (401, 402, 403, 451):
                raise _at(url, Blocked(f"{host} doesn't allow automatic access (HTTP {reply.status_code})"))
            if reply.status_code == 404 or reply.status_code == 410:
                raise Blocked("This page doesn't exist")
            if reply.status_code != 200:
                raise _at(url, ServiceError(f"{host} answered with HTTP {reply.status_code}"))
            return Fetched(url, reply.content, reply.headers.get("content-type", "").split(";")[0].strip().lower())
        raise Blocked("This page redirects too many times")

    def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        site = f"{parts.scheme}://{parts.netloc}"
        with self._lock:
            known, rules = site in self._robots, self._robots.get(site)
        if not known:
            rules = None
            try:
                text = self._follow(f"{site}/robots.txt", {"User-Agent": AGENT}).content.decode("utf-8", "replace")
                rules = RobotFileParser()
                rules.parse(text.splitlines())
            except (Blocked, ServiceError):
                rules = None  # No robots.txt means no stated limit
            with self._lock:
                self._robots[site] = rules
        return rules is None or rules.can_fetch(AGENT, url)

    def fetch(self, url: str) -> Fetched:
        check_url(url)
        if not self._allowed(url):
            raise Blocked("This site's robots.txt doesn't allow automatic access")
        return self._follow(url, {"User-Agent": AGENT, "Accept": "text/html,application/pdf;q=0.9,*/*;q=0.5", "Accept-Language": "en,zh-HK;q=0.8"}, polite=True)


class RateLimit:
    """Spaces calls evenly, across every thread and case on this server."""

    def __init__(self, per_second: int, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self._gap, self._clock, self._sleep = 1 / per_second, clock, sleep
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = self._clock()
            start = max(now, self._next)
            self._next = start + self._gap
        if start > now:
            self._sleep(start - now)
