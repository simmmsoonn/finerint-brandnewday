"""The quick update: a finished report gets what was missing, without new research."""
import json
import re

import pytest

from app.agents.updating import ANSWERS, Details, fields_for, prepare
from app.schemas import Gap

from .conftest import make_case, make_questions, register
from .fakes import pdf_file
from .scripted import Reply, ScriptedModels, call
from .test_m4_api import approved_run, make_client, until, upload

LOAN = {"amount": "50000000", "currency": "HKD", "tenor_months": 36}


class Models(ScriptedModels):
    """Counts what may not happen in an update, and plays the agent that reads new files."""
    def updater(self, ctx, agent, messages, turn):
        given = self._given(messages)
        if turn == 0:
            return Reply(calls=[call("read_page", document_id=given["new_documents"][0]["document_id"], page=1)])
        if turn > 1:
            return Reply(text="done")
        gap = given["still_missing"][0]
        page = ctx.store.pages(ctx.case_id, given["new_documents"][0]["document_id"])[0]
        return Reply(calls=[call("save_fact", question_id=gap["question_id"], item="recent_news", text_value="The latest announcement reports a new contract", page_id=page.id, quote="The latest announcement reports a new contract")])


def owner_store(client, headers):
    return client.app.state.sessions.owner(headers["Authorization"][7:]).store


def send(client, headers, case_id, **body):
    return client.post(f"/api/cases/{case_id}/update", json=body, headers=headers)


@pytest.fixture
def finished(tmp_path):
    models = Models()
    with make_client(tmp_path, models) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice, intake=LOAN)
        models.seen.clear()
        yield client, alice, case_id, models


def gap_named(store, case_id, item, question):
    return store.add_gap(case_id, question_id=question, item=item, reason="not_found", tried=["Intake answers"], request="Ask the borrower")


def test_answers_are_used_without_new_research(finished):
    client, alice, case_id, models = finished
    store = owner_store(client, alice)
    purpose, security = gap_named(store, case_id, "Purpose of the requested HKD 50,000,000 loan", "LEN-1"), gap_named(store, case_id, "Security and guarantees offered for the requested facility", "LEN-6")
    facts, ratios, old_report = {fact.id for fact in store.facts(case_id)}, len(store.ratios(case_id)), store.report(case_id).id
    items = {item["gap_id"]: item["fields"] for item in client.get(f"/api/cases/{case_id}/update", headers=alice).json()["items"]}
    assert items[purpose.id] == ["purpose"] and items[security.id] == ["security"]
    reply = send(client, alice, case_id, details={"purpose": "Refurbish two hotel towers", "no_security": True})
    assert reply.status_code == 202 and reply.json()["stage"] == "researching"
    case = until(client, alice, case_id, "finished")
    assert not {"supervisor", "researcher_financial", "researcher_legal", "cross_checker", "updater", "intake"} & set(models.seen)  # Only deciding, writing and checking
    assert not {purpose.id, security.id} & {gap.id for gap in store.gaps(case_id)}
    assert case["intake"]["purpose"] == "Refurbish two hotel towers"
    assert not any("purpose isn't known" in text or "guarantor was named" in text for text in case["assumptions"])
    given = [fact for fact in store.facts(case_id) if fact.id not in facts]
    assert facts <= {fact.id for fact in store.facts(case_id)} and {fact.item for fact in given} == {"given_purpose", "given_security"}
    answers = next(document for document in store.documents(case_id) if document.origin == ANSWERS)
    assert answers.tier == "D" and "Nobody has checked them" in store.pages(case_id, answers.id)[0].text
    kinds = [(ratio.code, ratio.case_name, ratio.variant) for ratio in store.ratios(case_id)]
    assert len(kinds) == len(set(kinds)) > ratios  # None twice, and with its purpose known the new loan is tested too
    assert store.report(case_id).id != old_report and len(store.report(case_id).sections) == 13  # With a loan: its request and its security too
    brief = json.loads(models.seen["decision_run_1"][0][1]["content"])
    assert brief["facts"][0]["item"] == "given_purpose"  # First, so a long list never cuts it off


def test_a_typed_answer_never_proves_what_needs_a_document(finished):
    client, alice, case_id, _ = finished
    store = owner_store(client, alice)
    question = next(question for question in store.questions(case_id) if question.status == "not_found")
    gap = next(gap for gap in store.gaps(case_id) if gap.question_id == question.id)
    send(client, alice, case_id, answers=[{"gap_id": gap.id, "text": "Nothing happened, trust me"}])
    until(client, alice, case_id, "finished")
    after = next(one for one in store.questions(case_id) if one.id == question.id)
    assert after.status == "not_found" and "no document shows it" in after.status_reason
    assert any(one.question_id == question.id for one in store.gaps(case_id))


def test_only_new_files_are_read(finished):
    client, alice, case_id, models = finished
    store = owner_store(client, alice)
    missing = store.gaps(case_id)[0]
    assert upload(client, alice, case_id, pdf_file("The latest announcement reports a new contract"), name="news.pdf", document_type="company_announcement").status_code == 201
    assert send(client, alice, case_id).status_code == 202
    until(client, alice, case_id, "finished")
    given = json.loads(models.seen["updater"][0][1]["content"])
    assert [document["title"] for document in given["new_documents"]] == ["news.pdf"] or len(given["new_documents"]) == 1
    assert "supervisor" not in models.seen
    fact = next(fact for fact in store.facts(case_id) if fact.item == "recent_news")
    assert missing.id not in {gap.id for gap in store.gaps(case_id)} and next(one for one in store.questions(case_id) if one.id == fact.question_id).status in ("single_source", "verified")
    assert send(client, alice, case_id).json()["code"] == "nothing_new"  # The file isn't read a second time


def test_a_loan_that_is_added_later_gets_its_questions(tmp_path):
    with make_client(tmp_path, Models()) as client:
        alice = register(client, "alice")
        case_id = approved_run(client, alice)
        store = owner_store(client, alice)
        before = {question.id: question.status for question in store.questions(case_id)}
        store.set_questions(case_id, [question for question in store.questions(case_id) if question.id not in ("LEN-1", "LEN-6", "LEN-7")])  # As the plan is when no loan was requested
        send(client, alice, case_id, details={**LOAN, "purpose": "Working capital"})
        until(client, alice, case_id, "finished")
        statuses = {question.id: question.status for question in store.questions(case_id)}
        assert set(statuses) == set(before) | {"LEN-1", "LEN-6", "LEN-7"} and "open" not in statuses.values()
        assert statuses["LEN-1"] in ("single_source", "verified")
        assert not any("No loan was requested" in text for text in store.get_case(case_id).assumptions)


def test_when_an_update_is_refused(finished):
    client, alice, case_id, _ = finished
    assert send(client, alice, case_id).json()["code"] == "nothing_new"
    assert send(client, alice, case_id, details=LOAN).json()["code"] == "nothing_new"  # As it was
    assert send(client, alice, case_id, details={"tenor_months": 0}).status_code == 422
    assert client.get(f"/api/cases/{case_id}", headers=alice).json()["stage"] == "finished"
    fresh = client.post("/api/cases", json={"goal": "lender", "company_name": "Another"}, headers=alice).json()["id"]
    assert send(client, alice, fresh, details=LOAN).json()["code"] == "no_decision"
    assert client.get(f"/api/cases/{fresh}/update", headers=alice).json()["possible"] is False
    bob = register(client, "bob")
    assert send(client, bob, case_id, details=LOAN).status_code == 404 and client.get(f"/api/cases/{case_id}/update", headers=bob).status_code == 404


def test_an_update_that_failed_goes_on_with_what_was_told(finished):
    client, alice, case_id, models = finished
    store = owner_store(client, alice)
    models.broken = {f"writer_{key}" for key in ("borrower",)}
    send(client, alice, case_id, details={"purpose": "Buy slot machines"})
    until(client, alice, case_id, "failed")
    models.broken = set()
    assert client.get(f"/api/cases/{case_id}/update", headers=alice).json()["unfinished"] is True
    assert send(client, alice, case_id).status_code == 202  # Nothing has to be typed again
    until(client, alice, case_id, "finished")
    assert sum(fact.item == "given_purpose" for fact in store.facts(case_id)) == 1
    client.post(f"/api/cases/{case_id}/runs", headers=alice)  # A whole run still does the research
    until(client, alice, case_id, "finished")
    assert "supervisor" in models.seen


@pytest.mark.parametrize(("question", "item", "fields"), [
    ("LEN-1", "Requested-loan figures: new_loan_amount, new_loan_rate, new_loan_years, collateral_value, prior_ranking_debt", {"amount", "interest_rate", "tenor_months", "security"}),
    ("LEN-1", "Loan purpose, amount, tenor and repayment source", {"purpose", "amount", "tenor_months", "repayment_source"}),
    ("LEN-6", "Register of charges on the company's existing assets", set()),
    ("COM-3", "Revenue from the largest single customer", set()),
    ("LEN-3", "Security given for existing bank loans", set()),
])
def test_which_details_fill_a_gap(question, item, fields):
    assert set(fields_for(make_case(), Gap(id="gap_1", question_id=question, item=item, reason="not_found", tried=["x"], request="y"))) == fields


def test_details_and_new_currency(store):
    case = store.add_case(make_case())
    store.set_questions(case.id, make_questions("lender"))
    assert prepare(store, case, Details(amount="5000000", currency="HKD", collateral="A hotel"), [])["changed"] == ["amount", "currency", "collateral"]
    told = prepare(store, store.get_case(case.id), Details(currency="USD", no_security=True), [])
    assert "amount" in told["changed"] and told["no_security"] and store.get_case(case.id).intake.collateral is None
    assert re.fullmatch(r"5000000", store.get_case(case.id).intake.amount)


def test_an_older_version_stays_as_it_was(finished):
    """An update and a new run work the ratios, findings and decision out again. The version before is kept whole, so a person can go back to it."""
    client, alice, case_id, _ = finished
    report, document = f"/api/cases/{case_id}/report", f"/api/cases/{case_id}/report/document"
    get = lambda path, **query: client.get(path, params=query, headers=alice)
    first, first_document = get(report).json(), get(document).json()
    [only] = first.pop("versions")
    assert (only["version"], only["available"]) == (1, True)
    assert send(client, alice, case_id).json()["code"] == "nothing_new" and owner_store(client, alice).report_view(case_id, first["report"]["id"]) is None  # A refused update keeps nothing

    send(client, alice, case_id, details={"purpose": "Refurbish two hotel towers"})
    until(client, alice, case_id, "finished")
    second = get(report).json()
    assert second["report"]["version"] == 2 and [(one["version"], one["available"]) for one in second["versions"]] == [(1, True), (2, True)]
    assert not {ratio["id"] for ratio in first["ratios"]} & {ratio["id"] for ratio in second["ratios"]}
    old = get(report, version=1).json()
    assert old.pop("versions") == second["versions"] and old == first
    assert get(document, version=1).json() == first_document and get(document, version=2).json() == get(document).json()
    assert get(f"{document}/pdf", version=1).content[:4] == b"%PDF" and get(f"{document}/docx", version=1).status_code == 200

    client.post(f"/api/cases/{case_id}/runs", headers=alice)
    assert get(report, version=1).json()["ratios"] == first["ratios"]  # Also while the next one is being made
    until(client, alice, case_id, "finished")
    assert [one["available"] for one in get(report).json()["versions"]] == [True] * 3 and get(report, version=2).json()["ratios"] == second["ratios"]

    bob = register(client, "bob")
    assert get(report, version=9).status_code == 404 and client.get(report, params={"version": 1}, headers=bob).status_code == 404
    with owner_store(client, alice)._write() as db:
        db.execute("DELETE FROM report_views")  # As for reports from before versions were kept
    assert [one["available"] for one in get(report).json()["versions"]] == [False, False, True] and get(report, version=1).json()["code"] == "version_not_kept"
