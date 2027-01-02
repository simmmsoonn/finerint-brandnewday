"""Pairs of statements that look like a contradiction, but can both be true (Hans and Dixon to review, 2 January 2027).

A live run on a company without any bank loan said "no lend for now" only because three such pairs were open: no bank borrowings beside lease debt,
"no material litigation" beside one closed case against employees, and a word that an agent had added to the application itself.
A pair is shown as explained, with the reason. It is never hidden. A real difference stays open and still holds the decision back.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

_I = re.I
# Money owed that isn't a lease
_BORROWED = re.compile(r"\b(borrowings?|(?<!sub-)(bank|term|syndicated|shareholder|owner)['’]?s? loans?|loans? (from|payable)|bonds?|debentures?|notes payable|(senior|medium[- ]term|convertible) notes|overdrafts?|credit facilit\w+|indebtedness)\b|借款|贷款|貸款|债券|債券|票据|票據", _I)
_NONE_OWED = re.compile(r"\b(no|nil|zero|without( any)?|free (of|from)|not have( any)?|had none of)\b[^.;\n]{0,40}\b(borrowings?|loans?|debts?|indebtedness)\b|\b(borrowings?|debts?|loans?)\b[^.;\n]{0,20}\b(was|were|is|are|of|:|=)\s*(nil|zero|none|0(?![\d.,]))|\bdebt-free\b|(没有|沒有|無|无)(任何)?[^。\n]{0,8}(借款|贷款|貸款|负债|負債)", _I)
_LEASES = re.compile(r"\bleases?\b|\blease liabilit\w+|租赁|租賃", _I)
_DEBT_ITEMS = re.compile(r"(short|long)_term_(debt|borrowings)|total_debt_reported|principal_due_12m|no_(bank_)?(borrowings?|debt|loans?).*")

_COURT = r"(litigations?|arbitrations?|lawsuits?|legal (proceedings?|actions?|claims?)|court cases?|(administrative|court) proceedings?|cases?|诉讼|訴訟|仲裁|案件)"
_NO_CASE = re.compile(rf"\b(no|nor|not|neither|without)\b[^.;\n]{{0,70}}\b{_COURT}|(没有|沒有|無|无|並無|并无)[^。\n]{{0,25}}(诉讼|訴訟|仲裁)", _I)
_MATERIAL = re.compile(r"\b(material(ly)?|significant(ly)?|major)\b|重大", _I)
_A_CASE = re.compile(rf"\b{_COURT}\b|诉讼|訴訟|案件", _I)
_CLOSED = re.compile(r"\b(concluded|closed|settled|dismissed|withdrawn|resolved|completed|finali[sz]ed|ended|discontinued|struck out)\b|审结|審結|结案|結案|了结|了結|撤诉|撤訴", _I)
_STILL_OPEN = re.compile(r"\b(pending|ongoing|on-going|not (yet )?(been )?(concluded|closed|settled|resolved|completed)|unresolved|unsettled|appeal\w*|outstanding|under (investigation|review|way)|continu\w+|awaiting|not over)\b|未结|未結|未审|未審|审理中|審理中|上诉|上訴", _I)
_COST_THE_COMPANY = re.compile(r"\b(ordered|liable|found guilty|convicted|penalt\w+|fined|fines?|damages|compensation|judgment against|paid|pay)\b|罚|罰|赔偿|賠償", _I)
_AT_THE_TOP = re.compile(r"\b(directors?|chair(man|woman|person)?|chief|CEO|CFO|president|controlling (share)?holders?|founders?|senior management)\b|董事|主席|总裁|總裁|控股股东|控股股東", _I)


@dataclass(frozen=True)
class Side:
    """One of the statements: its figure name, its amount, and its words with the passage they rest on."""
    item: str
    amount: Decimal | None
    words: str
    quote: str

    @property
    def all(self) -> str:
        return f"{self.words}\n{self.quote}"


def _says_no_loans(side: Side) -> bool:
    if _LEASES.search(side.all):
        return False  # "No borrowings or lease liabilities" beside lease debt is a real difference
    return bool(_DEBT_ITEMS.fullmatch(side.item) and side.amount == 0) or (side.amount in (None, 0) and bool(_NONE_OWED.search(side.all)))


def _only_leases(side: Side) -> bool:
    """Money owed for leases, and for nothing else."""
    named = side.item.startswith("lease_") or bool(_LEASES.search(side.all))
    return named and side.amount != 0 and not _BORROWED.search(_NONE_OWED.sub(" ", side.all))


def _denies_cases(side: Side) -> bool:
    return bool(_NO_CASE.search(side.all)) and bool(_MATERIAL.search(side.all))


def _small_closed_case(side: Side) -> bool:
    """A case that is over, cost the company nothing that the passage shows, and wasn't about its directors or owners."""
    words = side.all
    return bool(_A_CASE.search(words) and _CLOSED.search(words)) and not any(pattern.search(words) for pattern in (_NO_CASE, _STILL_OPEN, _COST_THE_COMPANY, _AT_THE_TOP))


def both_true(sides: list[Side]) -> str | None:
    """Why these statements don't contradict each other. None if code can't show it, and the difference then stays open."""
    for one, other, why in (
        (_says_no_loans, _only_leases, "Both can be true. The company has no loans, and the amount on the other side is what it owes for leases, such as shops and offices. The ratios count the leases as debt"),
        (_denies_cases, _small_closed_case, "Both can be true. One passage says that there is no material case, and the other names a case that is closed and that isn't shown to have cost the company anything"),
    ):
        first, second = [side for side in sides if one(side)], [side for side in sides if other(side)]
        if first and second and len(first) + len(second) == len(sides):
            return why
    return None


# ------------------------------------------------------------------ words that only the agent said
_OPINION = re.compile(r"\b(negligible|insignificant|trivial|minimal|immaterial|easily|comfortabl[ey]|ample|amply|robust|very (small|low|safe)|modest|tiny|well covered|more than enough|sufficient|adequate)\b", _I)
_ROUGHLY = re.compile(r"(?:\b(?:approximately|about|around|roughly|equivalent to|equal to|some)|[≈~])\s*(?:RMB|CNY|HK\$|US\$|HKD|USD|EUR|GBP|[$€£¥])?\s*(\d[\d,]*(?:\.\d+)?)", _I)
_MONEY = re.compile(r"(?:RMB|CNY|HK\$|US\$|HKD|USD|EUR|GBP|SGD|[$€£¥])\s*(\d[\d,]*(?:\.\d+)?)", _I)


def opinions_added(text: str, page: str) -> list[str]:
    """Judging words in a fact that its page doesn't have, such as "negligible"."""
    held = page.casefold()
    return list(dict.fromkeys(word[0].casefold() for word in _OPINION.finditer(text) if word[0].casefold() not in held))


def amounts_added(text: str, page: str) -> list[str]:
    """Amounts in a fact that its page doesn't print, such as an instalment that an agent converted into another currency. "HK$20 million" is the same as 20,000,000."""
    printed = {Decimal(number.replace(",", "")).normalize() for number in re.findall(r"\d[\d,]*(?:\.\d+)?", page)}
    sizes = [Decimal(10) ** power for power in (0, 3, 6, 9)]
    missing = []
    for pattern in (_ROUGHLY, _MONEY):
        for found in pattern.finditer(text):
            number = found[1].rstrip(",")
            value = Decimal(number.replace(",", ""))
            if not any((value * up / down).normalize() in printed for up, down in [(size, Decimal(1)) for size in sizes] + [(Decimal(1), size) for size in sizes[1:]]):
                missing.append(number)
    return list(dict.fromkeys(missing))


# ------------------------------------------------------------------ one person under two spellings
_ROLE = re.compile(r"\b(directors?|chair(man|woman|person)?|chief|officer|C[A-Z]O|presidents?|managers?|secretary|appointed|founders?|partner)\b")
_TITLES = re.compile(r"^(Mr|Ms|Mrs|Miss|Dr|Prof|Professor|Sir)\.?\s+", _I)
_PERSON = re.compile(r"\b(?:(?:Mr|Ms|Mrs|Miss|Dr|Prof)\.?\s+)?([A-Z][a-z]+(?:[- ][A-Z][a-z]+){1,3})\b")
_NOT_A_NAME = re.compile(r"\b(Director|Officer|Chief|Executive|Chair\w*|President|Manager|Secretary|Growth|Financial|Operating|Group|Company|Limited|Holdings?|International|Annual|Report|Board|Committee|Stock|Exchange|Hong|Kong|The|Just|January|February|March|April|May|June|July|August|September|October|November|December)\b")
_CJK = r"[\u3400-\u9fff]{2,4}"


def _people(text: str) -> set[str]:
    return {" ".join(found[1].split()) for found in _PERSON.finditer(text) if not _NOT_A_NAME.search(found[1])}


def two_spellings(quotes: list[str], words: str, pages: list[str]) -> tuple[str, str, str] | None:
    """(name, its Chinese characters, the other name) if a stored page prints Chinese characters beside one of two names for the same post.

    A Korean or Cantonese name is often spelled another way in a Mandarin source: 文德一 is Moon Duk Il and also Wen De Yi. Code can't read the characters, so it asks the agent to.
    """
    if not _ROLE.search(" ".join([*quotes, words])) or re.search(r"[\u3400-\u9fff]", words):
        return None  # The agent has compared the characters already, and wrote them down
    sides = [_people(quote) for quote in quotes]
    named = set().union(*sides) if sides else set()
    for name in sorted(named):
        others = {other for side in sides if name not in side for other in side}
        others = {other for other in others if other.casefold() != name.casefold() and other in words}
        if not others or name not in words:
            continue
        beside = re.compile(rf"{re.escape(name)}\s*[(（,|]?\s*({_CJK})(?=先生|女士|小姐|博士|[)）|\s,，]|$)", re.M)
        if found := next((match[1] for page in pages if (match := beside.search(page))), None):
            return name, re.sub(r"(先生|女士|小姐|博士)$", "", found), sorted(others)[0]
    return None


# ------------------------------------------------------------------ an event that is still to come
_HAPPENED = re.compile(r"\b(fell|dropped|declined|decreased|rose|grew|increased|jumped|slumped|plunged|surged|was|were|has (been|already)|have (been|already)|had|announced|reported|released|published|completed|launched|paid|resigned|closed|opened|won|lost|signed)\b|下跌|下降|下滑|上升|增长了|增長了|已", _I)
_TO_COME = re.compile(r"\b(will|would|to be|is due|are due|due (on|in|by)|expect\w*|scheduled|plans?|planned|upcoming|coming|next|forthcoming|could|may|might|is set|are set|set to|aims?|intends?|proposed|until|deadline|from \d|on or (about|before)|pending|hearing|maturit\w+|matures?|expir\w+|ahead)\b|将|將|预计|預計|拟|擬|计划|計劃|即将|即將", _I)


def already_happened(text: str) -> bool:
    """True if the words tell only what has happened. "Third-quarter sales fell 45%" isn't something still to come."""
    return bool(_HAPPENED.search(text)) and not _TO_COME.search(text)


__all__ = ["Side", "already_happened", "amounts_added", "both_true", "opinions_added", "two_spellings"]
