"""What one run carries: the owner's store, the search index, outside services, limits and progress."""
from __future__ import annotations

import copy
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ..data.net import WebReader
from ..data.search_index import CaseIndex
from ..data.store import OwnerStore
from ..observe.trace import QUIET
from ..schemas import Case
from ..settings import config
from ..tools.market import MarketData
from ..tools.openfigi import OpenFigi
from ..tools.services import Edgar, Gleif, SearchHit, Tavily, Wikidata


class Stopped(Exception):
    """The user stopped the run. Partial results are kept."""


class Progress:
    """Live events for the progress screen, in memory. Messages can name companies, so they are saved only inside the encrypted run record (graph.py)."""

    def __init__(self, keep: int = 400):
        self._events: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self._numbers: dict[tuple[str, str], int] = defaultdict(int)
        self._changed = threading.Condition()
        self._keep = keep

    def add(self, key: tuple[str, str], event: dict[str, Any]) -> None:
        with self._changed:
            self._numbers[key] += 1
            events = self._events[key]
            events.append({"id": self._numbers[key], **event})
            del events[: -self._keep]
            self._changed.notify_all()

    def since(self, key: tuple[str, str], after: int) -> list[dict[str, Any]]:
        with self._changed:
            return [event for event in self._events.get(key, []) if event["id"] > after]

    def wait(self, key: tuple[str, str], after: int, seconds: float) -> list[dict[str, Any]]:
        with self._changed:
            self._changed.wait_for(lambda: self._numbers.get(key, 0) > after, timeout=seconds)
        return self.since(key, after)

    def last(self, key: tuple[str, str]) -> int:
        """The number of the newest event. After a restart the numbers begin at 1 again."""
        with self._changed:
            return self._numbers.get(key, 0)

    def restore(self, key: tuple[str, str], events: list[dict[str, Any]]) -> None:
        """Puts a saved log back after a restart, with its numbers. Does nothing if there are newer events."""
        with self._changed:
            if events and not self._numbers.get(key):
                self._events[key], self._numbers[key] = [dict(event) for event in events[-self._keep:]], events[-1]["id"]
                self._changed.notify_all()

    def forget(self, key: tuple[str, str]) -> None:
        with self._changed:
            self._events.pop(key, None)


@dataclass
class Services:
    """Outside services, shared by all runs. Tests pass their own."""
    edgar: Any = field(default_factory=Edgar)
    gleif: Any = field(default_factory=Gleif)
    search: Any = field(default_factory=Tavily)
    web: Any = field(default_factory=WebReader)
    market: Any = field(default_factory=MarketData)
    figi: Any = field(default_factory=OpenFigi)
    wikidata: Any = field(default_factory=Wikidata)
    models: Any = None

    def __post_init__(self) -> None:
        if self.models is None:
            from .models import Models
            self.models = Models()


@dataclass
class Assignment:
    researcher: str
    question_ids: list[str]
    focus: str = ""
    second_look: bool = False  # Sent after figures that the decision turns on
    shared: bool = False  # One of two researchers who share the questions of one


class Context:
    def __init__(self, store: OwnerStore, case_id: str, stop: threading.Event | None = None, services: Services | None = None, progress: Progress | None = None, owner_id: str = ""):
        self.store, self.case_id = store, case_id
        self.stop = stop or threading.Event()
        self.services = services or Services()
        self.progress = progress or Progress()
        self.key = (owner_id, case_id)
        self.run_id: str | None = None
        self.trace: Any = QUIET  # The internal evaluation log. run_case opens it. Users never see it
        self.round = 1
        self.assignments: list[Assignment] = []
        self.finished_reason: str | None = None
        self.inbox: dict[str, Any] = {}  # Results handed in by submit_decision, for one agent at a time
        self.working_on: list[str] = []  # The questions of the researcher who has this context
        self.search_hits: dict[str, SearchHit] = {}
        self.missing_pages: Counter[str] = Counter()  # Addresses that didn't exist, by site. Agents guess them, and one live run tried 85
        self.known_links: set[str] = set()  # Links that a page of the company gave
        self.refused_sites: set[str] = set()  # Sites that turned the app away. They aren't tried again in this run
        self.own_files: set[str] = set()  # Addresses outside the company's site that its own site sent us to, such as its investor relations file server
        self.ready_files: dict[str, tuple[Any, Any]] = {}  # Reports that code has just downloaded and read, so that they aren't fetched twice
        self.search_problem: str | None = None  # Why the web search didn't work, such as no credits left
        self.site_problem: str | None = None  # The first page of the company's own site that couldn't be opened, and why
        self.wrapping_up = False  # True once the research is over. The time limit ends the research, never the report
        self.checked_warnings: set[tuple[str, str, str]] = set()  # Passages that were asked about once
        self.checked_events: set[str] = set()  # Warning events that a second model has confirmed
        self.checked_facts: set[str] = set()  # Facts in words whose passage was already checked
        self.deadline = time.monotonic() + config()["limits"]["run_minutes"] * 60
        self._fetching: dict[str, threading.Lock] = {}
        self._fetch_failed: dict[str, tuple[float, Exception]] = {}
        self._searches: dict[tuple[int, str], int] = defaultdict(int)
        self._lock = threading.Lock()
        self._hidden: set[str] = set()  # Pages of uploads that the internal log already leaves out
        self._index: CaseIndex | None = None

    @property
    def case(self) -> Case:
        return self.store.get_case(self.case_id)

    @property
    def index(self) -> CaseIndex:
        with self._lock:
            if self._index is None:
                self._index = CaseIndex(self.store, self.case_id)
            return self._index

    def child(self) -> "Context":
        """For an agent working at the same time as others: shared evidence and limits, but its own inbox."""
        self.index  # Opened once, before it is shared
        other = copy.copy(self)
        other.inbox = {}
        return other

    @contextmanager
    def one_at_a_time(self, address: str) -> Iterator[None]:
        """Agents that want the same page at the same moment: one reads it, and the others wait and use what it stored, or hear why it failed.

        In a live run three researchers each downloaded and read the same annual report at once. It took them 68, 92 and 98 seconds.
        """
        with self._lock:
            turn = self._fetching.setdefault(address, threading.Lock())
        asked = time.monotonic()
        while not turn.acquire(timeout=0.5):
            self.check_stop()
        try:
            failed = self._fetch_failed.get(address)
            if failed and failed[0] > asked:  # While this one waited. A later try starts afresh
                raise failed[1]
            try:
                yield
            except Exception as error:
                self._fetch_failed[address] = (time.monotonic(), error)
                raise
        finally:
            turn.release()

    def out_of_time(self) -> bool:
        return time.monotonic() > self.deadline

    def private_pages(self) -> set[str]:
        """Pages of files the user uploaded. Their words and figures never go into a web search."""
        uploads = {document.id for document in self.store.documents(self.case_id) if document.kind == "upload"}
        return {page_id for page_id, document_id, _ in self.store.page_places(self.case_id) if document_id in uploads} if uploads else set()

    def hide_new_uploads(self) -> None:
        """A file can be uploaded while a run goes on. Its words must be known to the internal log before an agent reads them."""
        if self.trace is QUIET:
            return
        with self._lock:
            new = self.private_pages() - self._hidden
            if new:
                self.trace.hide({page.id: page.text for page in self.store.pages(self.case_id) if page.id in new})
                self._hidden |= new

    def check_stop(self) -> None:
        if self.stop.is_set():
            raise Stopped("The run was stopped")

    def say(self, agent: str, message: str, event: str | None = None) -> None:
        """event: "started" or "finished" when an agent begins or ends its work, so a screen doesn't have to read the words."""
        self.trace.note(agent, message, event)
        self.progress.add(self.key, {"time": datetime.now(UTC).isoformat(timespec="seconds"), "stage": self.case.stage, "agent": agent, "message": message, "event": event, "round": self.round, "counts": self.store.counts(self.case_id)})

    def use_search(self, agent: str) -> int:
        """Counts one web search. Returns how many are left, or -1 if the limit was already reached."""
        limit = config()["limits"]["searches_per_researcher"]
        with self._lock:
            key = (self.round, agent)
            if self._searches[key] >= limit:
                return -1
            self._searches[key] += 1
            return limit - self._searches[key]

    def searches_left(self, agent: str) -> int:
        return config()["limits"]["searches_per_researcher"] - self._searches[(self.round, agent)]

    def close(self) -> None:
        with self._lock:
            if self._index is not None:
                self._index.close()
                self._index = None
