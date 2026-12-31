"""A temporary search index, in memory only. Built when a case is opened and wiped when it closes (PRD 7.7).

SQLite's trigram search handles English and Chinese, but misses words shorter than three characters. Two-character
Chinese words such as 抵押 use a plain text match instead.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from dataclasses import dataclass

from .store import OwnerStore

_CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]+")


@dataclass(frozen=True)
class Hit:
    page_id: str
    document_id: str
    number: int
    label: str | None
    snippet: str


class CaseIndex:
    def __init__(self, store: OwnerStore, case_id: str):
        self._store, self._case_id = store, case_id
        self._lock = threading.Lock()
        # temp_store=MEMORY keeps SQLite's own scratch space off the disk too.
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute("PRAGMA temp_store=MEMORY")
        self._db.execute("CREATE VIRTUAL TABLE pages USING fts5(text, page_id UNINDEXED, document_id UNINDEXED, number UNINDEXED, label UNINDEXED, tokenize='trigram')")
        self._known: set[str] = set()
        self._plain: dict[str, str] = {}  # Private pages without spaces, for contains_private. Gone with the index
        self.refresh()

    def refresh(self, document_id: str | None = None) -> None:
        """Adds pages stored since the last call."""
        if document_id is None:  # Usually nothing is new, and that can be seen without unlocking a page
            new = list(dict.fromkeys(document for page_id, document, _ in self._store.page_places(self._case_id) if page_id not in self._known))
        else:
            new = [document_id]
        rows = [page for document in new for page in self._store.pages(self._case_id, document) if page.id not in self._known] if len(new) <= 3 else [page for page in self._store.pages(self._case_id) if page.id not in self._known]
        with self._lock:
            for page in rows:
                if page.id not in self._known:
                    self._db.execute("INSERT INTO pages VALUES (?, ?, ?, ?, ?)", [page.text, page.id, page.document_id, page.number, page.label])
                    self._known.add(page.id)

    def search(self, query: str, *, document_id: str | None = None, limit: int = 8) -> list[Hit]:
        terms = self._terms(query)
        if not terms:
            return []
        long = [term for term in terms if len(term) >= 3]
        short = [term for term in terms if len(term) < 3]
        where, values = ("AND document_id = ?", [document_id]) if document_id else ("", [])
        scores: dict[int, float] = {}
        with self._lock:
            if long:
                match = " OR ".join('"' + term.replace('"', '""') + '"' for term in long)
                for row, rank in self._db.execute(f"SELECT rowid, bm25(pages) FROM pages WHERE pages MATCH ? {where} ORDER BY bm25(pages) LIMIT 60", [match, *values]):
                    scores[row] = scores.get(row, 0) - rank
            for term in short:
                pattern = "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                for (row,) in self._db.execute(f"SELECT rowid FROM pages WHERE text LIKE ? ESCAPE '\\' {where} LIMIT 60", [pattern, *values]):
                    scores[row] = scores.get(row, 0) + 2
            found = []
            for row in scores:
                text, page_id, document, number, label = self._db.execute("SELECT text, page_id, document_id, number, label FROM pages WHERE rowid = ?", [row]).fetchone()
                lowered = text.casefold()
                covered = sum(1 for term in terms if term.casefold() in lowered)
                phrase = 3 if query.strip().casefold() in lowered else 0
                found.append((covered * 4 + phrase + scores[row], Hit(page_id, document, number, label, self._snippet(text, query, terms))))
        found.sort(key=lambda item: -item[0])
        return [hit for _, hit in found[:limit]]

    @staticmethod
    def _terms(query: str) -> list[str]:
        """Words, plus three-character pieces of long Chinese phrases, so a phrase needn't match exactly."""
        terms: list[str] = []
        for word in re.findall(r"[^\s,;:()\[\]{}\"“”]+", query):
            terms.append(word)
            for run in _CJK.findall(word):
                if len(run) > 3:
                    terms += [run[start:start + 3] for start in range(len(run) - 2)]
        return list(dict.fromkeys(term for term in terms if len(term) > 1 or _CJK.match(term)))[:40]

    @staticmethod
    def _snippet(text: str, query: str, terms: list[str]) -> str:
        lowered = text.casefold()
        places = [lowered.find(term.casefold()) for term in [query.strip(), *sorted(terms, key=len, reverse=True)]]
        at = next((place for place in places if place >= 0), 0)
        start, end = max(0, at - 160), min(len(text), at + 340)
        return ("… " if start else "") + text[start:end].strip() + (" …" if end < len(text) else "")

    def contains_private(self, words: str, page_ids: set[str]) -> bool:
        """True if these words appear on one of the given pages. Used to keep private text out of web searches."""
        needle = re.sub(r"\s+", "", words).casefold()
        with self._lock:
            if new := page_ids - self._plain.keys():
                self._plain.update((row[1], re.sub(r"\s+", "", row[0]).casefold()) for row in self._db.execute("SELECT text, page_id FROM pages") if row[1] in new)
            return any(needle in self._plain.get(page_id, "") for page_id in page_ids)

    def close(self) -> None:
        with self._lock:
            self._db.execute("DROP TABLE IF EXISTS pages")
            self._db.close()
            self._known.clear()
            self._plain.clear()

    def __enter__(self) -> "CaseIndex":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
