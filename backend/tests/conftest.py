from __future__ import annotations

import os
import tempfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.data.encryption import new_key
from app.data.store import OwnerStore, new_id, now
from app.main import create_app
from app.observe import langfuse_sink
from app.schemas import Case, Company, Intake, Question
from app.settings import Secrets, checklist
from app.tools.market import MarketData
from app.tools.openfigi import OpenFigi
from app.tools.services import Wikidata

from . import google_double

# Before anything runs, also fixtures that several tests share: no test writes into the real log folder or sends anything to Langfuse, whatever backend/.env says.
os.environ["EVAL_LOG_DIR"] = tempfile.mkdtemp(prefix="finerint-eval-logs-")
os.environ["LANGFUSE_ENABLED"] = "false"

GDS = "GDS Holdings Limited"


def pytest_collection_modifyitems(config, items):
    if "live" in (config.option.markexpr or "") or os.environ.get("RUN_LIVE"):
        return
    for item in items:
        if "live" in item.keywords:
            item.add_marker(pytest.mark.skip(reason="needs real services: run pytest -m live"))


@pytest.fixture(autouse=True)
def quiet_observation(tmp_path, monkeypatch):
    """Each test has a log folder of its own."""
    monkeypatch.setenv("EVAL_LOG_DIR", str(tmp_path / "eval-logs"))
    monkeypatch.setenv("LANGFUSE_ENABLED", "false")
    monkeypatch.setattr(MarketData, "yahoo", False)  # Nor asks a real price service
    monkeypatch.setattr(OpenFigi, "on", False)  # Nor a real service for stock codes
    monkeypatch.setattr(Wikidata, "on", False)  # Nor for websites
    langfuse_sink.shutdown()
    yield
    langfuse_sink.shutdown()


@pytest.fixture
def key() -> bytes:
    return new_key()


@pytest.fixture
def store(tmp_path, key):
    opened = OwnerStore(tmp_path / "owner.db", key)
    yield opened
    opened.close()


def make_case(goal="lender", name=GDS, as_of=date(2026, 12, 29), **rest) -> Case:
    company = rest.pop("company", None) or Company(legal_name=name, stock_code="9698.HK", place_of_registration="Cayman Islands", listed_on_hkex=True, confirmed_by_user=True)
    return Case(id=new_id("case"), created_at=now(), goal=goal, borrower_type=rest.pop("borrower_type", "large" if goal == "lender" else None), company=company, as_of_date=as_of, intake=rest.pop("intake", Intake()), **rest)


def make_questions(goal: str, status="verified", **changed) -> list[Question]:
    return [Question(id=rule["id"], text=rule["text"], order=index, researcher=rule["researcher"], critical=rule["critical"], status=changed.get(rule["id"].replace("-", "_"), status))
            for index, rule in enumerate(checklist(goal))]


@pytest.fixture
def app(tmp_path):
    return create_app(Secrets(master_key=new_key(), data_dir=tmp_path / "var", sec_contact_email="test@example.com", google_client_id="test-client"), verify=google_double.verify)


@pytest.fixture
def client(app):
    with TestClient(app, base_url="http://localhost:8000") as opened:
        yield opened


def register(client: TestClient, name: str) -> dict[str, str]:
    """Signs a user in and returns their Bearer header. The cookie is dropped so tests can mix users."""
    reply = google_double.sign_in(client, name)
    assert reply.status_code == 200, reply.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {reply.json()['token']}"}
