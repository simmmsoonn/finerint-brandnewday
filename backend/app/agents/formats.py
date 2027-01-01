"""The required content of each type of report, from config/report_formats.yaml. The writer, the page builder and the final check all read it here."""
from __future__ import annotations

import re
from typing import Any, Iterable

from ..rules.engine import about_a_loan
from ..schemas import Case, Document, Ratio
from ..settings import report_formats

CLOSING = ("contradictions", "risks_and_changes", "actions")  # After the sections of the type


def format_of(goal: str) -> dict[str, Any]:
    return report_formats()["types"][goal]


def _applies(section: dict[str, Any], case: Case, loan: bool, verdict: str | None) -> bool:
    condition = section.get("only_if")
    if condition == "loan":
        return loan
    if condition == "conditions":  # Without a loan request there are only conditions if the decision has them
        return case.goal != "lender" or loan or bool(verdict and verdict.endswith("with_conditions"))
    return True


def sections_of(case: Case, documents: Iterable[Document] = (), verdict: str | None = None) -> list[dict[str, Any]]:
    """The sections between "Our view" and "What doesn't match", in order."""
    loan = about_a_loan(case, documents)
    return [section for section in format_of(case.goal)["sections"] if _applies(section, case, loan, verdict)]


def written_sections(case: Case, documents: Iterable[Document] = (), verdict: str | None = None) -> dict[str, dict[str, Any]]:
    """What the agent writes. Our view comes last, from the finished others."""
    shared = report_formats()["shared"]
    own = {section["key"]: section for section in sections_of(case, documents, verdict) if section.get("written", True)}
    return {**own, **{key: {"key": key, **shared[key]} for key in CLOSING}, "decision_summary": {"key": "decision_summary", **shared["decision_summary"]}}


def main_section(goal: str) -> str:
    return next(section["key"] for section in format_of(goal)["sections"] if section.get("main"))


def newest_section(goal: str) -> str:
    """Where the newest results stand."""
    keys = [section["key"] for section in format_of(goal)["sections"]]
    return next((key for key in ("latest_results", "results_over_time") if key in keys), main_section(goal))


def title_of(key: str, goal: str) -> str:
    """Also for the two sections of older reports."""
    old = {"company_snapshot": "The company", "analysis": "The analysis in words", "coverage": "Every question and its answer", "sources": "Sources"}
    known = {section["key"]: section["title"] for section in format_of(goal)["sections"]} | {name: part["title"] for name, part in report_formats()["shared"].items()}
    return known.get(key) or old.get(key, key)


def takes_ratio(section: dict[str, Any], ratio: Ratio) -> bool:
    pattern = section.get("ratios")
    if section["key"] in ("decision_summary", "risks_and_changes", "actions"):
        return True
    return bool(pattern) and any(re.fullmatch(pattern, word) for word in (ratio.code, ratio.level or "-"))


__all__ = ["CLOSING", "format_of", "main_section", "newest_section", "sections_of", "takes_ratio", "title_of", "written_sections"]
