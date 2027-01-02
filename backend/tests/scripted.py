"""A scripted model that plays every agent, so the whole workflow can be tested without a network."""
from __future__ import annotations

import json
import threading

from app.agents.models import ModelFailed, Reply, ToolCall
from app.settings import checklist, report_formats

from .fakes import FakeEdgar, FakeGleif, GDS_CIK, GDS_GLEIF, gds_edgar

# The A13.1 figures as they would be printed on two pages of a filing.
ROWS = {
    "revenue": "11,432.3", "operating_profit": "(55.8)", "impairment_losses": "1,561.2", "depreciation_amortisation": "3,459.3", "adjusted_ebitda": "5,403.5", "interest_expense": "1,634.9", "income_tax_expense": "469.7",
    "net_profit": "959.4", "one_off_gains": "2,364.1", "operating_cash_flow": "3,365.3", "capital_spending": "4,610.6", "cash_unrestricted": "14,306.0", "short_term_debt": "3,648.9", "long_term_debt": "42,561.6",
    "lease_liabilities_due_12m": "110.1", "lease_liabilities_noncurrent": "1,203.5", "total_equity": "26,680.4", "total_assets": "79,998.5", "total_liabilities": "52,261.4", "current_assets": "18,547.5", "current_liabilities": "7,128.4",
}
BALANCES = {"cash_unrestricted", "short_term_debt", "long_term_debt", "lease_liabilities_due_12m", "lease_liabilities_noncurrent", "total_equity", "total_assets", "total_liabilities", "current_assets", "current_liabilities"}


def accounts_html(extra: str = "") -> bytes:
    rows = "".join(f"<tr><td>{item} line</td><td>{value}</td></tr>" for item, value in ROWS.items())
    return f"<html><body><p>GDS Holdings Limited annual report 2025, RMB million. The auditor gave an unqualified opinion. A full reconciliation of adjusted EBITDA is published.</p><table>{rows}</table>{extra}</body></html>".encode()


def edgar(extra: str = "") -> FakeEdgar:
    return gds_edgar(files={**gds_edgar().files_by_name, "gds.htm": accounts_html(extra)})


GLEIF = FakeGleif([GDS_GLEIF])


def call(name: str, /, **arguments) -> ToolCall:
    return ToolCall(f"call_{name}", name, json.dumps(arguments))


ALL_WRITERS = {f"writer_{section['key']}" for kind in report_formats()["types"].values() for section in kind["sections"]} | {f"writer_{key}" for key in report_formats()["shared"]}


class ScriptedModels:
    def __init__(self, verdicts=("lend_with_conditions",) * 3, answers=None, sentences=None, broken=(), citations="supported"):
        self.verdicts, self.answers, self.sentences, self.broken, self.citations = verdicts, answers or {}, sentences or {}, set(broken), citations
        self.seen: dict[str, list[list[dict]]] = {}
        self._lock = threading.Lock()

    def transcribe(self, ctx, image):
        return "scanned words"

    def ask(self, ctx, agent, role, messages, **options):
        with self._lock:
            self.seen.setdefault(agent, []).append([dict(message) for message in messages])
        ctx.check_stop()
        if agent in self.broken:
            raise ModelFailed("the model is down")
        turn = sum(1 for message in messages if message["role"] == "assistant")
        play = agent.split("_run_")[0] if agent.startswith("decision") else "writer" if agent.startswith("writer_") else agent
        return getattr(self, play)(ctx, agent, messages, turn)

    def structured(self, ctx, agent, role, messages, answer):
        """The event checker. A passage that says "in compliance" or "could" isn't an event. The passage checker agrees with everything."""
        if "shown" in answer.model_fields:
            return answer(shown="all")
        if "pairs" in answer.model_fields:
            return answer(pairs=[])
        if "reason" in answer.model_fields and len(answer.model_fields) == 1:  # Why a peer is a fair comparison
            return answer(reason="Both sell online games to players in China")
        if "answered" in answer.model_fields:  # The gap checker: what is called missing stays missing
            return answer(answered=False)
        passage = json.loads(messages[1]["content"])["quote"].lower()
        happened = not any(word in passage for word in ("in compliance", "could", "no breach"))
        return answer(happened=happened, about_this_company=True, reason="Read the passage")

    @staticmethod
    def _given(messages) -> dict:
        return json.loads(messages[1]["content"])

    # -------------------------------------------------------------- each agent
    def intake(self, ctx, agent, messages, turn):
        case = ctx.case
        if turn == 0:
            return Reply(calls=[call("find_company", name=case.company.legal_name, stock_code=case.company.stock_code)])
        return Reply(calls=[call("save_plan", company_match=0, questions=[{"id": rule["id"]} for rule in checklist(case.goal)], assumptions=["The tenor is unknown"])])

    def supervisor(self, ctx, agent, messages, turn):
        if ctx.round > 1:
            return Reply(calls=[call("finish_research", reason="Nothing useful is left to try")])
        mine = [question.id for question in ctx.store.questions(ctx.case_id) if question.researcher == "financial"][:3]
        return Reply(text="done") if ctx.assignments else Reply(calls=[call("get_progress"), call("assign_research", researcher="financial", question_ids=mine)])

    def researcher_financial(self, ctx, agent, messages, turn):
        if turn == 0:
            return Reply(calls=[call("edgar_search", kind="annual_report")])
        if turn > 1:
            return Reply(text="done")
        page = json.loads(messages[-1]["content"])["stored"][0]["first_page_id"]
        mine = [item["id"] for item in self._given(messages)["your_questions"]]
        if ctx.round == 1 and len(mine) == 2 and sum(question.researcher == "financial" for question in ctx.store.questions(ctx.case_id)) > 2:  # The other of two who share three questions
            return Reply(calls=[call("save_fact", question_id=question, item="cash_position", text_value="Cash", page_id=page, quote="cash_unrestricted line | 14,306.0") for question in mine])
        saves = [call("save_fact", question_id=mine[1 % len(mine)] if item in BALANCES else mine[0], item=item, value=value, currency="RMB", scale="million", period_start=None if item in BALANCES else "2025-01-01", period_end="2025-12-31", page_id=page, quote=f"{item} line | {value}")
                 for item, value in ROWS.items()]
        saves.append(call("save_fact", question_id=mine[0], item="ebitda_adjustments_published", text_value="yes", page_id=page, quote="A full reconciliation of adjusted EBITDA is published"))
        if ctx.case.goal == "startup":
            saves.append(call("save_fact", question_id=mine[0], item="monthly_net_burn", value="110.1", currency="RMB", scale="million", period_start="2025-01-01", period_end="2025-12-31", page_id=page, quote="lease_liabilities_due_12m line | 110.1"))
        saves += [call("save_fact", question_id=question, item="cash_position", text_value="Cash", page_id=page, quote="cash_unrestricted line | 14,306.0") for question in mine[2:]]
        return Reply(calls=saves)

    def researcher_legal(self, ctx, agent, messages, turn):
        ctx.index.refresh()
        if turn == 0:
            return Reply(calls=[call("edgar_search", kind="annual_report")])
        if turn > 1:
            return Reply(text="done")
        page = json.loads(messages[-1]["content"])["stored"][0]["first_page_id"]
        return Reply(calls=[call("save_fact", question_id=item["id"], item="legal_note", text_value="Unqualified opinion", page_id=page, quote="The auditor gave an unqualified opinion") for item in self._given(messages)["your_questions"]])

    researcher_goal = researcher_legal

    def researcher_business(self, ctx, agent, messages, turn):
        return Reply(calls=[call("report_gap", question_id=item["id"], item="recent news", tried=["web_search"], request="Ask the company for its latest announcements") for item in self._given(messages)["your_questions"]]) if turn == 0 else Reply(text="done")

    def cross_checker(self, ctx, agent, messages, turn):
        if turn:
            return Reply(text="done")
        return Reply(calls=[call("set_question_status", question_id=item["id"], status="verified" if item["verified_allowed"] else "not_found", reason="From the stored evidence") for item in self._given(messages)["questions"]])

    def decision(self, ctx, agent, messages, turn):
        given, number = self._given(messages), int(agent.rsplit("_", 1)[1])
        judgements = [{"finding_id": item["id"], "answer": self.answers.get(item["code"], "keep"), "reason": "The figure is right", "source_fact_ids": []} for item in given["findings"]]
        return Reply(calls=[call("submit_decision", judgements=judgements, verdict=self.verdicts[number - 1], reasons_for=["Cash covers 12 months"], reasons_against=["Debt is high"], would_change_verdict=["A refinancing plan"])])

    def writer(self, ctx, agent, messages, turn):
        given = self._given(messages)
        key = given["section"]
        if key == "actions":
            finding = given["findings"][0]["finding_id"] if given["findings"] else given["questions"][0]["id"]
            return Reply(calls=[call("submit_section", key=key, actions=[dict(what="Request the refinancing plan with dates", why="Debt is due", owner="Relationship manager", when="Before approval", finding_id=finding)])])
        if key == "decision_summary" and not given.get("task"):
            number = next(fact.id for fact in ctx.store.facts(ctx.case_id) if fact.item == "cash_unrestricted")
            rows = [("One line", "The cash is there, but the debt is large", "judgement"), *[("Reason", f"{word} shows that cash was RMB 14,306.0 million at the end of 2025.", "fact") for word in ("The balance sheet", "The cash note", "The first page")], ("Main risk", "Refinancing may cost more than today.", "judgement"), ("What would change it", "A signed refinancing plan would change the answer.", "judgement")]
            return Reply(calls=[call("submit_section", key=key, sentences=[{"text": self.sentences.get(key, text) if part == "Reason" and place == 1 else text, "kind": kind, "fact_ids": [number] if kind == "fact" else [], "cells": {"Part": part}} for place, (part, text, kind) in enumerate(rows)])])
        cash = {"fact_id": next(fact.id for fact in ctx.store.facts(ctx.case_id) if fact.item == "cash_unrestricted")}  # A section only gets the facts of its own topic
        text = "Cash was RMB 14,306.0 million at the end of 2025." if given.get("task") else self.sentences.get(key, "Cash was RMB 14,306.0 million at the end of 2025.")
        cells = {name: (given.get("choices", {}).get(name) or ["Given in words"])[0] for name in given.get("columns", []) if name != given.get("words")}
        ratio = {"ratio_ids": [given["ratios"][0]["ratio_id"]]} if given.get("columns") == ["What it means"] and given["ratios"] else {}
        if not any(fact["fact_id"] == cash["fact_id"] for fact in given["facts"]) and not given.get("task"):
            return Reply(calls=[call("submit_section", key=key, sentences=[{"text": "Nothing that matters here was found.", "kind": "judgement", "cells": cells, **ratio}])])  # Cash isn't the topic of this section
        return Reply(calls=[call("submit_section", key=key, sentences=[{"text": text, "kind": "fact", "fact_ids": [cash["fact_id"]], "cells": cells, **ratio}, {"text": "This supports short-term repayment.", "kind": "judgement", "cells": cells, **ratio}])])

    def citation_checker(self, ctx, agent, messages, turn):
        return Reply(calls=[call("mark_citation", sentence_id=self._given(messages)["sentence_id"], result=self.citations, reason="Read the passage")])


__all__ = ["GDS_CIK", "GLEIF", "ScriptedModels", "accounts_html", "edgar"]
