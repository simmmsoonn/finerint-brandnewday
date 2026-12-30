"""Accounts, and each owner's data key locked with the master key. Holds no case data (PRD 7.7).

One person has one account, and can open it with Google, with an email address and a password, or with both.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .encryption import Cipher, new_key
from .google import GoogleUser
from .store import new_id, now

_hasher = PasswordHasher()
# Checked when there is no such account, so a wrong address takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash("no such account")
_COLUMNS = "id, google_fingerprint, email_fingerprint, password_hash, email_confirmed, profile, database_file, locked_key"


class EmailTaken(Exception):
    pass


class WrongLogin(Exception):
    pass


@dataclass(frozen=True)
class UnlockedOwner:
    user_id: str
    name: str
    email: str
    database: Path
    key: bytes = field(repr=False)
    password_removed: bool = False  # Google proved whose address it is, so an unconfirmed password no longer works


class AccountStore:
    """Google's account number and the email address are stored as keyed fingerprints. The name and the address itself are encrypted."""

    def __init__(self, folder: Path, master_key: bytes):
        self._folder = Path(folder)
        (self._folder / "owners").mkdir(parents=True, exist_ok=True)
        # A new file. An accounts.db from the first builds is left alone.
        self._path = self._folder / "people.db"
        self._lock = Cipher(master_key)
        self._fingerprint_key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"finerint/google-account/v1").derive(master_key)
        self._writing = threading.Lock()
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            found = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'users'").fetchone()
            db.execute("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, google_fingerprint TEXT UNIQUE, email_fingerprint TEXT UNIQUE, password_hash TEXT, email_confirmed INTEGER NOT NULL, profile BLOB NOT NULL, database_file TEXT NOT NULL UNIQUE, locked_key BLOB NOT NULL, created_at TEXT NOT NULL)")
            if not found:
                self._bring_google_accounts(db)

    def _connect(self) -> "_Closing":
        return _Closing(self._path)

    def _bring_google_accounts(self, db: sqlite3.Connection) -> None:
        """Copies accounts from the build that had Google only. That file isn't changed."""
        before = self._folder / "google_accounts.db"
        if not before.exists():
            return
        with _Closing(before) as old:
            rows = old.execute("SELECT id, google_fingerprint, profile, database_file, locked_key, created_at FROM users").fetchall()
        for user_id, mark, profile, file, key, made in rows:
            email = json.loads(self._lock.open_bytes("users", user_id, "profile", profile))["email"]
            db.execute("INSERT OR IGNORE INTO users VALUES (?, ?, ?, NULL, 1, ?, ?, ?, ?)", [user_id, mark, self._email_mark(email), profile, file, key, made])

    def _mark(self, text: str) -> str:
        return hmac.new(self._fingerprint_key, text.encode(), hashlib.sha256).hexdigest()

    def _email_mark(self, email: str) -> str:
        return self._mark(f"email:{email.strip().casefold()}")

    def _find(self, db: sqlite3.Connection, column: str, value: str) -> dict | None:
        row = db.execute(f"SELECT {_COLUMNS} FROM users WHERE {column} = ?", [value]).fetchone()
        return dict(zip(_COLUMNS.split(", "), row)) if row else None

    def _make(self, db: sqlite3.Connection, *, google: str | None, email_mark: str | None, password_hash: str | None, confirmed: bool, name: str, email: str) -> dict:
        user_id = new_id("user")
        db.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [user_id, google, email_mark, password_hash, int(confirmed), self._profile(user_id, name, email), f"{new_id('owner')}.db", self._lock.seal_bytes("users", user_id, "locked_key", new_key()), now().isoformat()])
        return self._find(db, "id", user_id)

    def _profile(self, user_id: str, name: str, email: str) -> bytes:
        return self._lock.seal_bytes("users", user_id, "profile", json.dumps({"name": name, "email": email}).encode())

    def _open(self, row: dict, **rest: bool) -> UnlockedOwner:
        person = json.loads(self._lock.open_bytes("users", row["id"], "profile", row["profile"]))
        return UnlockedOwner(row["id"], person["name"], person["email"], self._folder / "owners" / row["database_file"], self._lock.open_bytes("users", row["id"], "locked_key", row["locked_key"]), **rest)

    # -------------------------------------------------------------- Google
    def sign_in(self, person: GoogleUser) -> UnlockedOwner:
        """Opens the account of this Google user, and makes one on the first visit. Call it only with a checked sign-in.

        If the address already has an account with a password, both ways open that account. A password on an address that was never
        confirmed is removed first: anyone could have made it, to wait for the real owner.
        """
        google, email_mark, removed = self._mark(person.google_id), self._email_mark(person.email), False
        with self._writing, self._connect() as db:
            row, same_email = self._find(db, "google_fingerprint", google), self._find(db, "email_fingerprint", email_mark)
            if row is None and same_email and same_email["google_fingerprint"] is None:
                removed = bool(same_email["password_hash"]) and not same_email["email_confirmed"]
                db.execute("UPDATE users SET google_fingerprint = ?, email_confirmed = 1, password_hash = ? WHERE id = ?", [google, None if removed else same_email["password_hash"], same_email["id"]])
                row = same_email
            elif row is None:
                row = self._make(db, google=google, email_mark=None if same_email else email_mark, password_hash=None, confirmed=True, name=person.name, email=person.email)
            elif same_email is None:  # The address changed at Google
                db.execute("UPDATE users SET email_fingerprint = ? WHERE id = ?", [email_mark, row["id"]])
            db.execute("UPDATE users SET profile = ? WHERE id = ?", [self._profile(row["id"], person.name, person.email), row["id"]])
            return self._open(self._find(db, "id", row["id"]), password_removed=removed)

    # -------------------------------------------------------------- email address and password
    def register(self, email: str, password: str, name: str | None = None) -> UnlockedOwner:
        password_hash, email = _hasher.hash(password), email.strip()
        with self._writing, self._connect() as db:
            if self._find(db, "email_fingerprint", self._email_mark(email)):
                raise EmailTaken("this address already has an account")
            return self._open(self._make(db, google=None, email_mark=self._email_mark(email), password_hash=password_hash, confirmed=False, name=(name or "").strip() or email.split("@")[0], email=email))

    def login(self, email: str, password: str) -> UnlockedOwner:
        """Checks the password first. Only then is the owner's key unlocked."""
        with self._connect() as db:
            row = self._find(db, "email_fingerprint", self._email_mark(email))
        stored = row["password_hash"] if row else None
        try:
            _hasher.verify(stored or _DUMMY_HASH, password)
        except (VerificationError, InvalidHashError) as error:
            raise WrongLogin("the address or password is wrong") from error
        if not stored:
            raise WrongLogin("the address or password is wrong")
        if _hasher.check_needs_rehash(stored):
            with self._writing, self._connect() as db:
                db.execute("UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?", [_hasher.hash(password), row["id"], stored])
        return self._open(row)

    def find_email(self, email: str) -> tuple[str, str] | None:
        """The account ID and the address as stored, for a reset email."""
        with self._connect() as db:
            row = self._find(db, "email_fingerprint", self._email_mark(email))
        return (row["id"], json.loads(self._lock.open_bytes("users", row["id"], "profile", row["profile"]))["email"]) if row else None

    def set_password(self, user_id: str, password: str) -> UnlockedOwner:
        """After a link from an email: that also confirms the address. A Google account gets a password this way too."""
        password_hash = _hasher.hash(password)
        with self._writing, self._connect() as db:
            db.execute("UPDATE users SET password_hash = ?, email_confirmed = 1 WHERE id = ?", [password_hash, user_id])
            return self._open(self._find(db, "id", user_id))


class _Closing:
    """A connection that commits (or rolls back) and closes, so no file handle is left open."""

    def __init__(self, path: Path):
        self._db = sqlite3.connect(path, timeout=20)

    def __enter__(self) -> sqlite3.Connection:
        return self._db

    def __exit__(self, kind: object, *_: object) -> None:
        self._db.rollback() if kind else self._db.commit()
        self._db.close()
