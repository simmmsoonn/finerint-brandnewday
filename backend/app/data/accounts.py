"""Logins, and each owner's data key locked with the master key. Holds no case data (PRD 7.7)."""
from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .encryption import Cipher, new_key
from .store import new_id, now

_hasher = PasswordHasher()
# Checked when the user doesn't exist, so a wrong name takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash("no such user")


class UsernameTaken(Exception):
    pass


class WrongLogin(Exception):
    pass


@dataclass(frozen=True)
class UnlockedOwner:
    user_id: str
    username: str
    database: Path
    key: bytes = field(repr=False)


class AccountStore:
    def __init__(self, folder: Path, master_key: bytes):
        self._folder = Path(folder)
        (self._folder / "owners").mkdir(parents=True, exist_ok=True)
        self._path = self._folder / "accounts.db"
        self._lock = Cipher(master_key)
        self._writing = threading.Lock()
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS owners (user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, database_file TEXT NOT NULL UNIQUE, locked_key BLOB NOT NULL)")

    def _connect(self) -> "_Closing":
        return _Closing(self._path)

    def register(self, username: str, password: str) -> str:
        user_id = new_id("user")
        password_hash = _hasher.hash(password)
        locked = self._lock.seal_bytes("owners", user_id, "locked_key", new_key())
        with self._writing, self._connect() as db:
            try:
                db.execute("INSERT INTO users VALUES (?, ?, ?, ?)", [user_id, username, password_hash, now().isoformat()])
            except sqlite3.IntegrityError as error:
                raise UsernameTaken("that username is taken") from error
            db.execute("INSERT INTO owners VALUES (?, ?, ?)", [user_id, f"{new_id('owner')}.db", locked])
        return user_id

    def login(self, username: str, password: str) -> UnlockedOwner:
        """Checks the password first. Only then is the owner's key unlocked."""
        with self._connect() as db:
            row = db.execute("SELECT users.id, username, password_hash, database_file, locked_key FROM users JOIN owners ON user_id = users.id WHERE username = ?", [username]).fetchone()
        try:
            _hasher.verify(row[2] if row else _DUMMY_HASH, password)
        except (VerificationError, InvalidHashError) as error:
            raise WrongLogin("the username or password is wrong") from error
        if row is None:
            raise WrongLogin("the username or password is wrong")
        if _hasher.check_needs_rehash(row[2]):
            with self._writing, self._connect() as db:
                db.execute("UPDATE users SET password_hash = ? WHERE id = ?", [_hasher.hash(password), row[0]])
        key = self._lock.open_bytes("owners", row[0], "locked_key", row[4])
        return UnlockedOwner(row[0], row[1], self._folder / "owners" / row[3], key)


class _Closing:
    """A connection that commits (or rolls back) and closes, so no file handle is left open."""

    def __init__(self, path: Path):
        self._db = sqlite3.connect(path, timeout=20)
        self._db.execute("PRAGMA foreign_keys=ON")

    def __enter__(self) -> sqlite3.Connection:
        return self._db

    def __exit__(self, kind: object, *_: object) -> None:
        self._db.rollback() if kind else self._db.commit()
        self._db.close()
