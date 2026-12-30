"""Gate 1(c) to (g): encryption at rest, tampering, concurrency, owner isolation and the source rules for facts."""
from __future__ import annotations

import sqlite3
import threading
from datetime import date, timedelta

import pytest

from app.data.accounts import AccountStore, WrongLogin
from app.data.encryption import Cipher, DecryptionError, KeyDropped, new_key
from app.data.quotes import find_quote, number_in_quote
from app.data.sessions import SessionStore
from app.data.store import ENCRYPTED, READABLE, DuplicateDocument, NotFound, OwnerStore, Refused, new_id
from app.schemas import Action, Decision, Fact, Finding, HarmlessCheck, Ratio, Section, Sentence

from .conftest import GDS, make_case, make_questions, register

PAGE = "Consolidated balance sheet\nShort-term borrowings | 3,648.9 | 4,102.7\nLong-term borrowings | 42,561.6\n抵押貸款 及 其他借款"
QUOTE = "Short-term borrowings | 3,648.9"


def add_document(store, case, text=PAGE, content=None, published=date(2026, 4, 28), **rest):
    return store.add_document(case.id, title="GDS annual report 2025", kind="filing", document_type="annual_report", tier="A", content=content or text.encode(), pages=[{"text": text, "label": "Balance sheet"}],
                              published_on=published, publisher="SEC EDGAR", **rest)


def add_fact(store, case, page_id, **changes):
    fields = dict(question_id="LEN-3", company=GDS, item="short_term_debt", value="3648.9", unit="currency", currency="RMB", scale="million", period_end=date(2025, 12, 31), page_id=page_id, quote=QUOTE, saved_by="researcher_financial")
    return store.add_fact(case.id, **{**fields, **changes})


@pytest.fixture
def filled(store):
    """A case with something in every table."""
    case = store.add_case(make_case(as_of=date(2026, 12, 1)))
    store.set_questions(case.id, make_questions("lender"))
    document = add_document(store, case)
    page = store.pages(case.id)[0]
    fact = add_fact(store, case, page.id)
    other = add_fact(store, case, page.id, item="long_term_debt", value="42561.6", quote="Long-term borrowings | 42,561.6")
    claim = store.add_claim(case.id, question_id="LEN-3", text="Borrowings are modest", page_id=page.id, quote="Consolidated balance sheet")
    conflict = store.add_conflict(case.id, question_id="LEN-3", type="number", fact_ids=[fact.id, other.id], harmless_causes_checked=[HarmlessCheck(cause="period", ruled_out=True, result="Same period")],
                                  likely_explanation="Secret explanation", settling_action="Ask the treasurer", state="open")
    store.add_gap(case.id, question_id="LEN-4", item="undrawn_committed_lines", reason="not_found", tried=["annual report"], request="Send the facility letters")
    ratio = Ratio(id=new_id("ratio"), code="L3", name="Net leverage", value="6.15", display="6.15x", result="ok", formula="x", level="high")
    finding = Finding(id=new_id("find"), source_type="ratio", source_id=ratio.id, code="L3", family="debt_load", severity="high", severity_after="high", summary="Leverage is high")
    store.save_results(case.id, [ratio], [finding])
    store.add_decision(case.id, Decision(id=new_id("dec"), run_number=1, judgements=[], verdict="lend_with_conditions", reasons_for=["Cash covers debt"], reasons_against=["Leverage"], would_change_verdict=["Refinancing plan"], final_draft_verdict="lend_with_conditions"))
    report = store.start_report(case.id)
    store.save_section(case.id, report.id, Section(key="decision_summary", sentences=[Sentence(id=new_id("sent"), text="Short-term debt is RMB 3,648.9 million.", kind="fact", fact_ids=[fact.id])],
                                                   actions=[Action(what="Request the facility letters", why="Lines are unproven", owner="Relationship manager", when="Before approval", finding_id=finding.id)]))
    store.add_review(case.id, target_type="finding", target_id=finding.id, action="accept", reviewer="Reviewer Name")
    run = store.start_run(case.id, {"research": "Qwen3.8-Flash"}, {"rounds": 3}, {"note": "checkpoint words"})
    store.log_call(case.id, run, agent="financial", tool="web_search", input={"query": "GDS lenders"}, result={"hits": 3}, error=None, milliseconds=5)
    return {"case": case, "document": document, "page": page, "fact": fact, "claim": claim, "conflict": conflict, "report": report}


# ------------------------------------------------------------------ (c) nothing readable in the file
# At least 4 bytes each: random ciphertext would match a 3-letter word by chance about once in 100 runs.
SECRETS = ["GDS Holdings", "Holdings", "9698", "Cayman", "Consolidated", "borrowings", "3,648.9", "3648.9", "42561.6", '"RMB"', "抵押", "貸款", "lend_with_conditions", "lender", "6.15", "Leverage", "modest", "Secret explanation", "treasurer",
           "facility letters", "Reviewer Name", "Qwen", "checkpoint words", "web_search", "annual_report", "SEC EDGAR", "short_term_debt", "LEN-3", "2026-12-01", "2025-12-31"]


def test_no_plain_text_in_the_database_files(filled, store):
    store.add_document(filled["case"].id, title="Scan", kind="upload", document_type="other", tier="D", content=b"\x89PNG raw picture bytes", pages=[{"text": "Scanned words", "scanned": True, "image": b"\x89PNG raw picture bytes"}], file_name="private-name.pdf", published_on=date(2026, 1, 5))
    raw = b"".join(path.read_bytes() for path in store.path.parent.iterdir())
    assert len(raw) > 50_000
    for secret in [*SECRETS, "Scanned words", "private-name", "raw picture bytes"]:
        for encoding in ("utf-8", "utf-16-le"):
            assert secret.encode(encoding) not in raw, f"{secret!r} is readable in the database file"


def test_only_the_fixed_list_is_readable(filled, store):
    kinds = {"id", "case_id", "document_id", "page_id", "report_id", "run_id", "number", "position", "stage", "status", "created_at", "updated_at", "started_at", "ended_at"}
    assert {name for columns in READABLE.values() for name in columns} <= kinds
    db = sqlite3.connect(store.path)
    for table, columns in ENCRYPTED.items():
        assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] > 0, f"{table} is empty, so it wasn't tested"
        for column in columns:
            assert {row[0] for row in db.execute(f"SELECT typeof({column}) FROM {table}")} == {"blob"}
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE facts SET body = 'plain words'")
    db.close()


def test_a_query_on_an_encrypted_column_is_refused(store):
    with pytest.raises(ValueError, match="encrypted"):
        store._rows("documents", title="x")


def test_everything_comes_back(filled, store):
    case_id = filled["case"].id
    assert store.get_case(case_id) == filled["case"]
    assert store.facts(case_id)[0] == filled["fact"]
    assert store.report(case_id).sections[0].actions[0].owner == "Relationship manager"
    assert store.page(case_id, filled["page"].id).text == PAGE
    assert store.document_content(case_id, filled["document"].id) == PAGE.encode()


# ------------------------------------------------------------------ (d) wrong key, changed or moved values
def test_wrong_key_is_refused(filled, store):
    stranger = OwnerStore(store.path, new_key())
    with pytest.raises(DecryptionError):
        stranger.get_case(filled["case"].id)
    stranger.close()


def test_one_changed_bit_is_refused(filled, store):
    db = sqlite3.connect(store.path)
    sealed = bytearray(db.execute("SELECT text FROM pages").fetchone()[0])
    sealed[len(sealed) // 2] ^= 1
    db.execute("UPDATE pages SET text = ?", [bytes(sealed)])
    db.commit()
    db.close()
    with pytest.raises(DecryptionError):
        store.page(filled["case"].id, filled["page"].id)


@pytest.mark.parametrize("change", [
    "UPDATE pages SET text = label",  # Moved to another column
    "UPDATE pages SET text = (SELECT body FROM facts LIMIT 1)",  # Moved from another table
    "UPDATE pages SET text = x'00'",
])
def test_changed_or_moved_values_are_refused(filled, store, change):
    db = sqlite3.connect(store.path)
    db.execute(change)
    db.commit()
    db.close()
    with pytest.raises(DecryptionError):
        store.page(filled["case"].id, filled["page"].id)


def test_swapping_two_rows_is_refused(filled, store):
    db = sqlite3.connect(store.path)
    rows = db.execute("SELECT id, body FROM facts").fetchall()
    db.execute("UPDATE facts SET body = ? WHERE id = ?", [rows[1][1], rows[0][0]])
    db.commit()
    db.close()
    with pytest.raises(DecryptionError):
        store.facts(filled["case"].id)


def test_a_fresh_nonce_for_every_value():
    cipher = Cipher(new_key())
    sealed = {cipher.seal("t", "r", "c", "same value") for _ in range(500)}
    assert len({value[1:13] for value in sealed}) == 500
    assert cipher.open("t", "r", "c", sealed.pop()) == "same value"


def test_fingerprints_differ_between_owners():
    one, two = Cipher(new_key()), Cipher(new_key())
    assert one.fingerprint(b"public filing") == one.fingerprint(b"public filing") != two.fingerprint(b"public filing")


# ------------------------------------------------------------------ (e) four writers at once
def test_four_researchers_write_at_once(store):
    case = store.add_case(make_case())
    add_document(store, case)
    page, errors, each = store.pages(case.id)[0], [], 100

    def work(name):
        try:
            for index in range(each):
                add_fact(store, case, page.id, saved_by=f"{name}_{index}")
        except Exception as error:  # noqa: BLE001 - every error matters here
            errors.append(repr(error))

    threads = [threading.Thread(target=work, args=(name,)) for name in ("financial", "legal", "business", "goal")]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    assert not errors
    assert len({fact.saved_by for fact in store.facts(case.id)}) == 4 * each
    assert sqlite3.connect(store.path).execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_sections_saved_at_the_same_time_are_all_kept(store):
    from concurrent.futures import ThreadPoolExecutor
    case = store.add_case(make_case())
    keys = ["decision_summary", "company_snapshot", "analysis", "contradictions", "risks_and_changes", "actions", "coverage", "sources"]
    action = Action(what="Request the facility letters", why="Unproven", owner="Manager", when="Now", finding_id="find_1")
    for _ in range(10):
        report = store.start_report(case.id)
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda key: store.save_section(case.id, report.id, Section(key=key, actions=[action])), keys))
        assert [section.key for section in store.report(case.id).sections] == keys


# ------------------------------------------------------------------ (g) no source, no fact
def test_facts_need_a_real_page_quote_and_date(store):
    case = store.add_case(make_case(as_of=date(2026, 6, 30)))
    add_document(store, case)
    page = store.pages(case.id)[0]
    assert add_fact(store, case, page.id).id
    with pytest.raises(Refused, match="quote isn't on that page"):
        add_fact(store, case, page.id, quote="Short-term borrowings | 1,000.0")
    with pytest.raises(Refused, match="isn't stored"):
        add_fact(store, case, "page_madeup")
    other = store.add_case(make_case())
    with pytest.raises(Refused, match="isn't stored"):
        add_fact(store, other, page.id)  # A page from another case
    with pytest.raises(ValueError):
        add_fact(store, case, page.id, value=3648.9)  # Floating point
    with pytest.raises(ValueError):
        add_fact(store, case, page.id, value=None)


def test_documents_newer_than_the_cut_off_are_refused(store):
    case = store.add_case(make_case(as_of=date(2021, 12, 31)))
    with pytest.raises(Refused, match="after the case's cut-off date"):
        add_document(store, case, published=date(2022, 1, 1))
    with pytest.raises(Refused, match="no known date"):
        add_document(store, case, published=None)
    add_document(store, case, published=date(2021, 12, 31))
    page = store.pages(case.id)[0]
    store.update_case(case.id, as_of_date=date(2021, 6, 30))  # The date moves back after the upload
    with pytest.raises(Refused, match="after the case's cut-off date"):
        add_fact(store, case, page.id)
    today = store.add_case(make_case(as_of=date.today()))
    assert add_document(store, today, published=None).id
    with pytest.raises(Refused):
        add_document(store, today, content=b"later", published=date.today() + timedelta(days=1))


def test_the_same_file_is_stored_once_per_case(store):
    case, other = store.add_case(make_case()), store.add_case(make_case())
    first = add_document(store, case)
    with pytest.raises(DuplicateDocument) as caught:
        add_document(store, case)
    assert caught.value.document_id == first.id
    assert add_document(store, other).id != first.id


def test_quotes_ignore_layout_but_not_words_or_digits():
    assert find_quote("Net  revenue\n was | 11,432.3", "Net revenue was 11,432.3")
    assert find_quote("Net revenue was 11,432.3", "Net revenue was 11,432.4") is None
    assert find_quote("土地抵押貸款總額", "抵押貸款")
    assert find_quote("text", " ") is None
    start, end = find_quote("abc  Net revenue x", "Net revenue")
    assert "abc  Net revenue x"[start:end] == "Net revenue"
    assert number_in_quote("-55.8", "Loss from operations (55.8)") and number_in_quote("11432.3", "11,432.3") and not number_in_quote("11432.3", "11,432.4")
    assert number_in_quote("5000", "5,000.00 due") and not number_in_quote("500", "5,000")


def test_deleting_a_case_removes_everything(filled, store):
    store.delete_case(filled["case"].id)
    db = sqlite3.connect(store.path)
    assert all(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0 for table in READABLE)
    db.close()


def test_stage_changes_follow_the_table(store):
    case = store.add_case(make_case())
    with pytest.raises(Refused):
        store.set_stage(case.id, "reviewed")
    store.set_stage(case.id, "awaiting_approval")
    store.set_stage(case.id, "stopped", "The user stopped it")
    assert store.get_case(case.id).stage_reason == "The user stopped it"


# ------------------------------------------------------------------ accounts, sessions and (f) owner isolation
def test_accounts_hold_no_readable_password_or_key(tmp_path):
    accounts = AccountStore(tmp_path, new_key())
    accounts.register("alice", "correct horse battery")
    unlocked = accounts.login("Alice", "correct horse battery")
    raw = b"".join(path.read_bytes() for path in tmp_path.rglob("*") if path.is_file())
    assert unlocked.key not in raw and b"correct horse" not in raw and b"$argon2id$" in raw
    assert "key" not in repr(unlocked)
    for name, password in (("alice", "wrong password"), ("nobody", "correct horse battery")):
        with pytest.raises(WrongLogin):
            accounts.login(name, password)


def test_another_master_key_cannot_unlock_an_owner(tmp_path):
    AccountStore(tmp_path, new_key()).register("alice", "correct horse battery")
    with pytest.raises(DecryptionError):
        AccountStore(tmp_path, new_key()).login("alice", "correct horse battery")


def test_the_key_is_dropped_after_the_last_session_and_job(tmp_path):
    clock = [0.0]
    master = new_key()
    accounts, sessions = AccountStore(tmp_path, master), SessionStore(master, 1, lambda: clock[0])
    accounts.register("alice", "correct horse battery")
    token = sessions.open(accounts.login("alice", "correct horse battery"))
    owner = sessions.owner(token)
    case = owner.store.add_case(make_case())
    assert sessions.owner(token[:-1] + ("0" if token[-1] != "0" else "1")) is None  # Changed signature
    sessions.hold(owner)  # A running job
    sessions.close(token)
    assert sessions.owner(token) is None and owner.store.get_case(case.id)
    sessions.release(owner)
    with pytest.raises((KeyDropped, NotFound)):
        owner.store.get_case(case.id)
    token = sessions.open(accounts.login("alice", "correct horse battery"))
    clock[0] = 3601
    assert sessions.owner(token) is None


def test_user_b_gets_404_for_user_a(client):
    alice, bob = register(client, "alice"), register(client, "bob")
    created = client.post("/api/cases", json={"goal": "lender", "company_name": GDS, "stock_code": "9698.HK"}, headers=alice)
    assert created.status_code == 201, created.text
    case_id = created.json()["id"]
    assert client.get(f"/api/cases/{case_id}", headers=alice).status_code == 200
    missing = client.get("/api/cases/case_doesnotexist", headers=bob)
    for method, path in (("get", ""), ("delete", ""), ("get", "/plan"), ("post", "/plan/approve")):
        reply = client.request(method, f"/api/cases/{case_id}{path}", headers=bob)
        assert (reply.status_code, reply.json()) == (404, missing.json())
    assert client.get("/api/cases", headers=bob).json() == []
    assert len(client.get("/api/cases", headers=alice).json()) == 1


def test_login_routes(client):
    assert client.get("/api/auth/me").json() == {"code": "not_logged_in", "message": "Log in first"}
    reply = client.post("/api/auth/register", json={"username": "carol", "password": "correct horse battery"})
    cookie = reply.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/auth/me").json() == {"username": "carol"}  # By cookie
    assert client.post("/api/auth/register", json={"username": "CAROL", "password": "another long one"}).status_code == 409
    assert client.post("/api/auth/register", json={"username": "dave", "password": "short"}).status_code == 422
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    codes = [client.post("/api/auth/login", json={"username": "carol", "password": "wrong"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    assert "wrong" not in client.post("/api/auth/register", json={"username": "x y", "password": "wrong-secret-value"}).text


def test_a_database_from_an_older_build_is_refused_and_left_alone(tmp_path, key):
    from app.data.store import FORMAT, OldDatabase
    path = tmp_path / "old.db"
    OwnerStore(path, key).close()
    OwnerStore(path, key).close()  # The same format opens again
    db = sqlite3.connect(path)
    assert db.execute("PRAGMA user_version").fetchone()[0] == FORMAT
    db.execute("PRAGMA user_version=0")  # Every build before rule version 6
    db.close()
    before = path.read_bytes()
    with pytest.raises(OldDatabase, match="format 0"):
        OwnerStore(path, key)
    assert path.read_bytes() == before


def test_an_old_account_gets_a_plain_message(client, app, tmp_path):
    alice = register(client, "alice")
    assert client.post("/api/auth/logout", headers=alice).status_code == 204
    files = list((tmp_path / "var" / "owners").glob("*.db"))
    assert len(files) == 1
    db = sqlite3.connect(files[0])
    db.execute("PRAGMA user_version=0")
    db.close()
    reply = client.post("/api/auth/login", json={"username": "alice", "password": "correct horse battery"})
    assert reply.status_code == 409 and reply.json()["code"] == "old_data" and "older version" in reply.json()["message"]
    assert str(tmp_path) not in reply.text and files[0].exists()


def test_company_type_is_part_of_a_case(client):
    alice = register(client, "alice")
    assert client.post("/api/cases", json={"goal": "lender", "company_name": GDS}, headers=alice).json()["company_type"] == "ordinary"
    made = client.post("/api/cases", json={"goal": "lender", "company_name": "Example Bank", "company_type": "bank", "borrower_type": "new_business"}, headers=alice).json()
    assert (made["company_type"], made["borrower_type"]) == ("bank", "new_business")
    assert client.post("/api/cases", json={"goal": "lender", "company_name": GDS, "company_type": "fund"}, headers=alice).status_code == 422


def test_new_case_rules(client):
    alice = register(client, "alice")
    made = client.post("/api/cases", json={"goal": "lender", "company_name": GDS, "stock_code": "9698.HK", "borrower_type": "sme"}, headers=alice).json()
    assert made["borrower_type"] == "large" and made["stage"] == "intake" and made["report_language"] == "en"
    assert made["review_status"] == "Draft levels, not yet reviewed" and made["verdict_notice"] == "Draft recommendation. Not advice. A person decides."
    for wrong in ({"goal": "bond"}, {"goal": "equity", "borrower_type": "sme"}, {"goal": "lender", "as_of_date": "2099-01-01"}, {"goal": "lender", "intake": {"amount": 1.5}}):
        reply = client.post("/api/cases", json={"company_name": GDS, **wrong}, headers=alice)
        assert reply.status_code == 422 and set(reply.json()) == {"code", "message"}


def test_a_fact_model_never_takes_a_float():
    with pytest.raises(ValueError):
        Fact(id="f", case_id="c", question_id="LEN-1", company="x", item="revenue", value=1.5, page_id="p", quote="long enough", saved_by="t")
