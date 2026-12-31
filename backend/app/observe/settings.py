"""Switches for the internal logs and for Langfuse, from the environment or backend/.env. Nothing here needs the master key."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

from ..settings import BACKEND


@dataclass(frozen=True)
class ObserveSettings:
    log_enabled: bool = True
    log_dir: Path = BACKEND / "logs" / "eval"
    log_full: bool = False  # Whole prompts, answers and tool results. Text from uploaded files is still left out
    langfuse_enabled: bool = True
    langfuse_public_key: str = ""
    langfuse_secret_key: str = field(repr=False, default="")
    langfuse_base_url: str = ""
    langfuse_content: bool = False  # Send words to Langfuse too, not only names, times, tokens and errors
    langfuse_environment: str = "development"


def _yes(text: str | None, default: bool) -> bool:
    return default if text is None or not text.strip() else text.strip().lower() in ("1", "true", "yes", "on")


def observe_settings() -> ObserveSettings:
    values = {**dotenv_values(BACKEND / ".env"), **os.environ}
    folder = Path(values.get("EVAL_LOG_DIR") or "logs/eval")
    return ObserveSettings(
        log_enabled=_yes(values.get("EVAL_LOG_ENABLED"), True),
        log_dir=folder if folder.is_absolute() else BACKEND / folder,
        log_full=_yes(values.get("EVAL_LOG_FULL"), False),
        langfuse_enabled=_yes(values.get("LANGFUSE_ENABLED"), True),
        langfuse_public_key=(values.get("LANGFUSE_PUBLIC_KEY") or "").strip(),
        langfuse_secret_key=(values.get("LANGFUSE_SECRET_KEY") or "").strip(),
        langfuse_base_url=(values.get("LANGFUSE_BASE_URL") or "").strip().rstrip("/"),
        langfuse_content=_yes(values.get("LANGFUSE_SEND_CONTENT"), False),
        langfuse_environment=(values.get("LANGFUSE_TRACING_ENVIRONMENT") or "development").strip(),
    )
