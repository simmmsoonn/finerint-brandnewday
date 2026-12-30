"""Sign in with Google: the token check with really signed tokens, then the requests."""
from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from google.auth import crypt, jwt

from app.data.encryption import new_key
from app.data.google import Nonces, NotGoogle, verify_google
from app.main import create_app
from app.settings import Secrets

from . import google_double

APP = "our-app.apps.googleusercontent.com"


def pair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    now = datetime.now(UTC)
    certificate = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA256())
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())
    return crypt.RSASigner.from_string(private, "k1"), certificate.public_bytes(serialization.Encoding.PEM).decode()


@pytest.fixture(scope="module")
def google():
    return pair()


def token(signer, **changed) -> str:
    now = int(time.time())
    claims = {"iss": "https://accounts.google.com", "aud": APP, "sub": "1234567890", "email": "alice@example.com", "email_verified": True, "name": "Alice", "iat": now, "exp": now + 3600, "nonce": "n1", **changed}
    return jwt.encode(signer, claims).decode()


def test_only_a_fresh_token_signed_by_google_for_this_app_counts(google):
    signer, certificate = google
    keys = lambda url, method="GET", **_: SimpleNamespace(status=200, headers={}, data=json.dumps({"k1": certificate}).encode())  # noqa: E731
    person = verify_google(token(signer), APP, keys)
    assert (person.google_id, person.email, person.name, person.nonce) == ("1234567890", "alice@example.com", "Alice", "n1")
    stranger, _ = pair()
    now = int(time.time())
    good = token(signer)
    bad = [token(stranger), token(signer, aud="another-app"), token(signer, iss="https://evil.example"), token(signer, iat=now - 7200, exp=now - 3600), token(signer, email_verified=False), token(signer, sub=""), "nonsense", good[:-6] + "AAAAAA"]
    for credential in bad:
        with pytest.raises(NotGoogle) as problem:
            verify_google(credential, APP, keys)
        assert credential not in str(problem.value)


def test_a_code_works_once_and_for_ten_minutes():
    clock = [0.0]
    codes = Nonces(clock=lambda: clock[0], most=2)
    first = codes.new()
    assert codes.use(first) and not codes.use(first) and not codes.use("made up")
    late = codes.new()
    clock[0] = 601
    assert not codes.use(late)
    kept = [codes.new() for _ in range(3)]
    assert not codes.use(kept[0]) and codes.use(kept[2])  # The oldest is dropped, so memory can't fill up


def make(tmp_path, **changed):
    return TestClient(create_app(Secrets(**{"master_key": new_key(), "data_dir": tmp_path / "var", "google_client_id": APP, **changed}), verify=google_double.verify), base_url="http://localhost:8000")


def test_sign_in_routes(tmp_path):
    with make(tmp_path) as client:
        assert client.get("/api/auth/me").json() == {"code": "not_logged_in", "message": "Log in first"}
        assert client.get("/api/auth/google").json()["client_id"] == APP
        reply = google_double.sign_in(client, "carol")
        cookie = reply.headers["set-cookie"].lower()
        assert reply.status_code == 200 and "httponly" in cookie and "samesite=lax" in cookie
        assert client.get("/api/auth/me").json() == {"name": "Carol", "email": "carol@example.com"}  # By cookie
        made = client.post("/api/cases", json={"goal": "lender", "company_name": "Example"}).json()["id"]
        used = json.loads(reply.request.content)
        assert client.post("/api/auth/google", json=used).json()["code"] == "google_refused"  # The same token again
        assert client.post("/api/auth/google", json={"credential": "made up"}).status_code == 401
        assert client.post("/api/auth/logout").status_code == 204 and client.get("/api/auth/me").status_code == 401
        google_double.sign_in(client, "carol")
        assert [case["id"] for case in client.get("/api/cases").json()] == [made]  # The same account and data
        assert "accounts.google.com/gsi/client" in client.get("/login").text


def test_only_listed_people_if_there_is_a_list(tmp_path):
    with make(tmp_path, allowed_emails=frozenset({"alice@example.com"})) as client:
        assert google_double.sign_in(client, "alice").status_code == 200
        client.cookies.clear()
        refused = google_double.sign_in(client, "bob")
        assert refused.status_code == 403 and refused.json()["code"] == "not_allowed" and "set-cookie" not in refused.headers


def test_a_missing_client_id_is_said_plainly(tmp_path):
    with make(tmp_path, google_client_id="") as client:
        assert client.get("/api/auth/google").json()["code"] == "google_not_set_up"
