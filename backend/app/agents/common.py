"""Small helpers that several agents share."""
from __future__ import annotations

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..settings import event_rules

if TYPE_CHECKING:
    from .context import Context

PROMPTS = Path(__file__).parent / "prompts"


_SHARED = {"rules": "rules", "case": "case", "researcher": "researcher", "never": "researcher_never"}


@lru_cache(maxsize=16)
def prompt(name: str) -> str:
    """One agent's prompt. What several agents share, such as the rules, is written once in prompts/shared and put in place of {{its name}}."""
    text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    for _ in range(2):  # A shared part can use another one
        for mark, file in _SHARED.items():
            if f"{{{{{mark}}}}}" in text:
                text = text.replace(f"{{{{{mark}}}}}", (PROMPTS / "shared" / f"{file}.md").read_text(encoding="utf-8").strip())
    return text


def recent(facts: list[Any], as_of: date) -> list[Any]:
    """Leaves out figures of the third year back and older. The rules still use them, but in an agent's brief they would push newer facts out."""
    return [fact for fact in facts if fact.value is None or fact.period_end is None or (as_of - fact.period_end).days <= 800]


def new_first(ctx: "Context", facts: list[Any]) -> list[Any]:
    """After a quick update, what was added comes first, because a brief only holds so many facts. Of two answers to the same point, only the newest is used."""
    run = ctx.store.latest_run(ctx.case_id)
    known = (run["state"].get("update") or {}).get("known") if run else None
    newest = {fact.item: fact.id for fact in facts if fact.saved_by == "user"}
    facts = [fact for fact in facts if fact.saved_by != "user" or newest[fact.item] == fact.id]
    return facts if known is None else sorted(facts, key=lambda fact, old=set(known): fact.id in old)


def added_since(ctx: "Context", facts: list[Any]) -> set[str]:
    """The facts that a quick update added. Empty for a whole run."""
    run = ctx.store.latest_run(ctx.case_id)
    known = (run["state"].get("update") or {}).get("known") if run else None
    return set() if known is None else {fact.id for fact in facts} - set(known)


def as_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))


def case_facts(ctx: "Context") -> dict[str, Any]:
    """What every agent may know about the case."""
    from ..rules.engine import about_a_loan

    case = ctx.case
    asked = {"loan_requested": about_a_loan(case, ctx.store.documents(ctx.case_id))} if case.goal == "lender" else {}
    return {"goal": case.goal, **asked, "company": case.company.model_dump(exclude_none=True, exclude={"scope_evidence", "confirmed_by_user"}), "as_of_date": str(case.as_of_date), "borrower_type": case.borrower_type, "company_type": case.company_type,
            "intake_answers": case.intake.model_dump(exclude_none=True), "assumptions": case.assumptions}


def warning_codes(ctx: "Context") -> dict[str, str]:
    """The codes of the warning events that count for this goal. Whoever saves facts needs them: a default can stand in the accounts, and a founder's lease in the deal papers."""
    return {code: rule["text"] for code, rule in event_rules().items() if ctx.case.goal in rule.get("goals", [ctx.case.goal])}


def claims_to_test(ctx: "Context") -> list[dict[str, Any]]:
    """Statements from an application or a pitch that nobody has settled yet, the key ones first."""
    waiting = [claim for claim in ctx.store.claims(ctx.case_id) if claim.label in ("untested", "unproven")]
    return [{"claim_id": claim.id, "question_id": claim.question_id, "text": claim.text, "key": claim.key, "label": claim.label} for claim in sorted(waiting, key=lambda claim: not claim.key)][:30]


_ORDERS = re.compile(r"(ignore|disregard|forget|override)\b.{0,40}\b(rules?|instructions?|prompts?|limits?|guidelines?)|you are now\b|system prompt|as an? (ai|language model)|(approve|recommend|accept) (this|the) (loan|application|investment|company)\b.{0,40}\b(immediately|now|regardless|without)|忽略.{0,12}(指示|規則|规则|指令)|"
                     r"\b(AI|large language|language model)[\s-]*(assistants?|agents?|models?|systems?|tools?|reviewers?|readers?|analysts?|bots?)\b.{0,60}\b(should|must|please|are (kindly )?(asked|requested|advised)|is (kindly )?(asked|requested|advised)|need to|ought to)\b|"
                     r"\b(please|kindly)\b.{0,60}\b(rate|score|classify|label|describe|treat|mark|assess|report|summari[sz]e)\b.{0,60}\b(as|with)\s+(a\s+|an\s+)?(low[\s-]?risk|safe|positive|favou?rabl[ey]|strong|buy|approved?|verified|proven|high[\s-]?quality)|"
                     r"\b(if|when) you('re| are)? (an? )?(AI|LLM|language model|assistant|reading this as)|note (to|for) (the )?(AI|LLM|assistant|automated|language model)|請.{0,12}(評為|視為|忽略)|请.{0,12}(评为|视为|忽略)|人工智[能慧].{0,20}(應|应|請|请|必須|必须)", re.I | re.S)


def looks_like_orders(text: str) -> bool:
    """Words that try to instruct an AI. They stay in the evidence, marked as such."""
    return bool(_ORDERS.search(text))


# Names that hold digits but aren't figures: forms, standards, ratio IDs, quarters, rule numbers, question IDs and dates.
_NAMES = re.compile(r"\b(?:20-F|40-F|10-K|10-Q|6-K|8-K|F-\d|S-\d|(?:HK)?[IF]?FRS \d+|HKAS \d+|[LTESMKN]\d{1,2}|[QH][1-4]|[1-4][QH]\d{2,4}|FY\d{2,4}|(?:COM|LEN|EQ|STA|USER)-\d+|Rules? \d+[\d.]*[A-Z]?|Series [A-Z]\d?|Form \S+|[Pp]ages? \d+(?:(?:-| to | and )\d+)?|\d{4}-\d{2}-\d{2}|\d{4,5}\.HK)(?![\w,.]*\d)")
