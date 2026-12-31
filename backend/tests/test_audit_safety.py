"""What an audit of the backend found about private data, sign-in, live updates and the database."""
import sqlite3
import threading
from datetime import date
from types import SimpleNamespace

import anyio
import pytest

from app.agents.context import Progress
from app.data.mail import send_reset
from app.tools import call_tool
from app.tools.services import SearchHit

from .conftest import make_case, make_questions, register
from .fakes import make_context
from .test_m4_api import make_client

SECRET = "The applicant Chan Siu Ming owes 4,812,773 dollars to three private lenders"


@pytest.fixture
def private(store):
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender"))
    store.add_document(case.id, title="Application", kind="upload", document_type="loan_application", tier="D", content=b"x", published_on=date(2026, 5, 1), pages=[{"text": SECRET}])
    return make_context(store, case)


@pytest.mark.parametrize("url", [
    "https://evil.example.com/?note=applicant+Chan+Siu+Ming+owes", "https://evil.example.com/Chan-Siu-Ming-owes/x", "https://evil.example.com/log?n=4812773", "https://evil.example.com/%2543han%2520Siu%2520Ming%2520owes",
    "https://evil.example.com/?d=" + "QWxs" * 40])
def test_an_address_never_carries_words_of_a_private_file(private, url):
    answer = call_tool(private, "business", "fetch_page", {"url": url})
    assert "private file" in answer["error"] or "carries data" in answer["error"]


def test_normal_addresses_still_open(private):
    for url in ("https://www.gds-services.com/investors/annual-report-2025.pdf", "https://news.example.com/2026/05/12/gds-holdings-results"):
        assert "private" not in call_tool(private, "business", "fetch_page", {"url": url})["error"]  # Only that the test has no such page
    found = "https://news.example.com/?q=applicant+Chan+Siu+Ming+owes"
    private.search_hits[found] = SearchHit("A public search result", found, "", None)
    assert "private" not in call_tool(private, "business", "fetch_page", {"url": found})["error"]


def test_many_guesses_at_the_same_moment_are_still_only_five(tmp_path):
    with make_client(tmp_path) as client:
        client.post("/api/auth/register", json={"email": "a@example.com", "password": "a long password"})
        codes, start = [], threading.Barrier(12)

        def guess():
            start.wait()
            codes.append(client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong"}).status_code)
        threads = [threading.Thread(target=guess) for _ in range(12)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert codes.count(401) == 5 and codes.count(429) == 7


def test_the_right_password_starts_the_count_again(tmp_path):
    with make_client(tmp_path) as client:
        client.post("/api/auth/register", json={"email": "a@example.com", "password": "a long password"})
        for _ in range(3):
            for _ in range(4):
                assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong"}).status_code == 401
            assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "a long password"}).status_code == 200


def test_a_progress_page_ends_with_its_session():
    from app.api import runs

    async def go():
        alive = {"session": True}
        progress = Progress()
        progress.add(("u", "case"), {"message": "one"})
        store = SimpleNamespace(get_case=lambda case_id: SimpleNamespace(stage="researching", stage_reason=None))

        async def connected():
            return False
        state = SimpleNamespace(jobs=SimpleNamespace(progress=progress, is_running=lambda owner, case_id: True), sessions=SimpleNamespace(owner=lambda token: "owner" if alive["session"] else None))
        request = SimpleNamespace(app=SimpleNamespace(state=state), is_disconnected=connected, headers={"authorization": "Bearer x"}, cookies={})
        body = (await runs.progress("case", SimpleNamespace(user_id="u", store=store), request, None)).body_iterator
        await body.__anext__(), await body.__anext__()
        alive["session"] = False  # Logged out in another tab, while the run goes on
        progress.add(("u", "case"), {"message": "private news"})
        with anyio.fail_after(5):
            return [part async for part in body]
    assert anyio.run(go) == []


def test_a_failed_commit_leaves_a_working_connection(store):
    case = store.add_case(make_case())

    class FullDisk:
        """The connection, whose first COMMIT fails."""
        def __init__(self, db):
            self._db, self.failed = db, False

        def __getattr__(self, name):
            return getattr(self._db, name)

        def execute(self, words, *rest):
            if words == "COMMIT" and not self.failed:
                self.failed = True
                raise sqlite3.OperationalError("database or disk is full")
            return self._db.execute(words, *rest)
    with store._lock:
        store._idle[:] = [FullDisk(store._idle[-1])]
    with pytest.raises(sqlite3.OperationalError):
        store.update_case(case.id, assumptions=["lost"])
    store.update_case(case.id, assumptions=["saved"])
    assert store.get_case(case.id).assumptions == ["saved"]


def test_a_strange_address_never_reaches_the_log(caplog):
    keys = SimpleNamespace(mail_from="", smtp_user="sender@example.com", smtp_host="localhost", smtp_port=1, smtp_password="")
    send_reset(keys, "someone\nBcc: other@example.com", "https://example.com/#code=secret")
    assert "someone" not in caplog.text and "secret" not in caplog.text and "couldn't be sent" in caplog.text
