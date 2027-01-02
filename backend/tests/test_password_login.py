"""Email and password beside Google: registration, reset, and one account for both ways."""
from __future__ import annotations

import smtplib
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.data import mail
from app.data.accounts import AccountStore
from app.data.encryption import new_key
from app.data.google import GoogleUser
from app.main import create_app
from app.settings import Secrets

from . import google_double

GOOD, OTHER = "a long test phrase 1", "a long test phrase 2"


@pytest.fixture
def make(tmp_path):
    opened, sent = [], []

    def build(**changed):
        keys = Secrets(**{"master_key": new_key(), "data_dir": tmp_path / "var", "google_client_id": "x", "smtp_host": "mail.example", **changed})
        client = TestClient(create_app(keys, verify=google_double.verify, send=lambda _, address, link: sent.append((address, link))), base_url="http://localhost:8000")
        opened.append(client.__enter__())
        return client, sent
    yield build
    for client in opened:
        client.__exit__(None, None, None)


def post(client, path, **body):
    client.cookies.clear()
    return client.post(f"/api/auth/{path}", json=body)


def new_case(client) -> str:
    return client.post("/api/cases", json={"goal": "lender", "company_name": "Example"}).json()["id"]


def cases(client) -> list[str]:
    return [case["id"] for case in client.get("/api/cases").json()]


def test_register_and_sign_in(make):
    client, _ = make()
    made = post(client, "register", email="Alice@Example.com", password=GOOD)
    cookie = made.headers["set-cookie"].lower()
    assert made.status_code == 201 and (made.json()["name"], made.json()["email"]) == ("Alice", "Alice@Example.com") and "httponly" in cookie and "samesite=lax" in cookie
    case = new_case(client)
    assert post(client, "login", email=" alice@example.com ", password=GOOD).status_code == 200 and cases(client) == [case]
    assert post(client, "register", email="ALICE@example.com", password=OTHER).json()["code"] == "email_taken"
    short = post(client, "register", email="bob@example.com", password="short")
    assert short.status_code == 422 and short.json()["code"] == "password_too_short" and "short" not in short.json()["message"].split()
    assert post(client, "register", email="not an address", password=GOOD).status_code == 422
    wrong, nobody = post(client, "login", email="alice@example.com", password=OTHER), post(client, "login", email="nobody@example.com", password=OTHER)
    assert wrong.status_code == nobody.status_code == 401 and wrong.json() == nobody.json()  # Nobody learns which addresses exist
    codes = [post(client, "login", email="alice@example.com", password=OTHER).status_code for _ in range(5)]
    assert codes == [401] * 4 + [429]


def test_nothing_is_readable_on_disk(make, tmp_path):
    client, _ = make()
    post(client, "register", email="alice@example.com", password=GOOD, name="Alice Example")
    raw = b"".join(path.read_bytes() for path in tmp_path.rglob("*") if path.is_file())
    assert b"$argon2id$" in raw and not any(word in raw for word in (GOOD.encode(), b"alice@example", b"Alice Example"))


def test_a_reset_link_works_once_and_ends_other_sessions(make):
    client, sent = make()
    post(client, "register", email="alice@example.com", password=GOOD)
    case, old = new_case(client), dict(client.cookies)
    known, unknown = post(client, "forgot", email="alice@example.com"), post(client, "forgot", email="nobody@example.com")
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json() and len(sent) == 1
    address, link = sent[0]
    code = link.split("#code=")[1]
    assert address == "alice@example.com" and link.startswith("http://localhost:5173/reset-password#code=")
    assert post(client, "reset", code=code, password="short").json()["code"] == "password_too_short"  # The link can still be used
    assert post(client, "reset", code=code, password=OTHER).status_code == 200 and cases(client) == [case]
    client.cookies.clear()
    assert client.get("/api/auth/me", cookies=old).status_code == 401
    assert post(client, "reset", code=code, password=GOOD).json()["code"] == "reset_refused"
    assert post(client, "login", email="alice@example.com", password=GOOD).status_code == 401 and post(client, "login", email="alice@example.com", password=OTHER).status_code == 200
    post(client, "forgot", email="alice@example.com")
    post(client, "forgot", email="alice@example.com")
    assert post(client, "forgot", email="alice@example.com").status_code == 429


def test_google_and_a_confirmed_password_open_the_same_account(make):
    client, sent = make()
    google_double.sign_in(client, "alice")
    case = new_case(client)
    assert post(client, "register", email="alice@example.com", password=GOOD).json()["code"] == "email_taken"
    assert post(client, "login", email="alice@example.com", password=GOOD).status_code == 401  # No password yet
    post(client, "forgot", email="alice@example.com")
    assert post(client, "reset", code=sent[0][1].split("=")[1], password=GOOD).status_code == 200
    assert post(client, "login", email="alice@example.com", password=GOOD).status_code == 200 and cases(client) == [case]
    client.cookies.clear()
    assert google_double.sign_in(client, "alice").json()["notice"] is None and cases(client) == [case]
    assert post(client, "login", email="alice@example.com", password=GOOD).status_code == 200  # Both still work


def test_someone_who_took_your_address_first_is_locked_out(make):
    client, _ = make()
    post(client, "register", email="alice@example.com", password=GOOD)
    stranger = dict(client.cookies)
    client.cookies.clear()
    owner = google_double.sign_in(client, "alice")
    assert owner.status_code == 200 and "no longer works" in owner.json()["notice"]
    client.cookies.clear()
    assert client.get("/api/auth/me", cookies=stranger).status_code == 401 and post(client, "login", email="alice@example.com", password=GOOD).status_code == 401


def test_a_list_of_people_cannot_be_walked_around(make):
    client, _ = make(allowed_emails=frozenset({"alice@example.com"}))
    assert post(client, "register", email="alice@example.com", password=GOOD).json()["code"] == "google_first"
    assert google_double.sign_in(client, "alice").status_code == 200


def test_without_email_set_up_the_reset_says_so(make):
    client, _ = make(smtp_host="")
    assert post(client, "forgot", email="alice@example.com").json()["code"] == "email_not_set_up"


def test_accounts_from_the_google_only_build_carry_over(tmp_path):
    master = new_key()
    first = AccountStore(tmp_path, master)
    person = GoogleUser("123", "alice@example.com", "Alice", "")
    before = first.sign_in(person)
    made = sqlite3.connect(tmp_path / "people.db")
    rows = made.execute("SELECT id, google_fingerprint, profile, database_file, locked_key, created_at FROM users").fetchall()
    made.close()
    old = sqlite3.connect(tmp_path / "google_accounts.db")
    old.execute("CREATE TABLE users (id TEXT PRIMARY KEY, google_fingerprint TEXT NOT NULL UNIQUE, profile BLOB NOT NULL, database_file TEXT NOT NULL UNIQUE, locked_key BLOB NOT NULL, created_at TEXT NOT NULL)")
    old.executemany("INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)", rows)
    old.commit()
    old.close()
    for path in tmp_path.glob("people.db*"):
        path.unlink()
    moved = AccountStore(tmp_path, master)
    assert moved.sign_in(person) == before and moved.find_email("ALICE@example.com") == (before.user_id, "alice@example.com")


def test_the_email_goes_out_encrypted_and_a_failure_stays_quiet(monkeypatch, caplog):
    steps = []

    class Server:
        def __init__(self, host, port, timeout): steps.append((host, port))
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def starttls(self, context): steps.append("tls")
        def login(self, user, password): steps.append("login")
        def send_message(self, message): steps.append((message["To"], message.get_content()))
    monkeypatch.setattr(mail.smtplib, "SMTP", Server)
    keys = Secrets(master_key=new_key(), smtp_host="mail.example", smtp_user="app@example.com", smtp_password="hidden")
    mail.send_reset(keys, "alice@example.com", "http://localhost:5173/reset-password#code=abc")
    assert steps[:3] == [("mail.example", 587), "tls", "login"] and steps[3][0] == "alice@example.com" and "#code=abc" in steps[3][1] and "hidden" not in repr(keys)
    monkeypatch.setattr(Server, "login", lambda *_: (_ for _ in ()).throw(smtplib.SMTPAuthenticationError(535, b"no")))
    mail.send_reset(keys, "alice@example.com", "http://localhost:5173/reset-password#code=abc")
    assert "couldn't be sent" in caplog.text and "alice" not in caplog.text and "abc" not in caplog.text


def test_a_reset_code_ends_after_half_an_hour():
    clock = [0.0]
    codes = mail.ResetCodes(clock=lambda: clock[0])
    first, second = codes.new("u"), codes.new("u")
    assert codes.use(first) is None  # Only the newest link counts
    clock[0] = 1801
    assert codes.use(second) is None


def test_a_password_that_is_easy_to_guess_is_refused(make):
    client, sent = make()
    for weak in ("password123", "1234567890", "qwertyuiop1", "alicealice", "Hongkong2026"):
        refused = post(client, "register", email="alice@example.com", password=weak, name="Alice")
        assert refused.status_code == 422 and refused.json()["code"] == "password_too_weak" and weak not in refused.text
    assert post(client, "register", email="alice@example.com", password="x7" * 100).status_code in (201, 422)  # A very long one never hangs the server
    assert post(client, "register", email="bob@example.com", password=GOOD).status_code == 201
    post(client, "forgot", email="bob@example.com")
    code = sent[0][1].split("#code=")[1]
    assert post(client, "reset", code=code, password="password123").json()["code"] == "password_too_weak"
    assert post(client, "reset", code=code, password=OTHER).status_code == 200  # A refused password doesn't use up the link


def test_one_computer_cannot_try_many_addresses(make):
    client, _ = make()
    post(client, "register", email="alice@example.com", password=GOOD)
    codes = [post(client, "login", email=f"person{number}@example.com", password=OTHER).status_code for number in range(32)]
    assert codes == [401] * 30 + [429] * 2
    assert [post(client, "forgot", email=f"person{number}@example.com").status_code for number in range(11)] == [202] * 10 + [429]
    assert [post(client, "reset", code="wrong", password=OTHER).status_code for _ in range(11)] == [401] * 10 + [429]


def test_the_right_password_clears_the_count(make):
    client, _ = make()
    post(client, "register", email="alice@example.com", password=GOOD)
    for _ in range(3):
        assert [post(client, "login", email="alice@example.com", password=OTHER).status_code for _ in range(4)] == [401] * 4
        assert post(client, "login", email="alice@example.com", password=GOOD).status_code == 200


def test_another_website_cannot_use_the_cookie(make):
    client, _ = make()
    made = post(client, "register", email="alice@example.com", password=GOOD)
    assert made.headers["cache-control"] == "no-store"
    body = {"goal": "lender", "company_name": "Example"}
    for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Origin": "http://localhost:5173.evil.example"}, {"Origin": "http://localhost:9999"}, {"Sec-Fetch-Site": "cross-site"}):
        refused = client.post("/api/cases", json=body, headers=headers)
        assert refused.status_code == 403 and refused.json()["code"] == "other_website"
    assert cases(client) == []
    for headers in ({"Origin": "http://localhost:5173"}, {"Origin": "http://localhost:8000"}, {}):
        assert client.post("/api/cases", json=body, headers=headers).status_code == 201
    assert client.get("/api/cases", headers={"Origin": "https://evil.example"}).headers.get("access-control-allow-origin") is None
