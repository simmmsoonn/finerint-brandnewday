"""AES-256-GCM for every stored value (PRD 7.7). Only data/store.py and data/accounts.py call this module."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

NONCE_BYTES = 12
KEY_BYTES = 32
_VERSION = b"\x01"
_JSON, _BYTES = b"j", b"b"


class DecryptionError(Exception):
    """Wrong key, or the stored value was changed or moved. The value is never returned."""


class KeyDropped(Exception):
    """The owner's key was cleared at logout, expiry or the end of the job."""


def new_key() -> bytes:
    return secrets.token_bytes(KEY_BYTES)


def _place(table: str, row_id: str, column: str) -> bytes:
    # JSON keeps the three parts apart, so ("ab", "c") can never look like ("a", "bc").
    return json.dumps([table, row_id, column], separators=(",", ":"), ensure_ascii=False).encode()


class Cipher:
    """Encrypts and decrypts values for one owner. Each value is tied to its table, row and column."""

    def __init__(self, key: bytes):
        if len(key) != KEY_BYTES:
            raise ValueError("a data key must be 32 bytes")
        self._aead: AESGCM | None = AESGCM(key)
        # A separate key for fingerprints, so one key is never used for two purposes.
        self._fingerprint_key: bytes | None = HKDF(
            algorithm=hashes.SHA256(), length=KEY_BYTES, salt=None, info=b"finerint/document-fingerprint/v1"
        ).derive(key)

    def __repr__(self) -> str:
        return "Cipher(<key hidden>)"

    def _ready(self) -> AESGCM:
        if self._aead is None:
            raise KeyDropped("this owner's data is locked. Log in again")
        return self._aead

    def seal_bytes(self, table: str, row_id: str, column: str, plain: bytes) -> bytes:
        aead = self._ready()
        nonce = secrets.token_bytes(NONCE_BYTES)
        return _VERSION + nonce + aead.encrypt(nonce, plain, _place(table, row_id, column))

    def open_bytes(self, table: str, row_id: str, column: str, sealed: bytes) -> bytes:
        aead = self._ready()
        if not isinstance(sealed, bytes) or len(sealed) < 1 + NONCE_BYTES + 16 or sealed[:1] != _VERSION:
            raise DecryptionError(f"{table}.{column} does not hold an encrypted value")
        nonce, body = sealed[1 : 1 + NONCE_BYTES], sealed[1 + NONCE_BYTES :]
        try:
            return aead.decrypt(nonce, body, _place(table, row_id, column))
        except InvalidTag as error:
            raise DecryptionError(f"{table}.{column} was changed, moved, or locked with another key") from error

    def seal(self, table: str, row_id: str, column: str, value: Any) -> bytes:
        if isinstance(value, (bytes, bytearray)):
            plain = _BYTES + bytes(value)
        else:
            # Some PDFs and model answers hold half an emoji, which no text file can store. It becomes a question mark
            plain = _JSON + json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode(errors="replace")
        return self.seal_bytes(table, row_id, column, plain)

    def open(self, table: str, row_id: str, column: str, sealed: bytes) -> Any:
        plain = self.open_bytes(table, row_id, column, sealed)
        return plain[1:] if plain[:1] == _BYTES else json.loads(plain[1:])

    def fingerprint(self, content: bytes) -> str:
        if self._fingerprint_key is None:
            raise KeyDropped("this owner's data is locked. Log in again")
        return hmac.new(self._fingerprint_key, content, hashlib.sha256).hexdigest()

    def forget(self) -> None:
        self._aead = None
        self._fingerprint_key = None
