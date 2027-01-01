"""The report as sheets of simple HTML, for the editor and its PDF. Built from the stored report only: its sentences, ratios, findings and sources.

Only the fixed headings and labels are written here. A part without data is left out.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from html import escape
from typing import TYPE_CHECKING, Iterable

from pydantic import BaseModel, ConfigDict, Field

from ..rules.figures import fact_amount
from ..schemas import Ratio, Sentence
from ..settings import config
from .citations import source_link
from .clean import LONGEST, clean
from .content import short

if TYPE_CHECKING:
    from ..api.reports import FactView, ReportView

KINDS = {"lender": "Pre-lending due diligence", "equity": "Equity research", "startup": "Start-up investment research"}
ORIGINAL = "AI-generated report. Not reviewed by a person."
EDITED = "AI-generated report, edited by a person. Edits were not checked against the sources."

_CRITICAL, _HIGH, _WARNING, _GOOD, _NEUTRAL = "#8c1d18", "#b3261e", "#a85b00", "#22633d", "#555a63"
_LEVELS = {"healthy": ("Healthy", _GOOD), "warning": ("Warning", _WARNING), "high": ("High", _HIGH)}
_SEVERITIES = {"critical": ("Critical", _CRITICAL), "high": ("High", _HIGH), "medium": ("Medium", _WARNING), "low": ("Low", _NEUTRAL)}
_CLAIMS = {"proven": ("Proven", _GOOD), "unproven": ("Unproven", _WARNING), "contradicted": ("Contradicted", _HIGH), "untested": ("Untested", _NEUTRAL)}
_STATUS = {"verified": ("Verified", _GOOD), "single_source": ("Single source", _WARNING), "conflicting": ("Conflicting", _HIGH), "not_found": ("Not found", _NEUTRAL), "no_access": ("No access", _NEUTRAL), "open": ("Open", _NEUTRAL)}
_TITLES = {"lender": ("The company", "Can it repay?"), "equity": ("The business", "Are the shares worth the price?"), "startup": ("The company", "Do the numbers work?")}
_FOR = {"lender": "What is good", "equity": "What is attractive", "startup": "What is good"}  # Beside a cautious decision
_AGAINST = {"lender": "What holds it back", "equity": "What holds us back", "startup": "Main concerns"}  # Beside a positive one
# The two figures on the cover, best first.
_COVER = {"lender": ("L16", "L17", "L1"), "bank": ("K1", "K6", "K7"), "insurer": ("N1", "N2", "N3"), "equity": ("RETURN", "REQUIRED_RETURN"), "startup": ("S1", "S2", "M4", "S7")}
# The figures in the side box: a label, and the stored names that fit it.
_FIGURES = {
    "ordinary": (("Revenue", ("revenue",)), ("Adjusted EBITDA", ("adjusted_ebitda",)), ("Operating profit", ("operating_profit",)), ("Net profit", ("net_profit",)), ("Cash", ("cash_unrestricted", "cash_balance"))),
    "bank": (("Net profit", ("net_profit",)), ("Total assets", ("total_assets",)), ("Customer deposits", ("customer_deposits", "deposits")), ("Total equity", ("total_equity",))),
    "insurer": (("Net profit", ("net_profit",)), ("Total assets", ("total_assets",)), ("Total equity", ("total_equity",))),
}
_VALUES = ("VALUE", "DCF", "REVERSE_DCF", "RETURN", "REQUIRED_RETURN", "SECOND_RETURN")
# Graded by a rule of their own, so their general limits would mislead (A4.9, A5.2).
_OWN_RULE = {"K1", "K7", "L18", "S7", "S8", "M4"}
_INTERNAL = re.compile(r"rule version|^In [A-Z]{3}$")  # Notes for the reviewers of the rules, and a currency that the figure shows already
_BY_CODE = ("Model result: ", "This result was made without: ", "Verdict: ", "Conditions: ", "The numbers behind it: ", "Rule used: ", "Confidence: ")


class Sheet(BaseModel):
    """One part of the report, shown as a sheet of paper."""
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    title: str = Field(max_length=200)  # For the outline
    html: str = Field(max_length=LONGEST)  # Only the tags and classes that the server allows. Everything else is removed


# ------------------------------------------------------------------ small pieces of HTML
def _e(text: object) -> str:
    return escape(str(text), quote=False)


def _pill(word_colour: tuple[str, str]) -> str:
    return f'<span class="sv" style="background-color:{word_colour[1]}">{_e(word_colour[0])}</span>'


def _list(items: Iterable[str]) -> str:
    rows = "".join(f"<li>{item}</li>" for item in items if item)
    return f"<ul>{rows}</ul>" if rows else ""


def _table(heading: list[tuple[str, int]], rows: list[list[str]], ids: list[str] | None = None, named: bool = True) -> str:
    """named: the first cell is the row's short name, in bold. False if it holds a whole sentence."""
    top = "".join(f'<th scope="col" style="width:{width}%">{_e(name)}</th>' for name, width in heading)
    marks = [f' id="{place}"' for place in ids] if ids else [""] * len(rows)
    first = ('<th scope="row">', "</th>") if named else ("<td>", "</td>")
    return f'<table class="dt"><thead><tr>{top}</tr></thead><tbody>' + "".join(f'<tr{mark}>{first[0]}{row[0]}{first[1]}{"".join(f"<td>{cell}</td>" for cell in row[1:])}</tr>' for mark, row in zip(marks, rows)) + "</tbody></table>"


def long_date(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def _short_date(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def money(amount: Decimal, currency: str | None) -> str:
    """RMB 11,432.3m. From 100,000 million it is written in billions."""
    size = abs(amount)
    value, unit = (amount / 10**9, "bn") if size >= 10**11 else (amount / 10**6, "m") if size >= 10**6 else (amount, "")
    places = ".1f" if unit else ",.0f" if amount == amount.to_integral_value() else ",.2f"
    return f"{f'{currency} ' if currency else ''}{value:{places if places.startswith(',') else ',' + places}}{unit}"


def _stop(text: str) -> str:
    text = text.strip()
    return text if not text or text[-1] in ".!?…" else f"{text}."


def _plain(text: str) -> str:
    """A sentence of an agent or of code, with stored names such as as_of_date in normal words."""
    text = _stop(re.sub(r"\b[a-z]+(?:_[a-z0-9]+)+\b", lambda match: match[0].replace("_", " "), text))
    return _e(text[:1].upper() + text[1:])


def _exact(text: str) -> set[str]:
    """The figures of a sentence that are exact enough to know it by, such as 5,403.5 and 0.25x."""
    return {found.rstrip(".,") for found in re.findall(r"-?\d[\d,]*\.\d+x?|\d{1,3}(?:,\d{3})+", text)}


class _Sources:
    """Numbers each source when it is first cited, so [1] is the first one that a reader meets."""

    def __init__(self, data: "ReportView"):
        self._data, self.numbers = data, {}
        self._facts = {fact.id: fact for fact in data.facts}
        self._ratios = {ratio.id: ratio for ratio in data.ratios}

    def number(self, document_id: str) -> int:
        return self.numbers.setdefault(document_id, len(self.numbers) + 1)

    def _mark(self, pages: dict[str, list[str]]) -> str:
        """[1, p.96, 104; 2] with a link to the list of sources."""
        parts = []
        for document_id, names in list(pages.items())[:4]:
            names = [name for name in dict.fromkeys(names) if name]
            shown = ", ".join([str(self.number(document_id)), *([f"p.{names[0]}", *names[1:4]] if names else [])]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
            parts.append(f'<a href="#source-{self.number(document_id)}">{shown}</a>')
        return f" [{'; '.join(parts)}]" if parts else ""

    def facts(self, fact_ids: Iterable[str]) -> str:
        pages: dict[str, dict[int, str]] = {}
        for fact in (self._facts[item] for item in fact_ids if item in self._facts):
            pages.setdefault(fact.document_id, {})[fact.page_number] = fact.citation.pages[0].text.removeprefix("p. ")
        return self._mark({document_id: [text for _, text in sorted(found.items())] for document_id, found in pages.items()})

    def _facts_of(self, sentence: Sentence) -> list[str]:
        if sentence.kind == "judgement" or sentence.fact_ids:
            return sentence.fact_ids
        return [fact_id for item in sentence.ratio_ids if item in self._ratios for fact_id in self._ratios[item].input_fact_ids]

    def sentence(self, sentence: Sentence) -> str:
        return self.facts(self._facts_of(sentence))

    def sentences(self, sentences: list[Sentence]) -> str:
        return self.facts(fact_id for sentence in sentences for fact_id in self._facts_of(sentence))


class _Builder:
    def __init__(self, data: "ReportView"):
        self.data, self.goal, self.verdict = data, data.case.goal, data.verdict
        self.cite, self.tables, self.sections = _Sources(data), 0, 0
        self.section = {section.key: section for section in data.report.sections}
        self.by_id = {fact.id: fact for fact in data.facts}
        self.kind = data.case.company_type if data.case.company_type in ("bank", "insurer") else "ordinary"
        self.decision = next((item for item in reversed(data.decisions) if item.final_draft_verdict), None)
        self.good = data.verdict.verdict in ("lend", "buy", "invest")
        own = {f"{data.verdict.review_status}.", data.verdict.settled_because}
        self.summary = [item for item in self._sentences("decision_summary") if not item.text.startswith(_BY_CODE) and item.text not in own]

    # -------------------------------------------------------------- parts that many sheets use
    def _sentences(self, key: str) -> list[Sentence]:
        return self.section[key].sentences if key in self.section else []

    def _said(self, sentence: Sentence) -> str:
        """A sentence with its sources. A weak one is marked, never shown as proven."""
        doubt = {"unsupported": " (not supported by its source)", "partly_supported": " (only partly supported by its source)"}.get(sentence.citation_result or "", "")
        text, cited = _e(sentence.text.strip()), f"{doubt}{self.cite.sentence(sentence)}"
        return f"{text[:-1]}{cited}." if cited and text.endswith(".") else f"{text}{cited}"

    def _reason(self, text: str) -> str:
        """A reason of the Decision agent, which has no sources of its own. It gets those of the checked sentences with the same figures."""
        wanted, chosen = _exact(text), []
        checked = [(sentence, _exact(sentence.text) & wanted) for key in self.section for sentence in self._sentences(key) if sentence.kind == "fact" and sentence.citation_result == "supported" and not sentence.text.startswith(_BY_CODE)]
        while wanted and len(chosen) < 3:
            sentence, shared = max(checked, key=lambda item: len(item[1] & wanted), default=(None, set()))
            if not shared & wanted:
                break
            chosen.append(sentence)
            wanted -= shared
        return f"{_plain(text).rstrip('.')}{self.cite.sentences(chosen)}."

    def _paragraphs(self, sentences: list[Sentence]) -> str:
        """Three or four sentences to a paragraph."""
        groups: list[list[Sentence]] = []
        size = 0
        for sentence in sentences:
            if not groups or len(groups[-1]) >= 4 or size + len(sentence.text) > 480:
                groups.append([])
                size = 0
            groups[-1].append(sentence)
            size += len(sentence.text)
        return "".join(f"<p>{' '.join(map(self._said, group))}</p>" for group in groups)

    def _caption(self, words: str) -> str:
        self.tables += 1
        return f'<p class="cap">Table {self.tables}. {_e(words)}</p>'

    def _heading(self, title: str) -> str:
        self.sections += 1
        return f"<h2><span>{self.sections}</span> {_e(title)}</h2>"

    def _sheet(self, name: str, title: str, body: str) -> Sheet | None:
        """A numbered section, or nothing if there is nothing to say."""
        return Sheet(id=name, title=f"{self.sections + 1}. {title}", html=clean(self._heading(title) + body)) if body else None

    # -------------------------------------------------------------- ratios
    def _currency(self, ratio: Ratio) -> str | None:
        return next((self.by_id[item].currency for item in ratio.input_fact_ids if item in self.by_id and self.by_id[item].currency), None)

    def _result(self, ratio: Ratio) -> str:
        """The display text of the ratio. A large amount is written in millions, with its currency."""
        if ratio.value is not None and re.fullmatch(r"-?[\d,]+\.\d\d", ratio.display) and abs(Decimal(ratio.value)) >= 10**6:
            return money(Decimal(ratio.value), self._currency(ratio))
        return ratio.display

    def _main(self, code: str) -> Ratio | None:
        return next((ratio for ratio in self.data.ratios if ratio.code == code and ratio.case_name == "base" and ratio.variant == "main" and ratio.result == "ok"), None)

    def _limits(self, ratio: Ratio) -> str:
        """Healthy is 1.50x or more. High is below 1.00x. Only if these limits really gave this level."""
        rule = self.data.levels.get(ratio.code)
        if rule is None or ratio.code in _OWN_RULE or ratio.level_source not in (None, "general") or ratio.value is None or ratio.level is None or rule.unit == "currency":
            return ""
        value, healthy, high = Decimal(ratio.value), *(None if limit is None else Decimal(limit) for limit in (rule.healthy, rule.high))
        above = rule.better == "higher"
        met = lambda limit: value >= limit if above else value <= limit  # noqa: E731
        level = "healthy" if healthy is not None and met(healthy) else "high" if high is not None and not met(high) else "warning"
        if level != (ratio.raw_level or ratio.level):
            return ""

        def write(limit: Decimal) -> str:
            if rule.unit in ("percent", "points"):
                return f"{(limit * 100).normalize():f}{'%' if rule.unit == 'percent' else ' points'}"
            return f"{limit:.2f}x" if rule.unit == "x" else f"{limit.normalize():f} {rule.unit}"
        return " ".join(filter(None, [f"Healthy is {write(healthy)} or {'more' if above else 'less'}." if healthy is not None else "", f"High is {'below' if above else 'above'} {write(high)}." if high is not None else ""]))

    def _meaning(self, ratio: Ratio) -> str:
        others = [other for other in self.data.ratios if other.code == ratio.code and other.case_name == "base" and other.variant != "main" and other.result == "ok"]
        why = next((note for note in ratio.notes if not _INTERNAL.search(note)), "")
        notes = [self._limits(ratio) or _stop(why or ratio.formula)]
        if ratio.sector_level and ratio.sector_level != ratio.level:
            notes.append(f"Sector level: {_LEVELS[ratio.sector_level][0]}.")
        if ratio.capped:
            notes.append("No professional benchmark, so capped at Warning.")
        notes += [f"{other.variant[0].upper()}{other.variant[1:]}: {self._result(other)}." for other in others[:2]]
        return " ".join(notes)

    def _ratio_tables(self) -> str:
        base = [ratio for ratio in self.data.ratios if ratio.case_name == "base" and ratio.variant == "main"]
        shown = [ratio for ratio in base if ratio.sets_level and ratio.result != "not_found"]
        made = ""
        if shown:
            rows = [[_e(f"{ratio.name} ({ratio.code})" + (", estimate" if ratio.estimate else "")), f"<b>{_e(self._result(ratio))}</b>", _pill(_LEVELS[ratio.level]) if ratio.level else "–", _e(self._meaning(ratio))] for ratio in shown]
            made += self._caption("The ratios that matter") + f"<p>{_e(_stop(self.verdict.review_status))}</p>" + _table([("Check", 29), ("Result", 17), ("Level", 14), ("What it means", 40)], rows)
        made += self._cases()
        extra = [ratio for ratio in self.data.ratios if ratio.case_name == "base" and not ratio.sets_level and not ratio.family and ratio.code not in _VALUES and ratio.result == "ok"]
        if extra:
            made += self._caption("Other figures") + _table([("Figure", 40), ("Result", 20), ("How it is worked out", 40)], [[_e(ratio.name + ("" if ratio.variant == "main" else f", {ratio.variant}")), f"<b>{_e(self._result(ratio))}</b>", _e(ratio.formula)] for ratio in extra])
        if missing := list(dict.fromkeys(ratio.name for ratio in base if ratio.result == "not_found")):
            made += f"<p>Not calculated, because a figure wasn't found: {_e(', '.join(missing))}.</p>"
        return made

    def _notes(self) -> str:
        """What code assumed or estimated for the ratios, each said once."""
        notes: dict[str, list[str]] = {}
        for ratio in self.data.ratios:
            if ratio.case_name == "base" and ratio.variant == "main" and ratio.sets_level and ratio.result == "ok":
                for note in ratio.notes:
                    if not _INTERNAL.search(note):
                        notes.setdefault(note, []).append(ratio.name)
        return f"<h3>Notes on the ratios</h3>" + _list(f"{_e(_stop(note))} Used in: {_e(', '.join(names))}." for note, names in notes.items()) if notes else ""

    def _cases(self) -> str:
        """Worse cases for a loan. What a share is worth in each case for listed shares."""
        if self.goal == "lender":
            found = {(ratio.code, ratio.case_name): ratio for ratio in self.data.ratios if ratio.variant == "main" and ratio.result != "not_found"}
            codes = [code for code in ("L16", "L17", "L1") if (code, "downside") in found]
            cases = [name for name in ("base", "downside", "severe") if any((code, name) in found for code in codes)]
            if not codes:
                return ""
            width = 76 // len(codes)
            return self._caption("If things get worse") + _table([("Case", 24), *((found[code, "downside"].name, width) for code in codes)], [[name.capitalize(), *(_e(found[code, name].display) if (code, name) in found else "–" for code in codes)] for name in cases])
        values = [ratio for ratio in self.data.ratios if ratio.code in _VALUES and ratio.result == "ok"] if self.goal == "equity" else []
        if not values:
            return ""
        currency = self._price()[1]
        rows = [["Share price", f"<b>{_e(self._price()[0])}</b>", self._price()[2]]] if self._price()[0] else []
        for ratio in values:
            each = ratio.code in ("VALUE", "DCF")
            name = ratio.name if ratio.code != "DCF" else f"{ratio.name}, {ratio.variant}"
            result = f"{currency} {ratio.display}" if each and currency and currency not in ratio.display else ratio.display
            rows.append([_e(name + (", estimate" if ratio.estimate else "")), f"<b>{_e(result)}</b>", _e(ratio.formula)])
        return self._caption("What a share could be worth") + _table([("Case", 42), ("Result", 20), ("How it is worked out", 38)], rows)

    def _price(self) -> tuple[str, str | None, str]:
        """(text, currency, source) of the share price."""
        intake = self.data.case.intake
        if intake.share_price:
            return f"{intake.share_price_currency or ''} {intake.share_price}".strip(), intake.share_price_currency, _e(f"Given by the user{f', from {intake.share_price_source}' if intake.share_price_source else ''}{f', at {long_date(intake.share_price_date)}' if intake.share_price_date else ''}. Not checked by our AI agent")
        fact = self._newest(("share_price",))
        if fact is None:
            return "", None, ""
        return f"{fact.currency or ''} {fact.value}".strip(), fact.currency, _e(f"At {long_date(fact.period_end)}" if fact.period_end else "") + self.cite.facts([fact.id])

    # -------------------------------------------------------------- key figures
    def _newest(self, names: tuple[str, ...]) -> "FactView | None":
        """The newest full-year or year-end figure that the ratios use, or the newest one there is."""
        used = {item for ratio in self.data.ratios if ratio.case_name == "base" for item in ratio.input_fact_ids}
        found = [fact for fact in self.data.facts if fact.item in names and fact.value is not None and fact.scope == "group"]
        whole = lambda fact: not fact.period_start or not fact.period_end or (fact.period_end - fact.period_start).days > 350  # noqa: E731
        return max(found, key=lambda fact: (fact.id in used, whole(fact), fact.period_end or date.min, -ord(fact.tier)), default=None)

    def _figures(self) -> str:
        lines = []
        for label, names in _FIGURES[self.kind]:
            fact = self._newest(names)
            if fact is None or fact.unit != "currency":
                continue
            end, start = fact.period_end, fact.period_start
            year = bool(end and start and (end - start).days > 350)
            when = "" if not end else f", {end.year}" if year and end.month == 12 else f", year to {_short_date(end)}" if year else f", {_short_date(start)} to {_short_date(end)}" if start else f", {_short_date(end)}"
            lines.append(f"<p>{_e(label + when)}<br><b>{_e(money(fact_amount(fact), fact.currency))}</b></p>")
        return "".join(lines[:5])

    def _cover_figures(self) -> str:
        codes = _COVER[self.kind if self.goal == "lender" and self.kind != "ordinary" else self.goal]
        shown = [ratio for code in codes if (ratio := self._main(code))]
        worst = sorted((ratio for ratio in self.data.ratios if ratio.case_name == "base" and ratio.variant == "main" and ratio.result == "ok" and ratio.level and ratio.code not in codes), key=lambda ratio: ["high", "warning", "healthy"].index(ratio.level))
        shown = [*shown, *worst][:2]
        cells = "".join(f'<div><p>{_e(ratio.name + (", estimate" if ratio.estimate else ""))}</p><p class="num">{_e(self._result(ratio))}</p>{f"<p>{_e(note)}</p>" if (note := self._limits(ratio)) else ""}</div>' for ratio in shown)
        return f'<hr><div class="two2">{cells}</div>' if cells else ""

    # -------------------------------------------------------------- the sheets
    def cover(self) -> Sheet:
        lead = f"{_stop(self.verdict.step)} {_stop(self.verdict.rule_used)}"
        return Sheet(id="cover", title="Cover", html=clean(f'<h1>{_e(self.data.case.company.legal_name)}</h1><p class="lead">{_e(lead)}</p>{self._cover_figures()}'))

    def _lean(self, points: list[str]) -> int:
        """Above zero if the ratios that these reasons name are healthy, below zero if they are High."""
        said = _exact(" ".join(points))
        levels = [ratio.level for ratio in self.data.ratios if ratio.case_name == "base" and ratio.result == "ok" and ratio.display.split()[0].rstrip("%") in said]
        return levels.count("healthy") - levels.count("high")

    def _sides(self) -> list[tuple[str, list[str]]]:
        """The agent's two lists of reasons, the ones behind the decision first.

        In live runs "for" meant "for lending" in one report and "for selling" in another. So the ratios say which list is the good one. Without them, both stand in one list.
        """
        if self.decision is None:
            return []
        one, two = self.decision.reasons_for, self.decision.reasons_against
        difference = self._lean(one) - self._lean(two)
        if not difference:
            return [("Reasons on both sides", [*one, *two])]
        good, bad = (one, two) if difference > 0 else (two, one)
        return [("Why", good), (_AGAINST[self.goal], bad)] if self.good else [("Why", bad), (_FOR[self.goal], good)]

    def view(self) -> Sheet:
        """The decision on one page: the strongest reasons, and what would change it."""
        verdict, decision = self.verdict, self.decision
        name, _, scope = verdict.headline.rstrip(")").partition(" (")
        more = scope[:1].upper() + scope[1:] or ("Information is missing, so this can change once it arrives" if verdict.missing_information else verdict.rule_used)
        left = "".join(f"<h3>{title}</h3>{_list(map(self._reason, points))}" for title, points in self._sides() if points)
        if not left and self.summary:
            left = f"<h3>Why</h3>{_list(map(self._said, self.summary))}"
        if verdict.conditions and verdict.verdict.endswith("with_conditions"):
            left += f"<h3>Conditions</h3>{_list(map(_plain, verdict.conditions))}"
        if decision and decision.would_change_verdict:
            left += f"<h3>What would change the decision</h3>{_list(map(_plain, decision.would_change_verdict))}"
        figures = self._figures()
        side = f'<p>Confidence</p><p class="num">{_e(verdict.confidence.capitalize())}</p><p>{_e(verdict.confidence_reason)}</p>' + (f"<p>{_e(verdict.settled_because)}</p>" if verdict.settled_because else "") + (f"<hr>{figures}" if figures else "")
        rule = f'<p class="rule"><b>Rule behind the decision</b><br>{_e(" ".join(_stop(item) for item in [verdict.rule_used, *verdict.rule_reasons]))}</p>'
        without = f'<p><b>This result was made without:</b> {_e(" ".join(_stop(text) for text in self.data.started_without))}</p>' if self.data.started_without else ""
        return Sheet(id="view", title="Our view", html=clean(f'<h1>Our view</h1><p class="call">{_e(f"{_stop(name)} {_stop(more)}")}</p>{without}<div class="side"><div>{left}</div><aside>{side}</aside></div>{rule}<p>{_e(verdict.disclosure)}</p>'))

    def summing_up(self) -> Sheet | None:
        """The checked summary of the report, sentence by sentence. Our view already shows it if the decision has no reasons."""
        if not self.decision or not (self.decision.reasons_for or self.decision.reasons_against):
            return None
        return self._sheet("summary", "The decision in detail", self._paragraphs(self.summary))

    def company(self) -> Sheet | None:
        given = self.data.case.assumptions
        return self._sheet("company", _TITLES[self.goal][0], self._paragraphs(self._sentences("company_snapshot")) + (f"<h3>Assumptions</h3>{_list(map(_plain, given))}" if given else ""))

    def claims(self) -> Sheet | None:
        if not self.data.claims:
            return None
        rows = [[_e(claim.text), _pill(_CLAIMS[claim.label]), _e(claim.reason or "–") + self.cite.facts(claim.evidence_fact_ids)] for claim in sorted(self.data.claims, key=lambda claim: not claim.key)]
        self_made = self._caption("Claims tested") + _table([("Claim", 38), ("Result", 18), ("What we found", 44)], rows, named=False)
        return self._sheet("claims", "Are the claims true?", self_made)

    def _yearly(self) -> str:
        """What the return means after 1, 2 and 3 years (A4.7). The lines above it say where the share price comes from."""
        tables = self.data.valuation.yearly if self.data.valuation else []
        if not tables:
            return ""
        names, money_ = {"bear": "Bear", "base": "Middle", "bull": "Bull"}, _e(self.data.valuation.currency or "")
        made = "".join(f"<h3>{_e(table.method)}</h3>" + _table([("Case", 12), ("Value today", 16), ("Worth more than the price?", 20), ("Yearly return", 13), ("Year 1", 13), ("Year 2", 13), ("Year 3", 13)],
                                                                    [[names[row.case], f"{money_} {row.value}", _e(row.worth_more), f"{(Decimal(row.yearly_return) * 100).quantize(Decimal('0.1'))}%", *row.years] for row in table.rows]) for table in tables)
        return f"<h3>What the return could mean each year</h3>{made}<p>An illustration based on our assumptions, not a forecast.</p>"

    def analysis(self) -> Sheet | None:
        said = self._sentences("analysis")
        return self._sheet("analysis", _TITLES[self.goal][1], self._paragraphs(said[:3]) + self._yearly() + self._ratio_tables() + (f"<h3>What the figures say</h3>{self._paragraphs(said[3:])}" if said[3:] else "") + self._notes())

    def evidence(self) -> Sheet | None:
        """What two sources say, side by side."""
        claims, rank, rows = {claim.id: claim for claim in self.data.claims}, [*_SEVERITIES, None], []
        for conflict in sorted(self.data.conflicts, key=lambda conflict: rank.index(conflict.severity)):
            passages = [f"“{_e(short(self.by_id[item].quote, 220))}”{self.cite.facts([item])}" for item in conflict.fact_ids if item in self.by_id] + [f"“{_e(short(claims[item].quote, 220))}” (claim)" for item in conflict.claim_ids if item in claims]
            level = ("Explained", _GOOD) if conflict.state == "explained" else _SEVERITIES.get(conflict.severity, ("Open", _NEUTRAL))
            rows.append([passages[0] if passages else "–", "<br>".join(passages[1:]) or "–", f"{_plain(conflict.likely_explanation)}<br>To settle it: {_plain(conflict.settling_action)}", _pill(level)])
        table = self._caption("Both passages side by side") + _table([("One source says", 24), ("Another says", 24), ("Likely explanation", 37), ("Severity", 15)], rows, named=False) if rows else ""
        return self._sheet("evidence", "What the company says, and what the evidence shows", self._paragraphs(self._sentences("contradictions")) + table)

    def risks(self) -> Sheet | None:
        return self._sheet("risks", "Main risks and recent changes", _list(map(self._said, self._sentences("risks_and_changes"))))

    def next(self) -> Sheet | None:
        section = self.section.get("actions")
        rows = [[_e(action.what), _e(action.why), _e(action.owner), _e(action.when)] for action in section.actions] if section else []
        return self._sheet("next", "What to do next", self._paragraphs(self._sentences("actions")) + (_table([("What to do", 38), ("Why", 30), ("Who", 16), ("When", 16)], rows, named=False) if rows else ""))

    def coverage(self) -> Sheet | None:
        asked = self.data.coverage
        if not asked:
            return None
        gaps = _list(map(_plain, {gap.request.casefold(): gap.request for gap in self.data.gaps}.values()))
        rows = [[f"<b>{item.id}</b> {_e(item.text)}{' *' if item.critical else ''}", _pill(_STATUS[item.status])] for item in asked]
        left_out = "".join(f"<p>{_e(item.text)}</p>" for item in self._sentences("coverage") if item.text.startswith("Left out:"))
        return self._sheet("coverage", "What we couldn’t confirm", (f"<h3>Still missing</h3>{gaps}" if gaps else "<p>No gap is on record.</p>") + self._caption("Every question and its answer") + _table([("Question", 78), ("Status", 22)], rows, named=False)
                           + ("<p>* Critical questions decide the confidence.</p>" if any(item.critical for item in asked) else "") + left_out)

    def sources(self) -> Sheet | None:
        pages: dict[str, dict[int, str]] = {}
        for fact in self.data.facts:
            pages.setdefault(fact.document_id, {})[fact.page_number] = fact.citation.pages[0].text.removeprefix("p. ")
        known = {document.id: document for document in self.data.sources if document.id in pages}
        for document_id in known:
            self.cite.number(document_id)
        rows, ids = [], []
        for document_id, number in self.cite.numbers.items():
            if (document := known.get(document_id)) is None:
                continue
            address, used = source_link(document), [text for _, text in sorted(pages[document_id].items()) if text]
            title = _e(short(document.title, 160))
            rows.append([str(number), (f'<a href="{escape(address)}">{title}</a>' if address else title) + (f"<br>{_e(document.publisher)}" if document.publisher else ""), _short_date(document.published_on) if document.published_on else "Unknown", document.tier, _e(", ".join(used)) or "–"])
            ids.append(f"source-{number}")
        return self._sheet("sources", "Sources", _table([("No.", 8), ("Document", 46), ("Date", 16), ("Tier", 9), ("Pages used", 21)], rows, ids)) if rows else None


_QUESTION = r"(?:COM|LEN|EQ|STA|USER)-\d+"
_RECORD = r"(?:fact|conf|find|gap|claim|ratio|page|doc)_[0-9a-f]{6,}"


def _no_codes(html: str, names: dict[str, str]) -> str:
    """Rule codes, checklist IDs and record IDs mean nothing to a reader: "Debt service cover (L1)" is "Debt service cover". Only text changes, never a tag."""
    code = "|".join(re.escape(code) for code in sorted(names, key=len, reverse=True)) or r"(?!)"
    one = rf"(?:{_QUESTION}|{_RECORD}|(?:{code})\b(?!-)|A\d{{1,2}}(?:\.\d+)?)"
    aside, listed = re.compile(rf"\s*\((?:questions? |gaps? )?{one}(?:(?:, | and |, and |; |/){one})*\)"), re.compile(rf":\s*{_QUESTION}(?:(?:, | and ){_QUESTION})*(?=\s*(?:[.;]|$))")
    rule = re.compile(r" (?:in|of|by|under) (?:rule |section )?A\d{1,2}\.\d+\b")
    asked, bare = re.compile(rf"\b{_QUESTION}(?: \(critical\))?:? ?"), re.compile(rf"\b({code})\b(?!-)")

    def named(match: re.Match) -> str:
        name = names[match[1]]
        return "" if match.string[match.end():].lstrip(" :").casefold().startswith(name.casefold()) else name

    def words(text: str) -> str:
        cleaned = bare.sub(named, asked.sub("", listed.sub("", rule.sub("", aside.sub("", text)))))
        cleaned = cleaned if text[:1] == " " else cleaned.lstrip()
        return text if cleaned == text else re.sub(r" +([.,;:])", r"\1", re.sub(r" {2,}", " ", cleaned))

    return "".join(piece if piece.startswith("<") else words(piece) for piece in re.split(r"(<[^>]*>)", html))


def build_sheets(data: "ReportView") -> list[Sheet]:
    """The agents' report, for people who don't know the rule codes."""
    names = {code: rule["name"] for code, rule in config()["levels"].items() if any(ratio.code == code for ratio in data.ratios)} | {ratio.code: ratio.name for ratio in data.ratios if re.fullmatch(r"[A-Z]\d{1,2}", ratio.code)}
    return [sheet if sheet.id == "sources" else sheet.model_copy(update={"html": clean(_no_codes(sheet.html, names))}) for sheet in _all_sheets(data)]


def _all_sheets(data: "ReportView") -> list[Sheet]:
    """The order matters: sources get their numbers as they are cited."""
    make = _Builder(data)
    return [sheet for part in (make.cover, make.view, make.summing_up, make.company, make.claims, make.analysis, make.evidence, make.risks, make.next, make.coverage, make.sources) if (sheet := part())]
