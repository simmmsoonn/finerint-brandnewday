"""Builds evidence from the real figures in the Finance Reference (A13)."""
from __future__ import annotations

from datetime import date

from app.data.store import now
from app.rules.engine import Evidence
from app.schemas import Case, Document, Fact
from app.settings import figure_names

GDS_2025 = {
    "short_term_debt": "3648.9", "long_term_debt": "42561.6", "cash_unrestricted": "14306.0", "lease_liabilities_due_12m": "110.1", "lease_liabilities_noncurrent": "1203.5",
    "adjusted_ebitda": "5403.5", "income_tax_expense": "469.7", "depreciation_amortisation": "3459.3", "interest_expense": "1634.9", "operating_profit": "-55.8",
    "impairment_losses": "1561.2", "capital_spending": "4610.6", "current_assets": "18547.5", "current_liabilities": "7128.4", "total_equity": "26680.4", "total_liabilities": "52261.4",
    "total_assets": "79998.5", "operating_cash_flow": "3365.3", "net_profit": "959.4", "one_off_gains": "2364.1", "revenue": "11432.3",
}


def document(tier="A", kind="annual_report", published=date(2026, 4, 28), **rest) -> Document:
    return Document(id=f"doc_{tier}_{kind}", title=kind, kind="filing", document_type=kind, published_on=published, retrieved_at=now(), tier=tier, fingerprint="x", origin=rest.pop("origin", kind), **rest)


def fact(item: str, value: str | None, *, case: Case, page="page_A", end=date(2025, 12, 31), start: date | None = None, scale="million", currency="RMB", **rest) -> Fact:
    kind = figure_names().get(item, {}).get("kind")
    money = kind in ("flow", "balance")
    if kind == "flow" and start is None and end:
        start = date(end.year, 1, 1) if (end.month, end.day) == (12, 31) else date(end.year - 1, end.month + 1, 1)
    return Fact(id=rest.pop("id", f"fact_{item}_{end}_{page}"), case_id=case.id, question_id=rest.pop("question_id", "LEN-2"), company=rest.pop("company", case.company.legal_name), item=item, value=value,
                unit=rest.pop("unit", "currency" if money else "ratio"), currency=currency if money else None, scale=scale if money else "one", period_start=start if kind == "flow" else None, period_end=end,
                page_id=page, quote="exact words", saved_by="test", **rest)


def gds_evidence(case: Case, questions, **extra) -> Evidence:
    facts = [fact(item, value, case=case) for item, value in {**GDS_2025, **extra}.items()]
    facts.append(fact("revenue", "10322.1", case=case, end=date(2024, 12, 31)))
    facts += [fact("ebitda_adjustments_published", None, case=case, text_value="yes"), fact("accounting_rules", None, case=case, text_value="US GAAP")]
    return Evidence(case, facts, {"page_A": document()}, questions)


def simple_evidence(case: Case, questions, figures: dict[str, str], *, scale="million", currency="HKD", end=date(2024, 12, 31), adjusted=True, documents=None) -> Evidence:
    facts = [fact(item, value, case=case, scale=scale, currency=currency, end=end) for item, value in figures.items()]
    if adjusted:
        facts.append(fact("ebitda_adjustments_published", None, case=case, text_value="yes", end=end))
    return Evidence(case, facts, documents or {"page_A": document()}, questions)
