"""Sends the "forgot password" email, and keeps the one-time codes in it."""
from __future__ import annotations

import hashlib
import logging
import secrets
import smtplib
import threading
import time
from email.message import EmailMessage
from typing import Callable

from ..settings import Secrets
from .net import tls

log = logging.getLogger("finerint")


def send_reset(keys: Secrets, address: str, link: str) -> None:
    """Never raises: the person must not learn from an error whether the address has an account."""
    message = EmailMessage()
    message.set_content(f"Someone asked to set a new password for your Fine Print account.\n\nOpen this link within 30 minutes. It works once:\n{link}\n\nIf it wasn't you, ignore this email. Your password stays the same.\n")
    try:
        message["Subject"], message["From"], message["To"] = "Set a new password for Fine Print", keys.mail_from or keys.smtp_user, address
        if keys.smtp_port == 465:
            server = smtplib.SMTP_SSL(keys.smtp_host, 465, timeout=20, context=tls())
        else:
            server = smtplib.SMTP(keys.smtp_host, keys.smtp_port, timeout=20)
        with server:
            if keys.smtp_port != 465:
                server.starttls(context=tls())
            if keys.smtp_user:
                server.login(keys.smtp_user, keys.smtp_password)
            server.send_message(message)
    except Exception as error:  # noqa: BLE001 - also an address that can't be written in an email
        log.error("a reset email couldn't be sent: %s", type(error).__name__)  # Never the address or the link


class ResetCodes:
    """One-time codes, kept in memory as fingerprints. A restart ends them, and the person asks again."""

    def __init__(self, seconds: int = 1800, clock: Callable[[], float] = time.monotonic):
        self._seconds, self._clock = seconds, clock
        self._open: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def new(self, user_id: str) -> str:
        code = secrets.token_urlsafe(32)
        with self._lock:  # An older code for the same person stops working
            self._open = {mark: held for mark, held in self._open.items() if held[1] > self._clock() and held[0] != user_id}
            self._open[hashlib.sha256(code.encode()).hexdigest()] = (user_id, self._clock() + self._seconds)
        return code

    def use(self, code: str) -> str | None:
        with self._lock:
            user_id, end = self._open.pop(hashlib.sha256(code.encode()).hexdigest(), ("", 0.0))
        return user_id if end > self._clock() else None
