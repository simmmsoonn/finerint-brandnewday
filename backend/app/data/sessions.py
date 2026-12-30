"""Login sessions, in memory only. An owner's unlocked key lives here until the last session and job have ended."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass, field

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .accounts import UnlockedOwner
from .store import OwnerStore


@dataclass
class Owner:
    """The logged-in owner. Agents and routes get this object, never a key or a file path."""
    user_id: str
    name: str
    email: str
    store: OwnerStore = field(repr=False)
    holders: int = 0  # Open sessions plus running jobs


@dataclass
class _Session:
    owner: Owner
    expires: float


class SessionStore:
    def __init__(self, master_key: bytes, hours: int, clock=time.monotonic):
        self._signing_key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"finerint/session-cookie/v1").derive(master_key)
        self._seconds = hours * 3600
        self._clock = clock
        self._sessions: dict[str, _Session] = {}
        self._owners: dict[str, Owner] = {}
        self._lock = threading.RLock()

    def _sign(self, token: str) -> str:
        return hmac.new(self._signing_key, token.encode(), hashlib.sha256).hexdigest()

    def _read(self, signed: str) -> str | None:
        token, _, signature = signed.partition(".")
        if not token or not hmac.compare_digest(signature.encode(), self._sign(token).encode()):
            return None
        return hashlib.sha256(token.encode()).hexdigest()

    def open(self, unlocked: UnlockedOwner) -> str:
        """Starts a session and returns its signed token."""
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._drop_expired()
            owner = self._owners.get(unlocked.user_id)
            if owner is None:
                owner = Owner(unlocked.user_id, unlocked.name, unlocked.email, OwnerStore(unlocked.database, unlocked.key))
                self._owners[unlocked.user_id] = owner
            owner.holders += 1
            self._sessions[hashlib.sha256(token.encode()).hexdigest()] = _Session(owner, self._clock() + self._seconds)
        return f"{token}.{self._sign(token)}"

    def owner(self, signed: str | None) -> Owner | None:
        if not signed:
            return None
        with self._lock:
            self._drop_expired()
            session = self._sessions.get(self._read(signed) or "")
            return session.owner if session else None

    def close(self, signed: str) -> None:
        with self._lock:
            session = self._sessions.pop(self._read(signed) or "", None)
            if session:
                self._release(session.owner)

    def close_user(self, user_id: str) -> None:
        """Ends every session of one person, after their password changed. A running job goes on."""
        with self._lock:
            for name in [name for name, session in self._sessions.items() if session.owner.user_id == user_id]:
                self._release(self._sessions.pop(name).owner)

    def hold(self, owner: Owner) -> None:
        """A running job keeps the key until it calls release, even if the user logs out."""
        with self._lock:
            owner.holders += 1

    def release(self, owner: Owner) -> None:
        with self._lock:
            self._release(owner)

    def _release(self, owner: Owner) -> None:
        owner.holders -= 1
        if owner.holders <= 0:
            self._owners.pop(owner.user_id, None)
            owner.store.close()

    def _drop_expired(self) -> None:
        for name in [name for name, session in self._sessions.items() if session.expires <= self._clock()]:
            self._release(self._sessions.pop(name).owner)

    def close_all(self) -> None:
        with self._lock:
            self._sessions.clear()
            for owner in list(self._owners.values()):
                owner.store.close()
            self._owners.clear()
