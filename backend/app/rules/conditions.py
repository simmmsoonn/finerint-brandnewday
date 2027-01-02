"""How each condition can be checked, and by whom. The decision rules write the condition. This only adds what a person needs to act on it (R10)."""
from __future__ import annotations

import re
from datetime import date

from ..settings import config

_NOT_ONE = re.compile(r"\bat best\b", re.I)  # "A start-up gets Lend with conditions at best" says why there are conditions. Nobody can meet it
_TO_DO = re.compile(r"\b(get|give|provide|deliver|show|prove|sign\w*|keep|send|repay|pay|hold|name|confirm|register|submit|complete|agree|shorten|charge|insure|report|tell|inform|renew|refinance|reduce|limit|put|transfer|assign|waive|grant|subordinate|rank|stay|maintain|appoint|"
                    r"must|no (?:new|more|further|dividend)|not (?:pay|borrow|sell|give|take))\b", re.I)


def is_condition(text: str) -> bool:
    """A condition says what somebody has to do or keep to. A remark about a ratio isn't one."""
    return bool(_TO_DO.search(text)) and not _NOT_ONE.search(text)


def how_to_check(condition: str) -> tuple[str, str]:
    """(how to check it, who does it), from the list in the settings. The last entry fits every condition."""
    rule = next(rule for rule in config()["condition_checks"] if re.search(rule["words"], condition, re.I))
    return rule["check"], rule["who"]


def when_due(condition: str) -> str:
    """Before any payout, with the date if the condition names one."""
    found = re.search(r"\bby (\d{4}-\d\d-\d\d)", condition)
    if not found:
        return "Before any payout"
    day = date.fromisoformat(found[1])
    return f"Before any payout, by {day.day} {day:%B %Y}"


__all__ = ["how_to_check", "is_condition", "when_due"]
