"""What an export shows, once for both formats. Every page says that no person has reviewed it."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING

from ..schemas import Sentence
from ..settings import config

if TYPE_CHECKING:
    from ..api.reports import ReportView
    from .citations import Citation

TITLES = {"decision_summary": "1. Decision summary", "company_snapshot": "2. Company snapshot and assumptions", "analysis": "3. Analysis", "contradictions": "4. Contradictions", "risks_and_changes": "5. Risks and significant changes",
          "actions": "6. Follow-up actions", "coverage": "7. Coverage", "sources": "8. Sources"}
GOALS = {"lender": "Pre-lending due diligence report", "equity": "Investment research note", "startup": "Start-up screening memo"}
_STATUS = {"verified": "Verified", "single_source": "Single source", "conflicting": "Conflicting", "not_found": "Not found", "no_access": "No access", "open": "Open"}


@dataclass(frozen=True)
class Link:
    """Words that open something. An address that starts with # is a place in this same file."""
    text: str
    href: str
    detail: str = ""


@dataclass(frozen=True)
class Place:
    """Where a # address leads to."""
    name: str


Words = str | list["str | Link | Place"]


@dataclass
class Table:
    heading: list[str]
    rows: list[list[Words]]
    widths: list[int]  # Relative


@dataclass
class Block:
    title: str
    paragraphs: list[tuple[str, Words]] = field(default_factory=list)  # (words, small note)
    tables: list[tuple[str, Table]] = field(default_factory=list)


@dataclass
class Content:
    title: str
    company: str
    note: str  # At the top of every page
    footer: str
    verdict: str
    facts: list[tuple[str, str]]
    blocks: list[Block]


def short(text: str, most: int) -> str:
    """Cut between two words, with a mark that something was left out."""
    return text if len(text) <= most else text[:most].rsplit(None, 1)[0].rstrip(" ,;:") + " …"


def plain(words: Words) -> str:
    return words if isinstance(words, str) else "".join(piece if isinstance(piece, str) else piece.text if isinstance(piece, Link) else "" for piece in words)


def linked(citation: "Citation", most: int = 4) -> list["str | Link | Place"]:
    """[ICBC annual report, p. 77 (Tier A)]. With several pages, each page is its own link. An uploaded file leads to its row in section 8."""
    link = lambda text, page: Link(text, page.href or f"#source-{citation.document_id}", page.detail)  # noqa: E731
    first, *others = citation.pages
    name, tier = ", ".join(part for part in (citation.label, first.text) if part), f" (Tier {citation.tier})"
    if not others:
        return ["[", link(name + tier, first), "]"]
    pieces = ["[", link(name, first)]
    for page in others[: most - 1]:
        pieces += [", ", link(page.text or "another part", page)]
    more = len(citation.pages) - most
    return [*pieces, *([", ", Link(f"{more} more", f"#source-{citation.document_id}", "Every page is in section 8")] if more > 0 else []), f"{tier}]"]


def build(data: "ReportView") -> Content:
    case, report, verdict, labels = data.case, data.report, data.verdict, config()["labels"]
    citation_of = {fact.id: fact.citation for fact in data.facts}
    tiers = {fact.id: fact.tier for fact in data.facts}
    codes = {ratio.id: ratio.code for ratio in data.ratios}

    def note(sentence: Sentence) -> Words:
        if sentence.kind == "judgement":
            return "Judgement"
        cited = data.citations.get(sentence.id, [])
        used = list(dict.fromkeys(codes[item] for item in sentence.ratio_ids if item in codes))
        parts = ([[f"Ratios: {', '.join(used)}"]] if used else []) + [linked(citation) for citation in cited[:4]] + ([[f"and {len(cited) - 4} more"]] if len(cited) > 4 else []) + ([["Conflict on record"]] if sentence.conflict_ids else [])
        flag = {"unsupported": "NOT SUPPORTED by its source. ", "partly_supported": "Only partly supported. "}.get(sentence.citation_result or "", "")
        outside = [tiers[item] for item in sentence.fact_ids if item in tiers]
        news = "Outside report only, not confirmed by an official source. " if outside and not used and all(tier in ("C", "D") for tier in outside) else ""
        if not parts:
            return f"{flag}{news}Source: see section 8"
        return [f"{flag}{news}Source: ", *(piece for index, part in enumerate(parts) for piece in ([" "] if index else []) + part)]

    blocks = []
    for section in report.sections:
        block = Block(TITLES[section.key])
        if section.key not in ("coverage", "sources"):
            block.paragraphs = [(sentence.text, note(sentence)) for sentence in section.sentences ]
        if section.key == "analysis":
            shown = [ratio for ratio in data.ratios if ratio.family or ratio.sets_level]
            dated = any(ratio.period and re.fullmatch(r"\d{4}-\d{2}-\d{2}", ratio.period) for ratio in shown)
            rows = [[ratio.code, f"{ratio.name}{'' if ratio.variant == 'main' else f' ({ratio.variant})'}", ratio.display + (" (estimate)" if ratio.estimate else ""), (ratio.level or "–").capitalize() + (" (capped)" if ratio.capped else ""),
                     (ratio.period or "–") if dated else (ratio.sector_level or "–").capitalize(), ratio.formula] for ratio in shown if ratio.case_name == "base" and ratio.result != "not_found"]
            block.tables.append((f"Ratios. {labels['review_status']}", Table(["ID", "Ratio", "Value", "Level", "As at" if dated else "Sector level", "Formula"], rows, [5, 24, 13, 11, 12, 35] if dated else [5, 20, 14, 12, 11, 38])))
            for table in data.valuation.yearly if data.valuation else []:  # A4.7. Display only
                names = {"bear": "Bear", "base": "Middle", "bull": "Bull"}
                made = [[names[row.case], f"{data.valuation.currency or ''} {row.value}".strip(), row.worth_more, f"{(Decimal(row.yearly_return) * 100).quantize(Decimal('0.1'))}%", *row.years] for row in table.rows]
                block.tables.append((f"What the return could mean each year: {table.method.lower()}. An illustration based on our assumptions, not a forecast", Table(["Case", "Value today", "Worth more than the price?", "Yearly return", "Year 1", "Year 2", "Year 3"], made, [12, 16, 22, 14, 12, 12, 12])))
            if dated and (notes := [[ratio.code, ". ".join(ratio.notes) + "."] for ratio in shown if ratio.notes and ratio.case_name == "base" and ratio.variant == "main" and ratio.result != "not_found"]):
                block.tables.append(("Notes on the ratios", Table(["ID", "Note"], notes, [6, 94])))
            stress = [[code, *(next((ratio.display for ratio in data.ratios if (ratio.code, ratio.case_name, ratio.variant) == (code, name, "main")), "–") for name in ("base", "downside", "severe"))] for code in ("L1", "L16", "L17")]
            if any(row[2] != "–" for row in stress):
                block.tables.append(("Stress test", Table(["ID", "Base", "Downside", "Severe"], stress, [10, 30, 30, 30])))
            if missing := sorted({ratio.code for ratio in data.ratios if ratio.result == "not_found" and ratio.case_name == "base" and ratio.variant == "main"}):
                block.paragraphs.append((f"Not calculated, because a figure wasn't found: {', '.join(missing)}.", "Calculated by code"))
        if section.key == "contradictions" and data.conflicts:
            facts, claims, rank = {fact.id: fact for fact in data.facts}, {claim.id: claim for claim in data.claims}, {"critical": 0, "high": 1, "medium": 2, "low": 3, None: 4}
            rows = []
            for conflict in sorted(data.conflicts, key=lambda conflict: rank[conflict.severity]):
                passages = [[f"{short(facts[item].quote, 260)} ", *linked(citation_of[item]), f" {facts[item].published_on or 'no date'}"] for item in conflict.fact_ids if item in facts] + [[f"{short(claims[item].quote, 260)} (claim)"] for item in conflict.claim_ids if item in claims]
                rows.append([(conflict.severity or "None").capitalize(), passages[0] if passages else "", [piece for index, passage in enumerate(passages[1:]) for piece in (["\n"] if index else []) + passage], conflict.likely_explanation, conflict.settling_action])
            block.tables.append(("Both passages side by side", Table(["Severity", "First passage", "Second passage", "Likely explanation", "What would settle it"], rows, [9, 26, 26, 21, 18])))
        if section.key == "actions" and section.actions:
            rows = [[action.what, action.why, action.owner, action.when] for action in section.actions]
            block.tables.append(("", Table(["What to do", "Why", "Who", "When"], rows, [40, 28, 16, 16])))
        if section.key == "coverage":
            asked = {question.id: short("; ".join(gap.request for gap in data.gaps if gap.question_id == question.id), 700) for question in data.coverage}
            block.tables.append(("", Table(["ID", "Question", "Status", "What to ask for"], [[question.id + (" *" if question.critical else ""), question.text, _STATUS[question.status], asked[question.id] or "–"] for question in data.coverage], [9, 42, 13, 36])))
            block.paragraphs.append(("* Critical questions decide the confidence.", ""))
            block.paragraphs += [(sentence.text, "") for sentence in section.sentences if sentence.text.startswith("Left out:")]
        if section.key == "sources":
            used = {fact.document_id for fact in data.facts}
            pages = {document_id: {} for document_id in used}
            for fact in sorted(data.facts, key=lambda fact: fact.page_number):
                pages[fact.document_id].setdefault(fact.page_number, fact.citation.pages[0])
            from .citations import source_link
            rows = []
            for document in (document for document in data.sources if document.id in used):
                address = source_link(document)
                name = Link(data.source_labels[document.id], address, document.title) if address else data.source_labels[document.id]
                numbers = [Link(str(number), page.href, page.detail) if page.href else str(number) for number, page in pages[document.id].items()]
                rows.append([[Place(f"source-{document.id}"), name], short(document.title, 160), document.publisher or "–", str(document.published_on or "Unknown"), document.tier, [piece for index, number in enumerate(numbers) for piece in ([", "] if index else []) + [number]],
                             f"{'Read' if document.url else 'Uploaded'} {document.retrieved_at:%Y-%m-%d %H:%M} UTC"])
            block.tables.append(("", Table(["Source", "Full name", "Publisher", "Date", "Tier", "Pages", "Retrieved"], rows, [20, 28, 14, 10, 5, 11, 12])))
        blocks.append(block)
    if data.claims:
        rows = [[claim.label.capitalize(), claim.text, claim.reason or "–"] for claim in data.claims]
        blocks[2].tables.append(("Claims tested", Table(["Result", "Claim", "Reason"], rows, [14, 48, 38])))
    facts = [("Company", f"{case.company.legal_name}{f' ({case.company.stock_code})' if case.company.stock_code else ''}"), ("Goal", GOALS[case.goal]), ("Cut-off date", str(case.as_of_date)), ("Confidence", f"{verdict.confidence.capitalize()}. {verdict.confidence_reason}"),
             ("Rule used", verdict.rule_used), ("Decided by", "The decision table alone" if verdict.decided_by == "rules" else "The Decision agent, inside coded limits"), *([("How it was settled", verdict.settled_because)] if verdict.settled_because else []), ("Report", f"Version {report.version}")]
    facts += [*([("Conditions", ". ".join(text.rstrip(".") for text in verdict.conditions) + ".")] if verdict.conditions and verdict.verdict.endswith("with_conditions") else []), ("Please note", verdict.disclosure)]
    return Content(title=GOALS[case.goal], company=case.company.legal_name, note=labels["export_note"], footer=f"{labels['verdict']} {labels['review_status']}.", verdict=f"{verdict.headline} ({verdict.step})", facts=facts, blocks=blocks)
