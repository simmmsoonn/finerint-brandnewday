"""The only module that reads or writes an owner's database. Every value goes through data/encryption.py.

A column is encrypted unless it is in READABLE. The list is short and fixed (PRD 7.7): record IDs, links between
records, page numbers, order, run stage, question status and times.
"""
from __future__ import annotations

import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Iterable, Iterator

from ..schemas import (Case, Claim, Company, Conflict, Decision, Document, Fact, Finding, Gap, Page, Question, Ratio,
                       Report, Section, Sentence)
from .encryption import Cipher
from .quotes import find_quote

READABLE: dict[str, dict[str, str]] = {
    "cases": {"id": "TEXT PRIMARY KEY", "stage": "TEXT NOT NULL", "created_at": "TEXT NOT NULL", "updated_at": "TEXT NOT NULL"},
    "documents": {"id": "TEXT PRIMARY KEY", "case_id": "case", "created_at": "TEXT NOT NULL"},
    "pages": {"id": "TEXT PRIMARY KEY", "case_id": "case", "document_id": "TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE", "number": "INTEGER NOT NULL"},
    "questions": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL", "status": "TEXT NOT NULL"},
    "facts": {"id": "TEXT PRIMARY KEY", "case_id": "case", "page_id": "TEXT NOT NULL REFERENCES pages(id) ON DELETE CASCADE", "created_at": "TEXT NOT NULL"},
    "claims": {"id": "TEXT PRIMARY KEY", "case_id": "case", "page_id": "TEXT NOT NULL REFERENCES pages(id) ON DELETE CASCADE", "created_at": "TEXT NOT NULL"},
    "conflicts": {"id": "TEXT PRIMARY KEY", "case_id": "case", "created_at": "TEXT NOT NULL"},
    "gaps": {"id": "TEXT PRIMARY KEY", "case_id": "case", "created_at": "TEXT NOT NULL"},
    "ratios": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL"},
    "findings": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL"},
    "decisions": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL", "created_at": "TEXT NOT NULL"},
    "reports": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL", "created_at": "TEXT NOT NULL"},
    "report_sentences": {"id": "TEXT PRIMARY KEY", "case_id": "case", "report_id": "TEXT NOT NULL REFERENCES reports(id) ON DELETE CASCADE", "position": "INTEGER NOT NULL"},
    "runs": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL", "started_at": "TEXT NOT NULL", "ended_at": "TEXT"},
    "tool_calls": {"id": "TEXT PRIMARY KEY", "case_id": "case", "run_id": "TEXT", "created_at": "TEXT NOT NULL"},
    "messages": {"id": "TEXT PRIMARY KEY", "case_id": "case", "position": "INTEGER NOT NULL", "created_at": "TEXT NOT NULL"},
    "report_edits": {"id": "TEXT PRIMARY KEY", "case_id": "case", "report_id": "TEXT NOT NULL REFERENCES reports(id) ON DELETE CASCADE", "updated_at": "TEXT NOT NULL"},
    "report_contents": {"id": "TEXT PRIMARY KEY", "case_id": "case", "report_id": "TEXT NOT NULL REFERENCES reports(id) ON DELETE CASCADE"},
    "report_views": {"id": "TEXT PRIMARY KEY", "case_id": "case", "report_id": "TEXT NOT NULL REFERENCES reports(id) ON DELETE CASCADE"},
}
ENCRYPTED: dict[str, tuple[str, ...]] = {
    "cases": ("goal", "borrower_type", "company_type", "company", "as_of_date", "report_language", "intake", "assumptions", "stage_reason", "company_matches"),
    "documents": ("title", "publisher", "url", "kind", "document_type", "published_on", "retrieved_at", "tier", "fingerprint", "readable", "problem", "page_count", "origin", "content", "file_name"),
    "pages": ("label", "text", "scanned", "image"),
    "questions": ("code", "text", "researcher", "critical", "status_reason"),
    "facts": ("body",),
    "claims": ("body",),
    "conflicts": ("body",),
    "gaps": ("body",),
    "ratios": ("body",),
    "findings": ("body",),
    "decisions": ("body",),
    "reports": ("version", "language", "state", "actions"),
    "report_sentences": ("section", "body"),
    "runs": ("models", "settings", "state", "error"),
    "tool_calls": ("agent", "tool", "input", "result", "error", "milliseconds"),
    "messages": ("body",),
    "report_edits": ("body",),
    "report_contents": ("body",),
    "report_views": ("body",),
}
TRANSITIONS: dict[str, set[str]] = {
    "intake": {"awaiting_approval", "out_of_scope"},
    "awaiting_approval": {"researching", "intake", "out_of_scope"},
    "researching": {"cross_checking"},
    "cross_checking": {"researching", "calculating"},
    "calculating": {"deciding"},
    "deciding": {"writing"},
    "writing": {"verifying"},
    "verifying": {"writing", "finished"},
    "finished": {"researching"},
    "out_of_scope": {"intake"},
    "stopped": {"intake", "researching"},
    "failed": {"intake", "researching"},
}
RUNNING = {"intake", "researching", "cross_checking", "calculating", "deciding", "writing", "verifying"}
FINISHED = {"out_of_scope", "finished", "stopped", "failed"}


class NotFound(Exception):
    """The record isn't in this owner's file. Said the same way whether or not it exists elsewhere."""


class Refused(Exception):
    """The data breaks a storage rule. The message is safe to show to a user or an agent."""


FORMAT = 7  # Raise this when stored records change in a way that older ones can't be read. Kept in PRAGMA user_version


class OldDatabase(Exception):
    """A database from an older build. It is never opened, changed or deleted by code."""


class DuplicateDocument(Exception):
    def __init__(self, document_id: str):
        super().__init__("this file is already stored")
        self.document_id = document_id


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class OwnerStore:
    """One owner's encrypted SQLite file. Safe to use from several threads at once."""

    def __init__(self, path: Path, key: bytes):
        self.path = Path(path)
        self._cipher = Cipher(key)
        self._idle: list[sqlite3.Connection] = []
        self._lock = threading.Lock()
        self._closed = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._create_tables()

    def __repr__(self) -> str:
        return "OwnerStore(<path and key hidden>)"

    # -------------------------------------------------------------- connections
    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=20, isolation_level=None, check_same_thread=False)
        db.row_factory = sqlite3.Row
        for pragma in ("busy_timeout=20000", "foreign_keys=ON", "synchronous=NORMAL", "secure_delete=ON", "temp_store=MEMORY"):
            db.execute(f"PRAGMA {pragma}")
        return db

    @contextmanager
    def _borrow(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            if self._closed:
                raise NotFound("this store is closed")
            db = self._idle.pop() if self._idle else None
        db = db or self._connect()
        try:
            yield db
        finally:
            with self._lock:
                keep = not self._closed and len(self._idle) < 8
                if keep:
                    self._idle.append(db)
            if not keep:
                db.close()

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        """A short write transaction. Values are encrypted before it starts, so the lock is held only briefly."""
        with self._borrow() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:  # A full disk can end the transaction by itself
                    db.execute("ROLLBACK")
                raise

    def _create_tables(self) -> None:
        case_link = "TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE"
        with self._borrow() as db:
            used = db.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0] > 0
            if used and (found := db.execute("PRAGMA user_version").fetchone()[0]) != FORMAT:
                raise OldDatabase(f"stored data has format {found}, and this version needs {FORMAT}")
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(f"PRAGMA user_version={FORMAT}")
            for table, readable in READABLE.items():
                columns = [f"{name} {case_link if kind == 'case' else kind}" for name, kind in readable.items()]
                # The CHECK means the database itself refuses plain text in an encrypted column.
                columns += [f"{name} BLOB NOT NULL CHECK (typeof({name}) = 'blob')" for name in ENCRYPTED[table]]
                db.execute(f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(columns)})")
                if "case_id" in readable:
                    db.execute(f"CREATE INDEX IF NOT EXISTS {table}_case ON {table}(case_id)")

    def close(self) -> None:
        """Drops the key and closes every connection."""
        with self._lock:
            self._closed = True
            idle, self._idle = self._idle, []
        for db in idle:
            db.close()
        self._cipher.forget()

    # -------------------------------------------------------------- encrypted rows
    def _seal_row(self, table: str, row: dict[str, Any]) -> dict[str, Any]:
        readable, encrypted = READABLE[table], ENCRYPTED[table]
        unknown = set(row) - set(readable) - set(encrypted)
        if unknown:
            raise ValueError(f"unknown columns for {table}: {sorted(unknown)}")
        return {name: value if name in readable else self._cipher.seal(table, row["id"], name, value) for name, value in row.items()}

    def _insert_sealed(self, db: sqlite3.Connection, table: str, sealed: dict[str, Any]) -> None:
        names = ", ".join(sealed)
        db.execute(f"INSERT INTO {table} ({names}) VALUES ({', '.join('?' * len(sealed))})", list(sealed.values()))

    def _full(self, table: str, row: dict[str, Any]) -> dict[str, Any]:
        return {**{name: None for name in ENCRYPTED[table]}, **row}

    def _insert(self, table: str, *rows: dict[str, Any]) -> None:
        sealed = [self._seal_row(table, self._full(table, row)) for row in rows]
        with self._write() as db:
            for row in sealed:
                self._insert_sealed(db, table, row)

    def _update(self, table: str, row_id: str, changes: dict[str, Any]) -> None:
        sealed = self._seal_row(table, {"id": row_id, **changes})
        sealed.pop("id")
        with self._write() as db:
            done = db.execute(f"UPDATE {table} SET {', '.join(f'{name} = ?' for name in sealed)} WHERE id = ?", [*sealed.values(), row_id])
            if done.rowcount != 1:
                raise NotFound(f"{table} record not found")

    def _rows(self, table: str, columns: Iterable[str] | None = None, order: str = "rowid", db: sqlite3.Connection | None = None, **where: Any) -> list[dict[str, Any]]:
        """Decrypted rows. Only readable columns can be used in a filter, because the rest is encrypted."""
        wanted = list(columns) if columns else [*READABLE[table], *ENCRYPTED[table]]
        if "id" not in wanted:
            wanted.insert(0, "id")
        for name in [*where, order]:
            if name != "rowid" and name not in READABLE[table]:
                raise ValueError(f"{table}.{name} is encrypted and can't be used in a query")
        condition = " AND ".join(f"{name} = ?" for name in where) or "1"
        query = f"SELECT {', '.join(wanted)} FROM {table} WHERE {condition} ORDER BY {order}, rowid"
        if db is not None:
            found = db.execute(query, list(where.values())).fetchall()
        else:
            with self._borrow() as connection:
                found = connection.execute(query, list(where.values())).fetchall()
        return [{name: row[name] if name in READABLE[table] else self._cipher.open(table, row["id"], name, row[name]) for name in wanted} for row in found]

    def _one(self, table: str, columns: Iterable[str] | None = None, **where: Any) -> dict[str, Any]:
        found = self._rows(table, columns, **where)
        if not found:
            raise NotFound(f"{table[:-1]} not found")
        return found[0]

    # -------------------------------------------------------------- cases
    def add_case(self, case: Case) -> Case:
        body = case.model_dump(mode="json")
        self._insert("cases", {**body, "created_at": case.created_at.isoformat(), "updated_at": now().isoformat()})
        return case

    def get_case(self, case_id: str) -> Case:
        row = self._one("cases", id=case_id)
        row.pop("updated_at")
        return Case(**row)

    def list_cases(self) -> list[Case]:
        found = self._rows("cases", order="created_at")
        return [Case(**{name: value for name, value in row.items() if name != "updated_at"}) for row in reversed(found)]

    def update_case(self, case_id: str, **changes: Any) -> Case:
        if "stage" in changes:
            raise ValueError("use set_stage")
        case = self.get_case(case_id).model_copy(update=changes)
        checked = Case(**case.model_dump())
        body = checked.model_dump(mode="json")
        self._update("cases", case_id, {**{name: body[name] for name in changes}, "updated_at": now().isoformat()})
        return checked

    def set_stage(self, case_id: str, stage: str, reason: str | None = None) -> None:
        """Moves a case along TECH_SPEC section 3. A running or paused case can always be stopped or fail."""
        sealed = self._cipher.seal("cases", case_id, "stage_reason", reason)
        with self._write() as db:
            row = db.execute("SELECT stage FROM cases WHERE id = ?", [case_id]).fetchone()
            if row is None:
                raise NotFound("case not found")
            current = row["stage"]
            allowed = TRANSITIONS[current] | ({"stopped", "failed"} if current not in FINISHED else set()) | {current}
            if stage not in allowed:
                raise Refused(f"a case can't go from {current} to {stage}")
            db.execute("UPDATE cases SET stage = ?, stage_reason = ?, updated_at = ? WHERE id = ?", [stage, sealed, now().isoformat(), case_id])

    def delete_case(self, case_id: str) -> None:
        """Removes the case with its files, pages, facts, results and logs."""
        with self._write() as db:
            if db.execute("DELETE FROM cases WHERE id = ?", [case_id]).rowcount != 1:
                raise NotFound("case not found")
        with self._borrow() as db:
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    # -------------------------------------------------------------- questions
    def set_questions(self, case_id: str, questions: list[Question]) -> None:
        self.get_case(case_id)
        if len({question.id for question in questions}) != len(questions):
            raise Refused("two questions have the same ID")
        sealed = []
        for question in questions:
            body = question.model_dump(mode="json")
            sealed.append(self._seal_row("questions", {"id": new_id("q"), "case_id": case_id, "position": body["order"], "status": body["status"], "code": body["id"],
                                                       **{name: body[name] for name in ("text", "researcher", "critical", "status_reason")}}))
        with self._write() as db:
            db.execute("DELETE FROM questions WHERE case_id = ?", [case_id])
            for row in sealed:
                self._insert_sealed(db, "questions", row)

    def questions(self, case_id: str) -> list[Question]:
        return [self._question(row) for row in self._rows("questions", order="position", case_id=case_id)]

    @staticmethod
    def _question(row: dict[str, Any]) -> Question:
        return Question(id=row["code"], order=row["position"], **{name: row[name] for name in ("text", "researcher", "critical", "status", "status_reason")})

    def set_question_status(self, case_id: str, question_id: str, status: str, reason: str | None = None) -> Question:
        for row in self._rows("questions", case_id=case_id):
            if row["code"] == question_id:
                checked = self._question({**row, "status": status, "status_reason": reason})
                self._update("questions", row["id"], {"status": checked.status, "status_reason": reason})
                return checked
        raise NotFound("question not found")

    # -------------------------------------------------------------- documents and pages
    def check_date(self, case: Case, published_on: date | None) -> None:
        if published_on is None and case.as_of_date < date.today():
            raise Refused(f"this document has no known date, and the case is fixed at {case.as_of_date}. Give its date first")
        if published_on is not None and published_on > case.as_of_date:
            raise Refused(f"this document is dated {published_on}, after the case's cut-off date {case.as_of_date}")

    def add_document(self, case_id: str, *, title: str, kind: str, document_type: str, tier: str, content: bytes, pages: list[dict[str, Any]],
                     published_on: date | None = None, publisher: str | None = None, url: str | None = None, file_name: str | None = None,
                     problem: str | None = None, origin: str | None = None) -> Document:
        """Stores a document and its pages together. The same file is stored once per case."""
        case = self.get_case(case_id)
        self.check_date(case, published_on)
        document = Document(id=new_id("doc"), title=title[:400], publisher=publisher, url=url, kind=kind, document_type=document_type, published_on=published_on,
                            retrieved_at=now(), tier=tier, fingerprint=self._cipher.fingerprint(content), readable=problem is None, problem=problem,
                            page_count=len(pages), origin=origin)
        body = document.model_dump(mode="json")
        row = self._seal_row("documents", {**body, "case_id": case_id, "created_at": now().isoformat(), "content": content, "file_name": file_name})
        page_rows = [self._seal_row("pages", {"id": new_id("page"), "case_id": case_id, "document_id": document.id, "number": number, "label": page.get("label"),
                                              "text": page["text"], "scanned": bool(page.get("scanned")), "image": page.get("image")}) for number, page in enumerate(pages, 1)]
        with self._write() as db:
            for other in self._rows("documents", ["id", "fingerprint"], db=db, case_id=case_id):
                if other["fingerprint"] == document.fingerprint:
                    raise DuplicateDocument(other["id"])
            self._insert_sealed(db, "documents", row)
            for page_row in page_rows:
                self._insert_sealed(db, "pages", page_row)
        return document

    _DOCUMENT_COLUMNS = ("title", "publisher", "url", "kind", "document_type", "published_on", "retrieved_at", "tier", "fingerprint", "readable", "problem", "page_count", "origin")

    def documents(self, case_id: str) -> list[Document]:
        return [Document(**row) for row in self._rows("documents", ["id", *self._DOCUMENT_COLUMNS], case_id=case_id)]

    def document(self, case_id: str, document_id: str) -> Document:
        return Document(**self._one("documents", ["id", *self._DOCUMENT_COLUMNS], case_id=case_id, id=document_id))

    def delete_document(self, case_id: str, document_id: str) -> None:
        """Removes one file with its pages. Facts and claims from those pages go with it."""
        with self._write() as db:
            if db.execute("DELETE FROM documents WHERE case_id = ? AND id = ?", [case_id, document_id]).rowcount != 1:
                raise NotFound("document not found")

    def page_ids(self, case_id: str, document_id: str) -> list[str]:
        """The page IDs of one document in reading order."""
        return [row["id"] for row in self._rows("pages", ["id"], order="number", case_id=case_id, document_id=document_id)]

    def document_content(self, case_id: str, document_id: str) -> bytes:
        return self._one("documents", ["content"], case_id=case_id, id=document_id)["content"]

    def set_document_type(self, case_id: str, document_id: str, document_type: str, tier: str, origin: str) -> Document:
        """Another kind of file than the person first said. Code works out the tier again, and whose words they are: two files from the borrower are one source."""
        self.document(case_id, document_id)
        self._update("documents", document_id, {"document_type": document_type, "tier": tier, "origin": origin})
        return self.document(case_id, document_id)

    def set_document_tier(self, case_id: str, document_id: str, tier: str) -> None:
        self.document(case_id, document_id)
        self._update("documents", document_id, {"tier": tier})

    def page(self, case_id: str, page_id: str) -> Page:
        row = self._one("pages", ["id", "document_id", "number", "label", "text", "scanned", "image"], case_id=case_id, id=page_id)
        return Page(has_image=row.pop("image") is not None, **row)

    def page_image(self, case_id: str, page_id: str) -> bytes | None:
        return self._one("pages", ["image"], case_id=case_id, id=page_id)["image"]

    def set_page_text(self, case_id: str, page_id: str, text: str) -> None:
        self.page(case_id, page_id)
        self._update("pages", page_id, {"text": text})

    def page_places(self, case_id: str) -> list[tuple[str, str, int]]:
        """Page ID, document ID and number of every page. These aren't encrypted, so nothing has to be unlocked to look them up."""
        return [(row["id"], row["document_id"], row["number"]) for row in self._rows("pages", ["id", "document_id", "number"], case_id=case_id)]

    def pages(self, case_id: str, document_id: str | None = None) -> list[Page]:
        """All pages without their images, which are large and rarely needed."""
        where = {"case_id": case_id, **({"document_id": document_id} if document_id else {})}
        return [Page(**row) for row in self._rows("pages", ["id", "document_id", "number", "label", "text", "scanned"], **where)]

    # -------------------------------------------------------------- evidence
    def _checked_source(self, case_id: str, page_id: str, quote: str) -> None:
        """No source, no fact (PRD 7.7): the page is in this case, the quote is on it, and its document isn't too new."""
        case = self.get_case(case_id)
        try:
            page = self.page(case_id, page_id)
        except NotFound:
            raise Refused(f"page {page_id} isn't stored in this case") from None
        if find_quote(page.text, quote) is None:
            raise Refused("the quote isn't on that page. Copy the exact words or table row from the page")
        self.check_date(case, self.document(case_id, page.document_id).published_on)

    def add_fact(self, case_id: str, **fields: Any) -> Fact:
        fact = Fact(id=new_id("fact"), case_id=case_id, **fields)
        self._checked_source(case_id, fact.page_id, fact.quote)
        for part in fact.parts:
            self._checked_source(case_id, part.page_id, part.quote)
        self._insert("facts", {"id": fact.id, "case_id": case_id, "page_id": fact.page_id, "created_at": now().isoformat(), "body": fact.model_dump(mode="json")})
        return fact

    def facts(self, case_id: str) -> list[Fact]:
        return [Fact(**row["body"]) for row in self._rows("facts", ["id", "body"], case_id=case_id)]

    def clear_event(self, case_id: str, fact_id: str) -> Fact:
        """The fact stays, but no longer counts as a warning event. Nothing else about a saved fact can change."""
        return self._change_body("facts", case_id, fact_id, Fact, {"event_rule": None})

    def judge_fact(self, case_id: str, fact_id: str, status: str, check: str | None) -> Fact:
        """What the checks by code say about a figure. The figure itself never changes."""
        return self._change_body("facts", case_id, fact_id, Fact, {"status": status, "check": check})

    def move_fact(self, case_id: str, fact_id: str, page_id: str, quote: str, words: str | None = None) -> Fact:
        """Points a fact at the passage that really shows it. The new passage is checked like a new fact's. words: a shorter wording, if the page shows only part of it."""
        self._checked_source(case_id, page_id, quote)
        moved = self._change_body("facts", case_id, fact_id, Fact, {"page_id": page_id, "quote": quote, **({"text_value": words} if words else {})})
        self._update("facts", fact_id, {"page_id": page_id})
        return moved

    def remove_fact(self, case_id: str, fact_id: str) -> None:
        """Only for a fact in words that no page supports, before anything cites it."""
        if any(fact_id in conflict.fact_ids for conflict in self.conflicts(case_id)):
            raise Refused("this fact is part of a recorded conflict")
        with self._write() as db:
            db.execute("DELETE FROM facts WHERE case_id = ? AND id = ?", [case_id, fact_id])

    def add_claim(self, case_id: str, **fields: Any) -> Claim:
        claim = Claim(id=new_id("claim"), **fields)
        self._checked_source(case_id, claim.page_id, claim.quote)
        self._insert("claims", {"id": claim.id, "case_id": case_id, "page_id": claim.page_id, "created_at": now().isoformat(), "body": claim.model_dump(mode="json")})
        return claim

    def claims(self, case_id: str) -> list[Claim]:
        return [Claim(**row["body"]) for row in self._rows("claims", ["id", "body"], case_id=case_id)]

    def _change_body(self, table: str, case_id: str, row_id: str, model: type, changes: dict[str, Any]) -> Any:
        """Reads, checks and saves one record inside one transaction, so two agents can't undo each other's change."""
        with self._write() as db:
            found = self._rows(table, ["id", "body"], db=db, case_id=case_id, id=row_id)
            if not found:
                raise NotFound(f"{table[:-1]} not found")
            checked = model(**{**found[0]["body"], **changes})
            db.execute(f"UPDATE {table} SET body = ? WHERE id = ?", [self._cipher.seal(table, row_id, "body", checked.model_dump(mode="json")), row_id])
        return checked

    def update_claim(self, case_id: str, claim_id: str, **changes: Any) -> Claim:
        return self._change_body("claims", case_id, claim_id, Claim, changes)

    def add_conflict(self, case_id: str, **fields: Any) -> Conflict:
        conflict = Conflict(id=new_id("conf"), **fields)
        known = {fact.id for fact in self.facts(case_id)} | {claim.id for claim in self.claims(case_id)}
        unknown = (set(conflict.fact_ids) | set(conflict.claim_ids)) - known
        if unknown:
            raise Refused(f"unknown fact or claim IDs: {', '.join(sorted(unknown))}")
        self._insert("conflicts", {"id": conflict.id, "case_id": case_id, "created_at": now().isoformat(), "body": conflict.model_dump(mode="json")})
        return conflict

    def conflicts(self, case_id: str) -> list[Conflict]:
        return [Conflict(**row["body"]) for row in self._rows("conflicts", ["id", "body"], case_id=case_id)]

    def update_conflict(self, case_id: str, conflict_id: str, **changes: Any) -> Conflict:
        return self._change_body("conflicts", case_id, conflict_id, Conflict, changes)

    def add_gap(self, case_id: str, **fields: Any) -> Gap:
        gap = Gap(id=new_id("gap"), **fields)
        self._insert("gaps", {"id": gap.id, "case_id": case_id, "created_at": now().isoformat(), "body": gap.model_dump(mode="json")})
        return gap

    def remove_gaps(self, case_id: str, gap_ids: list[str]) -> None:
        """Gaps that the person has filled in."""
        with self._write() as db:
            db.executemany("DELETE FROM gaps WHERE case_id = ? AND id = ?", [(case_id, gap_id) for gap_id in gap_ids])

    def set_gap_reason(self, case_id: str, gap_id: str, reason: str) -> None:
        self._change_body("gaps", case_id, gap_id, Gap, {"reason": reason})

    def gaps(self, case_id: str) -> list[Gap]:
        return [Gap(**row["body"]) for row in self._rows("gaps", ["id", "body"], case_id=case_id)]

    # -------------------------------------------------------------- results
    def _replace(self, table: str, case_id: str, records: list[Any]) -> None:
        sealed = [self._seal_row(table, {"id": record.id, "case_id": case_id, "position": index, "body": record.model_dump(mode="json")}) for index, record in enumerate(records)]
        with self._write() as db:
            db.execute(f"DELETE FROM {table} WHERE case_id = ?", [case_id])
            for row in sealed:
                self._insert_sealed(db, table, row)

    def save_results(self, case_id: str, ratios: list[Ratio], findings: list[Finding]) -> None:
        self.get_case(case_id)
        self._replace("ratios", case_id, ratios)
        self._replace("findings", case_id, findings)

    def ratios(self, case_id: str) -> list[Ratio]:
        return [Ratio(**row["body"]) for row in self._rows("ratios", ["id", "body"], order="position", case_id=case_id)]

    def findings(self, case_id: str) -> list[Finding]:
        return [Finding(**row["body"]) for row in self._rows("findings", ["id", "body"], order="position", case_id=case_id)]

    def add_decision(self, case_id: str, decision: Decision) -> Decision:
        self._insert("decisions", {"id": decision.id, "case_id": case_id, "position": decision.run_number, "created_at": now().isoformat(), "body": decision.model_dump(mode="json")})
        return decision

    def decisions(self, case_id: str) -> list[Decision]:
        return [Decision(**row["body"]) for row in self._rows("decisions", ["id", "body"], case_id=case_id)]

    def clear_decisions(self, case_id: str) -> None:
        with self._write() as db:
            db.execute("DELETE FROM decisions WHERE case_id = ?", [case_id])

    def reset_for_new_run(self, case_id: str) -> None:
        """A new run keeps documents, facts, claims and old reports. Gaps, conflicts and statuses are worked out again."""
        sealed = [(self._cipher.seal("questions", row["id"], "status_reason", None), row["id"]) for row in self._rows("questions", ["id"], case_id=case_id)]
        with self._write() as db:
            for table in ("gaps", "conflicts", "ratios", "findings", "decisions"):
                db.execute(f"DELETE FROM {table} WHERE case_id = ?", [case_id])
            db.executemany("UPDATE questions SET status = 'open', status_reason = ? WHERE id = ?", sealed)

    def start_report(self, case_id: str) -> Report:
        version = len(self._rows("reports", ["id"], case_id=case_id)) + 1
        report = Report(id=new_id("rep"), case_id=case_id, version=version)
        self._insert("reports", {"id": report.id, "case_id": case_id, "position": version, "created_at": now().isoformat(), "version": version,
                                 "language": report.language, "state": report.state, "actions": {}})
        return report

    def save_section(self, case_id: str, report_id: str, section: Section) -> None:
        """Replaces one section. Sentences are separate rows, so each keeps its own citation result.

        Several writers save at once, so the shared actions record is read and changed inside one transaction.
        """
        sealed = [self._seal_row("report_sentences", {"id": sentence.id, "case_id": case_id, "report_id": report_id, "position": index, "section": section.key,
                                                      "body": sentence.model_dump(mode="json")}) for index, sentence in enumerate(section.sentences)]
        actions = [action.model_dump(mode="json") for action in section.actions]
        with self._write() as db:
            found = self._rows("reports", ["id", "actions"], db=db, case_id=case_id, id=report_id)
            if not found:
                raise NotFound("report not found")
            for row in self._rows("report_sentences", ["id", "section"], db=db, case_id=case_id, report_id=report_id):
                if row["section"] == section.key:
                    db.execute("DELETE FROM report_sentences WHERE id = ?", [row["id"]])
            for row in sealed:
                self._insert_sealed(db, "report_sentences", row)
            db.execute("UPDATE reports SET actions = ? WHERE id = ?", [self._cipher.seal("reports", report_id, "actions", {**found[0]["actions"], section.key: actions}), report_id])

    def update_sentence(self, case_id: str, sentence_id: str, **changes: Any) -> Sentence:
        return self._change_body("report_sentences", case_id, sentence_id, Sentence, changes)

    def report(self, case_id: str) -> Report | None:
        """The newest report, with its sections in the order of PRD section 9."""
        found = self._rows("reports", order="position", case_id=case_id)
        if not found:
            return None
        row = found[-1]
        sections: dict[str, Section] = {}
        for key, actions in row["actions"].items():
            sections[key] = Section(key=key, actions=actions)
        for sentence in self._rows("report_sentences", order="position", case_id=case_id, report_id=row["id"]):
            sections.setdefault(sentence["section"], Section(key=sentence["section"])).sentences.append(Sentence(**sentence["body"]))
        order = list(Section.model_fields["key"].annotation.__args__)
        return Report(id=row["id"], case_id=case_id, version=row["version"], language=row["language"], state=row["state"],
                      sections=sorted(sections.values(), key=lambda section: order.index(section.key)))

    def set_report_state(self, case_id: str, report_id: str, state: str) -> None:
        self._one("reports", ["id"], case_id=case_id, id=report_id)
        self._update("reports", report_id, {"state": state})

    # -------------------------------------------------------------- a person's copy of the report
    def report_edit(self, case_id: str, report_id: str) -> dict[str, Any] | None:
        """The person's own copy of one report version, or None. The agents' report is never changed by it."""
        found = self._rows("report_edits", case_id=case_id, report_id=report_id)
        return {**found[-1]["body"], "updated_at": found[-1]["updated_at"]} if found else None

    def save_report_edit(self, case_id: str, report_id: str, body: dict[str, Any]) -> str:
        self._one("reports", ["id"], case_id=case_id, id=report_id)
        saved_at = now().isoformat()
        row = self._seal_row("report_edits", {"id": new_id("edit"), "case_id": case_id, "report_id": report_id, "updated_at": saved_at, "body": body})
        with self._write() as db:
            db.execute("DELETE FROM report_edits WHERE case_id = ? AND report_id = ?", [case_id, report_id])
            self._insert_sealed(db, "report_edits", row)
        return saved_at

    def report_content(self, case_id: str, report_id: str) -> dict[str, Any] | None:
        """The content record of one report version, which every design draws."""
        found = self._rows("report_contents", case_id=case_id, report_id=report_id)
        return found[-1]["body"] if found else None

    def save_report_content(self, case_id: str, report_id: str, body: dict[str, Any]) -> None:
        row = self._seal_row("report_contents", {"id": new_id("cont"), "case_id": case_id, "report_id": report_id, "body": body})
        with self._write() as db:
            db.execute("DELETE FROM report_contents WHERE case_id = ? AND report_id = ?", [case_id, report_id])
            self._insert_sealed(db, "report_contents", row)

    def report_versions(self, case_id: str) -> list[dict[str, Any]]:
        """Every report that was started, the oldest first. kept: everything its screen showed is saved."""
        kept = {row["report_id"] for row in self._rows("report_views", ["report_id"], case_id=case_id)}
        return [{**row, "kept": row["id"] in kept} for row in self._rows("reports", ["id", "version", "state", "created_at"], order="position", case_id=case_id)]

    def report_view(self, case_id: str, report_id: str) -> dict[str, Any] | None:
        """All that the screen of an older version showed: a new run deletes the ratios, findings and decisions themselves."""
        found = self._rows("report_views", case_id=case_id, report_id=report_id)
        return found[-1]["body"] if found else None

    def save_report_view(self, case_id: str, report_id: str, body: dict[str, Any]) -> None:
        row = self._seal_row("report_views", {"id": new_id("view"), "case_id": case_id, "report_id": report_id, "body": body})
        with self._write() as db:
            db.execute("DELETE FROM report_views WHERE case_id = ? AND report_id = ?", [case_id, report_id])
            self._insert_sealed(db, "report_views", row)

    def delete_report_edit(self, case_id: str, report_id: str) -> None:
        with self._write() as db:
            db.execute("DELETE FROM report_edits WHERE case_id = ? AND report_id = ?", [case_id, report_id])

    # -------------------------------------------------------------- the chat about a case
    def add_message(self, case_id: str, body: dict[str, Any]) -> dict[str, Any]:
        self.get_case(case_id)
        message_id, created_at = new_id("msg"), now().isoformat()
        sealed = self._seal_row("messages", {"id": message_id, "case_id": case_id, "position": 0, "created_at": created_at, "body": body})
        with self._write() as db:
            sealed["position"] = db.execute("SELECT coalesce(max(position), 0) + 1 FROM messages WHERE case_id = ?", [case_id]).fetchone()[0]
            self._insert_sealed(db, "messages", sealed)
        return {"id": message_id, "created_at": created_at, **body}

    def messages(self, case_id: str) -> list[dict[str, Any]]:
        return [{"id": row["id"], "created_at": row["created_at"], **row["body"]} for row in self._rows("messages", order="position", case_id=case_id)]

    def clear_messages(self, case_id: str) -> None:
        with self._write() as db:
            db.execute("DELETE FROM messages WHERE case_id = ?", [case_id])

    # -------------------------------------------------------------- runs and logs
    def start_run(self, case_id: str, models: dict[str, Any], settings: dict[str, Any], state: dict[str, Any]) -> str:
        self.get_case(case_id)
        run_id = new_id("run")
        position = len(self._rows("runs", ["id"], case_id=case_id)) + 1
        self._insert("runs", {"id": run_id, "case_id": case_id, "position": position, "started_at": now().isoformat(), "ended_at": None, "models": models, "settings": settings, "state": state})
        return run_id

    def latest_run(self, case_id: str) -> dict[str, Any] | None:
        found = self._rows("runs", order="position", case_id=case_id)
        return found[-1] if found else None

    def runs(self, case_id: str) -> list[dict[str, Any]]:
        return self._rows("runs", order="position", case_id=case_id)

    def save_run(self, run_id: str, *, state: dict[str, Any] | None = None, error: str | None = None, ended: bool = False) -> None:
        changes: dict[str, Any] = {}
        if state is not None:
            changes["state"] = state
        if error is not None:
            changes["error"] = error
        if ended:
            changes["ended_at"] = now().isoformat()
        if changes:
            self._update("runs", run_id, changes)

    def log_call(self, case_id: str, run_id: str | None, *, agent: str, tool: str, input: Any, result: Any, error: str | None, milliseconds: int) -> None:
        self._insert("tool_calls", {"id": new_id("call"), "case_id": case_id, "run_id": run_id, "created_at": now().isoformat(), "agent": agent, "tool": tool,
                                    "input": input, "result": result, "error": error, "milliseconds": milliseconds})

    def calls(self, case_id: str) -> list[dict[str, Any]]:
        return self._rows("tool_calls", case_id=case_id)

    # -------------------------------------------------------------- counts for the progress screen
    def counts(self, case_id: str) -> dict[str, int]:
        with self._borrow() as db:
            total = lambda query: db.execute(query, [case_id]).fetchone()[0]  # noqa: E731
            return {
                "questions_answered": total("SELECT count(*) FROM questions WHERE case_id = ? AND status IN ('verified', 'single_source')"),
                "questions_total": total("SELECT count(*) FROM questions WHERE case_id = ?"),
                "sources_read": total("SELECT count(*) FROM documents WHERE case_id = ?"),
                "facts": total("SELECT count(*) FROM facts WHERE case_id = ?"),
                "conflicts": total("SELECT count(*) FROM conflicts WHERE case_id = ?"),
                "gaps": total("SELECT count(*) FROM gaps WHERE case_id = ?"),
            }

    def company_names(self) -> list[Company]:
        """Companies in this owner's saved cases, for find_company."""
        return [Company(**row["company"]) for row in self._rows("cases", ["id", "company"])]
