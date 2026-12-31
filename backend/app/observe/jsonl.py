"""One file for each run, one JSON object on each line. For internal evaluation only: no route, page or event ever reads it."""
from __future__ import annotations

import json
import logging
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

log = logging.getLogger("finerint")


class JsonlFile:
    """Every line is written and flushed at once, so a crash loses nothing that already happened."""

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._file = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("a", encoding="utf-8", newline="\n")
        except OSError as error:
            log.warning("The evaluation log can't be written (%s). The run goes on without it", type(error).__name__)

    def write(self, line: dict[str, Any]) -> None:
        with self._lock:
            if self._file is None:
                return
            try:
                self._file.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
                self._file.flush()
            except (OSError, ValueError, TypeError) as error:  # A full disk must never end a run
                log.warning("A line of the evaluation log was lost (%s)", type(error).__name__)

    def close(self) -> None:
        with self._lock:
            if self._file is not None:
                self._file.close()
                self._file = None


def path_for(folder: Path, kind: str, case_id: str, run_id: str) -> Path:
    """20261231T093000Z_lender_case_ab12_run_cd34.jsonl. A run that goes on after the approval keeps its file."""
    old = sorted(folder.glob(f"*_{case_id}_{run_id}.jsonl")) if folder.is_dir() else []
    return old[0] if old else folder / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}_{kind}_{case_id}_{run_id}.jsonl"


def read(path: Path) -> list[dict[str, Any]]:
    """The lines of a log. A line that a crash cut off is left out."""
    lines = []
    if path.is_file():
        for text in path.read_text(encoding="utf-8").splitlines():
            try:
                lines.append(json.loads(text))
            except json.JSONDecodeError:
                continue
    return lines


def forget_case(folder: Path, case_id: str) -> int:
    """Deletes the logs of a case that its owner deleted."""
    removed = 0
    for path in folder.glob(f"*_{case_id}_*.jsonl") if folder.is_dir() else ():
        try:
            path.unlink()
            removed += 1
        except OSError as error:
            log.warning("An evaluation log couldn't be deleted (%s)", type(error).__name__)
    return removed
