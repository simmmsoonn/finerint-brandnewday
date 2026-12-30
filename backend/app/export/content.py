"""What an export shows, once for both formats. The draft mark stays until a person finishes the review."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..schemas import Sentence
from ..settings import config

if TYPE_CHECKING:
    from ..api.reports import ReportView

TITLES = {"decision_summary": "1. Decision summary", "company_snapshot": "2. Company snapshot and assumptions", "analysis": "3. Analysis", "contradictions": "4. Contradictions", "risks_and_changes": "5. Risks and significant changes",
          "actions": "6. Follow-up actions", "coverage": "7. Coverage", "sources": "8. Sources"}
GOALS = {"lender": "Pre-lending due diligence report", "equity": "Investment research note", "startup": "Start-up screening memo"}
_STATUS = {"verified": "Verified", "single_source": "Single source", "conflicting": "Conflicting", "not_found": "Not found", "no_access": "No access", "open": "Open"}


@dataclass
class Table:
    heading: list[str]
    rows: list[list[str]]
    widths: list[int]  # Relative


@dataclass
class Block:
    title: str
    paragraphs: list[tuple[str, str]] = field(default_factory=list)  # (words, small note)
    tables: list[tuple[str, Table]] = field(default_factory=list)


@dataclass
class Content:
    title: str
    company: str
    mark: str | None  # The draft mark, or None once reviewed
    footer: str
    verdict: str
    facts: list[tuple[str, str]]
    blocks: list[Block]


def short(text: str, most: int) -> str:
    """Cut between two words, with a mark that something was left out."""
    return text if len(text) <= most else text[:most].rsplit(None, 1)[0].rstrip(" ,;:") + " …"


def build(data: "ReportView") -> Content:
    case, report, verdict, labels = data.case, data.report, data.verdict, config()["labels"]
    reviewed = report.state == "reviewed"
    rejected = {review.target_id for review in data.reviews if review.action == "reject"} - {review.target_id for review in data.reviews if review.action in ("accept", "edit")}
    numbers = {fact.id: f"{fact.document_title}, page {fact.page_number}, tier {fact.tier}" for fact in data.facts}
    codes = {ratio.id: ratio.code for ratio in data.ratios}

    def note(sentence: Sentence) -> str:
        if sentence.kind == "judgement":
            return "Judgement"
        cited = list(dict.fromkeys([numbers[item] for item in sentence.fact_ids if item in numbers]))
        used = list(dict.fromkeys(codes[item] for item in sentence.ratio_ids if item in codes))
        parts = ([f"Ratios: {', '.join(used)}"] if used else []) + cited[:3] + ([f"and {len(cited) - 3} more"] if len(cited) > 3 else []) + (["Conflict on record"] if sentence.conflict_ids else [])
        flag = {"unsupported": "NOT SUPPORTED by its source. ", "partly_supported": "Only partly supported. "}.get(sentence.citation_result or "", "")
        edited = "Edited by a reviewer. " if (sentence.citation_reason or "").startswith("Edited by") else ""
        return f"{flag}{edited}Source: {'; '.join(parts) or 'see section 8'}"

    blocks = []
    for section in report.sections:
        block = Block(TITLES[section.key])
        if section.key not in ("coverage", "sources"):
            block.paragraphs = [(sentence.text, note(sentence)) for sentence in section.sentences if sentence.id not in rejected]
        if section.key == "analysis":
            shown = [ratio for ratio in data.ratios if ratio.family or ratio.sets_level]
            rows = [[ratio.code, f"{ratio.name}{'' if ratio.variant == 'main' else f' ({ratio.variant})'}", ratio.display + (" (estimate)" if ratio.estimate else ""), (ratio.level or "–").capitalize() + (" (capped)" if ratio.capped else ""),
                     (ratio.sector_level or "–").capitalize(), ratio.formula] for ratio in shown if ratio.case_name == "base" and ratio.result != "not_found"]
            block.tables.append((f"Ratios. {labels['review_status']}", Table(["ID", "Ratio", "Value", "Level", "Sector level", "Formula"], rows, [5, 20, 14, 12, 11, 38])))
            stress = [[code, *(next((ratio.display for ratio in data.ratios if (ratio.code, ratio.case_name, ratio.variant) == (code, name, "main")), "–") for name in ("base", "downside", "severe"))] for code in ("L1", "L16", "L17")]
            if any(row[2] != "–" for row in stress):
                block.tables.append(("Stress test", Table(["ID", "Base", "Downside", "Severe"], stress, [10, 30, 30, 30])))
            if missing := sorted({ratio.code for ratio in data.ratios if ratio.result == "not_found" and ratio.case_name == "base" and ratio.variant == "main"}):
                block.paragraphs.append((f"Not calculated, because a figure wasn't found: {', '.join(missing)}.", "Calculated by code"))
        if section.key == "contradictions" and data.conflicts:
            facts, claims, rank = {fact.id: fact for fact in data.facts}, {claim.id: claim for claim in data.claims}, {"critical": 0, "high": 1, "medium": 2, "low": 3, None: 4}
            rows = []
            for conflict in sorted(data.conflicts, key=lambda conflict: rank[conflict.severity]):
                passages = [f"{short(facts[item].quote, 260)} ({numbers[item]}, {facts[item].published_on or 'no date'})" for item in conflict.fact_ids if item in facts] + [f"{short(claims[item].quote, 260)} (claim)" for item in conflict.claim_ids if item in claims]
                rows.append([(conflict.severity or "None").capitalize(), passages[0] if passages else "", "\n".join(passages[1:]), conflict.likely_explanation, conflict.settling_action])
            block.tables.append(("Both passages side by side", Table(["Severity", "First passage", "Second passage", "Likely explanation", "What would settle it"], rows, [9, 26, 26, 21, 18])))
        if section.key == "actions" and section.actions:
            rows = [[action.what, action.why, action.owner, action.when] for index, action in enumerate(section.actions) if f"actions:{index}" not in rejected]
            block.tables.append(("", Table(["What to do", "Why", "Who", "When"], rows, [40, 28, 16, 16])))
        if section.key == "coverage":
            asked = {question.id: short("; ".join(gap.request for gap in data.gaps if gap.question_id == question.id), 700) for question in data.coverage}
            block.tables.append(("", Table(["ID", "Question", "Status", "What to ask for"], [[question.id + (" *" if question.critical else ""), question.text, _STATUS[question.status], asked[question.id] or "–"] for question in data.coverage], [9, 42, 13, 36])))
            block.paragraphs.append(("* Critical questions decide the confidence.", ""))
        if section.key == "sources":
            used = {fact.document_id for fact in data.facts}
            pages = {document_id: sorted({fact.page_number for fact in data.facts if fact.document_id == document_id}) for document_id in used}
            rows = [[document.title, document.publisher or "–", str(document.published_on or "Unknown"), document.tier, ", ".join(map(str, pages[document.id])), document.url or "Uploaded file", f"{document.retrieved_at:%Y-%m-%d %H:%M} UTC"] for document in data.sources if document.id in used]
            block.tables.append(("", Table(["Source", "Publisher", "Date", "Tier", "Pages", "Link", "Retrieved"], rows, [24, 14, 10, 5, 10, 25, 12])))
        blocks.append(block)
    if data.claims:
        rows = [[claim.label.capitalize(), claim.text, claim.reason or "–"] for claim in data.claims]
        blocks[2].tables.append(("Claims tested", Table(["Result", "Claim", "Reason"], rows, [14, 48, 38])))
    changes = [[f"{review.time:%Y-%m-%d %H:%M}", review.reviewer, f"{review.action} {review.target_type}", short(str(review.before if review.before is not None else "–"), 160), short(str(review.after if review.after is not None else "–"), 160), review.reason or "–"] for review in data.reviews]
    if changes:
        blocks.append(Block("Review record", tables=[("", Table(["Time (UTC)", "Reviewer", "Action", "Before", "After", "Reason"], changes, [14, 12, 14, 21, 21, 18]))]))
    finished = next((review for review in reversed(data.reviews) if review.reason == "Review finished"), None)
    facts = [("Company", f"{case.company.legal_name}{f' ({case.company.stock_code})' if case.company.stock_code else ''}"), ("Goal", GOALS[case.goal]), ("Cut-off date", str(case.as_of_date)), ("Confidence", f"{verdict.confidence.capitalize()}. {verdict.confidence_reason}"),
             ("Rule used", verdict.rule_used), ("Decided by", "A person" if verdict.decided_by == "person" else "The Decision agent, inside coded limits"), ("Report", f"Version {report.version}, {'reviewed' if reviewed else 'draft'}"),
             *([("Reviewed by", f"{finished.reviewer}, {finished.time:%Y-%m-%d %H:%M} UTC")] if reviewed and finished else [])]
    return Content(title=GOALS[case.goal], company=case.company.legal_name, mark=None if reviewed else labels["export_draft"], footer=f"{labels['verdict']} {labels['review_status']}.", verdict=f"{verdict.label} ({verdict.step})", facts=facts, blocks=blocks)
