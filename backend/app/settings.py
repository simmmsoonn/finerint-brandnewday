"""Loads the YAML configuration (exact decimals, never floats) and the secrets from backend/.env."""
from __future__ import annotations

import base64
import binascii
import os
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values

BACKEND = Path(__file__).resolve().parent.parent
CONFIG = BACKEND / "config"


class _DecimalLoader(yaml.SafeLoader):
    """Reads 0.217 as Decimal('0.217'), so no threshold ever passes through a float."""


_DecimalLoader.add_constructor(
    "tag:yaml.org,2002:float", lambda loader, node: Decimal(loader.construct_scalar(node).replace("_", ""))
)


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return yaml.load(handle, Loader=_DecimalLoader)  # noqa: S506 - subclass of SafeLoader


@lru_cache(maxsize=1)
def config() -> dict[str, Any]:
    return load_yaml(CONFIG / "settings.yaml")


@lru_cache(maxsize=1)
def report_formats() -> dict[str, Any]:
    """What each type of report must show."""
    return load_yaml(CONFIG / "report_formats.yaml")


@lru_cache(maxsize=1)
def figure_names() -> dict[str, dict[str, Any]]:
    return load_yaml(CONFIG / "figures.yaml")["figures"]


@lru_cache(maxsize=1)
def warning_words() -> dict[str, Any]:
    """The words that code looks for, in case no agent named a serious event."""
    return load_yaml(CONFIG / "events.yaml")["look_for"]


@lru_cache(maxsize=1)
def event_rules() -> dict[str, dict[str, Any]]:
    return {str(code): rule for code, rule in load_yaml(CONFIG / "events.yaml")["events"].items()}


@lru_cache(maxsize=4)
def checklist(goal: str) -> list[dict[str, Any]]:
    """Shared questions first, then the goal's own."""
    shared = load_yaml(CONFIG / "checklists" / "shared.yaml")["questions"]
    questions = shared + load_yaml(CONFIG / "checklists" / f"{goal}.yaml")["questions"]
    for question in questions:
        question["critical"] = question["critical"] and goal in question.get("critical_goals", [goal])
        if isinstance(number := question.get("critical_number"), dict):
            question["critical_number"] = number.get(goal)
    return questions


def figures_for(rule: dict[str, Any], company_type: str = "ordinary") -> list[str]:
    """The figure names one checklist question needs. Banks and insurers have their own (A4.9)."""
    return rule.get(f"{company_type}_figures", rule.get("figures", []))


class ConfigurationError(RuntimeError):
    """A required secret is missing or malformed. The message never contains the value."""


@dataclass(frozen=True)
class Secrets:
    master_key: bytes = field(repr=False)
    tavily_api_key: str = field(repr=False, default="")
    llm_api_key: str = field(repr=False, default="")
    llm_provider: str = "scnet"
    llm_base_url: str = ""
    sec_contact_email: str = ""
    market_data_key: str = field(repr=False, default="")  # For closing prices. Without it the person types the price
    openfigi_key: str = field(repr=False, default="")  # For stock codes. It works without one, with fewer requests
    data_dir: Path = BACKEND / "var"
    frontend_origin: str = "http://localhost:5173"
    cookie_secure: bool = False
    google_client_id: str = ""  # Public: every visitor's browser sees it
    smtp_host: str = ""  # For "forgot password" emails
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = field(repr=False, default="")
    mail_from: str = ""
    allowed_emails: frozenset[str] = frozenset()  # Empty: every Google account may sign in


def parse_master_key(text: str) -> bytes:
    try:
        key = base64.urlsafe_b64decode(text.encode())
    except (binascii.Error, ValueError) as error:
        raise ConfigurationError("APP_MASTER_KEY is not URL-safe base64") from error
    if len(key) != 32:
        raise ConfigurationError("APP_MASTER_KEY must hold exactly 32 bytes")
    return key


@lru_cache(maxsize=1)
def secrets() -> Secrets:
    # Real environment variables win over the file, so a server's secret store can supply them.
    values = {**dotenv_values(BACKEND / ".env"), **os.environ}
    if not values.get("APP_MASTER_KEY"):
        raise ConfigurationError("APP_MASTER_KEY is missing. See backend/.env.example")
    data_dir = Path(values.get("DATA_DIR") or "var")
    return Secrets(
        master_key=parse_master_key(values["APP_MASTER_KEY"]),
        tavily_api_key=values.get("TAVILY_API_KEY") or "",
        llm_api_key=values.get("LLM_API_KEY") or "",
        llm_provider=values.get("LLM_PROVIDER") or "scnet",
        llm_base_url=values.get("LLM_BASE_URL") or "",
        sec_contact_email=values.get("SEC_CONTACT_EMAIL") or "",
        market_data_key=(values.get("MARKETSTACK_API_KEY") or "").strip(),
        openfigi_key=(values.get("OPENFIGI_API_KEY") or "").strip(),
        data_dir=data_dir if data_dir.is_absolute() else BACKEND / data_dir,
        frontend_origin=values.get("FRONTEND_ORIGIN") or "http://localhost:5173",
        cookie_secure=(values.get("COOKIE_SECURE") or "").lower() == "true",
        google_client_id=(values.get("GOOGLE_CLIENT_ID") or "").strip(),
        smtp_host=(values.get("SMTP_HOST") or "").strip(),
        smtp_port=int(values.get("SMTP_PORT") or 587),
        smtp_user=(values.get("SMTP_USER") or "").strip(),
        smtp_password=values.get("SMTP_PASSWORD") or "",
        mail_from=(values.get("MAIL_FROM") or "").strip(),
        allowed_emails=frozenset(email.strip().casefold() for email in (values.get("ALLOWED_EMAILS") or "").split(",") if email.strip()),
    )
