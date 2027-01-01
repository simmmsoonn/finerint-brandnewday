"""The answers on a loan application form, read by code into the fields of the case. No model reads them, and nothing is guessed."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from ..rules.loans import answered
from ..schemas import Case, Document, Intake, Page

# Each field with the labels that forms use for it
_LABELS = {
    "amount": r"(?:loan |facility |credit )?amount(?: of (?:the )?(?:loan|facility))?(?: (?:requested|applied for|required|of loan))?|loan (?:size|requested)|貸款(?:金額|额)|申請金額",
    "tenor_months": r"(?:loan |repayment |facility )?(?:period|tenor|tenure|term)(?: (?:requested|of (?:the )?loan))?|還款期|貸款年期",
    "interest_rate": r"(?:proposed )?interest rate(?: (?:proposed|requested|offered))?|利率",
    "purpose": r"(?:loan |facility )?purpose(?: of (?:the )?(?:loan|facility|borrowing))?|use of (?:funds|proceeds)|貸款用途",
    "repayment_source": r"(?:primary |main )?(?:sources? of (?:the )?repayment|repayment sources?)|還款來源",
    "collateral": r"(?:security|collateral)(?: (?:offered|provided|for the loan))?|抵押品",
    "guarantor": r"(?:personal |corporate )?guarantors?(?: (?:offered|name|names))?|擔保人"}
_CURRENCIES = {"HK$": "HKD", "US$": "USD", "RMB": "CNY", "CN¥": "CNY", "€": "EUR", "£": "GBP", "S$": "SGD"}
_TICKED, _BOX = "☒☑✔✓■", "☐□☒☑✔✓■"
_SIZES = {"billion": 10**9, "million": 10**6, "m": 10**6, "thousand": 10**3, "k": 10**3}


def clean_answer(text: str) -> str:
    """One answer without its notes: "36 months [test value]" is "36 months", and of some boxes only the ticked ones count."""
    text = re.sub(r"\[[^\]]*\]", " ", text)
    if any(box in text for box in _BOX):
        picked = re.findall(rf"[{_TICKED}]\s*([^{_BOX}]+)", text)
        text = ", ".join(re.sub(r"^other\s*:\s*", "", choice.strip(), flags=re.I) for choice in picked)
    text = re.sub(r"(?:\s*\(\d{1,2}\))+\s*$", "", re.sub(r"\s+", " ", text)).strip(" |,;")
    return "" if re.match(r"(?:left )?blank\b|to be (?:confirmed|advised)|not (?:given|stated|provided)\b", text, re.I) else answered(text)


def _amount(text: str) -> tuple[str, str | None] | None:
    match = re.search(r"(HK\$|US\$|S\$|CN¥|€|£|\b[A-Z]{3}\b)?\s*(\d[\d,]*(?:\.\d+)?)\s*(billion|million|thousand|m\b|k\b)?\s*(\b[A-Z]{3}\b)?", text)
    if match is None:
        return None
    sign = match[1] or match[4]
    value = Decimal(match[2].replace(",", "")) * _SIZES.get((match[3] or "").lower(), 1)
    return format(value.normalize(), "f"), _CURRENCIES.get(sign, sign) if sign else None


def _months(text: str) -> int | None:
    match = re.search(r"(\d{1,3})(?:\.0)?\s*(months?|mths?|years?|yrs?)\b", text, re.I)
    found = int(match[1]) * (12 if match[2].lower().startswith("y") else 1) if match else 0
    return found if 1 <= found <= 600 else None


def _rate(text: str) -> str | None:
    """Only a plain yearly rate. "HIBOR + 2%" isn't a rate of 2%, and 1% a month isn't 1% a year."""
    found = re.findall(r"(\d{1,2}(?:\.\d+)?)\s*%", text)
    if len(found) != 1 or re.search(r"[a-z]*ibor|prime|base rate|sofr|\+|month|flat|over\b|below\b", text, re.I):
        return None
    return format((Decimal(found[0]) / 100).normalize(), "f")


def read_form(text: str) -> dict[str, Any]:
    """The answers that stand beside a label we know, in a table row or after a colon. The first answer to a label counts."""
    found: dict[str, Any] = {}
    for line in text.splitlines():
        label, mark, answer = line.partition(" | ") if " | " in line else line.partition(":")
        label = re.sub(r"\[[^\]]*\]|\([^)]*\)|^\s*(?:\d{1,2}|[A-Za-z])[.)]\s+", " ", label).strip(" *:：")
        field = next((name for name, pattern in _LABELS.items() if mark and re.fullmatch(rf"(?:{pattern})", label, re.I)), None)
        if field is None or field in found or not (words := clean_answer(answer)):
            continue
        if field == "amount":
            if read := _amount(words):
                found["amount"] = read[0]
                if read[1]:
                    found["currency"] = read[1]
        elif (value := _months(words) if field == "tenor_months" else _rate(words) if field == "interest_rate" else words[:600]) is not None:
            found[field] = value
    return found


def form_answers(case: Case, documents: list[Document], pages: list[Page]) -> dict[str, Any]:
    """What the stored application forms say about answers that the person left blank. What they typed themselves always counts."""
    forms = {document.id for document in documents if document.document_type == "loan_application"}
    if case.goal != "lender" or not forms:
        return {}
    read: dict[str, Any] = {}
    for page in sorted((page for page in pages if page.document_id in forms), key=lambda page: (page.document_id, page.number)):
        read = {**read_form(page.text), **read}
    if case.intake.amount is not None:
        read.pop("amount", None)
        read.pop("currency", None)  # The currency belongs to the amount that it stands beside
    return {name: value for name, value in read.items() if getattr(case.intake, name) is None and name in Intake.model_fields}


__all__ = ["clean_answer", "form_answers", "read_form"]
