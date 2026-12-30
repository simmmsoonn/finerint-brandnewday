"""Background runs, one per case. Each holds the owner's key until it ends, even after a logout."""
from __future__ import annotations

import threading
from typing import Callable

from ..data.sessions import Owner, SessionStore
from ..data.store import RUNNING
from .context import Context, Progress, Services
from .graph import run_case


class Jobs:
    def __init__(self, sessions: SessionStore, services: Services | None = None, progress: Progress | None = None, runner: Callable[[Context], None] = run_case):
        self._sessions = sessions
        self.services = services or Services()
        self.progress = progress or Progress()
        self._runner = runner
        self._running: dict[tuple[str, str], tuple[threading.Thread, threading.Event]] = {}
        self._lock = threading.Lock()

    def is_running(self, owner: Owner, case_id: str) -> bool:
        with self._lock:
            job = self._running.get((owner.user_id, case_id))
            return job is not None and job[0].is_alive()

    def start(self, owner: Owner, case_id: str) -> bool:
        """Starts or continues a case from its saved stage. False if it is already running."""
        key, stop = (owner.user_id, case_id), threading.Event()
        with self._lock:
            job = self._running.get(key)
            if job is not None and job[0].is_alive():
                return False
            self._sessions.hold(owner)
            thread = threading.Thread(target=self._run, args=(owner, case_id, stop), name="case-run", daemon=True)
            self._running[key] = (thread, stop)
            thread.start()
        return True

    def _run(self, owner: Owner, case_id: str, stop: threading.Event) -> None:
        try:
            self._runner(Context(owner.store, case_id, stop, self.services, self.progress, owner.user_id))
        finally:
            self._sessions.release(owner)

    def stop(self, owner: Owner, case_id: str, *, wait: bool = False) -> bool:
        with self._lock:
            job = self._running.get((owner.user_id, case_id))
        if job is None or not job[0].is_alive():
            return False
        job[1].set()
        if wait:
            job[0].join(timeout=30)
        return True

    def resume_all(self, owner: Owner) -> None:
        """After a restart the key is only available again at login, so interrupted runs continue then."""
        for case in owner.store.list_cases():
            waiting = case.stage == "intake" and (case.pending_question or owner.store.latest_run(case.id) is None)
            if case.stage in RUNNING and not waiting:
                self.start(owner, case.id)

    def close(self) -> None:
        with self._lock:
            jobs = list(self._running.values())
        for _, stop in jobs:
            stop.set()
        for thread, _ in jobs:
            thread.join(timeout=5)
