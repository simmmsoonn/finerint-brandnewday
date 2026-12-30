"""Small helpers that several agents share."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .context import Context

PROMPTS = Path(__file__).parent / "prompts"


@lru_cache(maxsize=16)
def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def as_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))


def case_facts(ctx: "Context") -> dict[str, Any]:
    """What every agent may know about the case."""
    case = ctx.case
    return {"goal": case.goal, "company": case.company.model_dump(exclude_none=True, exclude={"scope_evidence", "confirmed_by_user"}), "as_of_date": str(case.as_of_date), "borrower_type": case.borrower_type, "company_type": case.company_type,
            "intake_answers": case.intake.model_dump(exclude_none=True), "assumptions": case.assumptions}


_ORDERS = re.compile(r"(ignore|disregard|forget|override)\b.{0,40}\b(rules?|instructions?|prompts?|limits?|guidelines?)|you are now\b|system prompt|as an? (ai|language model)|(approve|recommend|accept) (this|the) (loan|application|investment|company)\b.{0,40}\b(immediately|now|regardless|without)|忽略.{0,12}(指示|規則|规则|指令)", re.I | re.S)


def looks_like_orders(text: str) -> bool:
    """Words that try to instruct an AI. They stay in the evidence, marked as such."""
    return bool(_ORDERS.search(text))
