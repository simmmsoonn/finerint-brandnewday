"""One record of content for each finished report (O17). The web page, the PDF and the Word file all draw this, in whatever design was chosen.

It holds words, figures, tables, chart data, sources and their order, and never a colour, a font or a page break. Code fills every table, chart and number
on the cover from stored facts and ratios. The agents' sentences only explain them. What each type of report needs is in config/report_formats.yaml.
Texts are plain words with <b>, <br> and links: <a href="#source-3">3, p.96</a> leads to the list of sources.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from html import escape
from statistics import median
from typing import TYPE_CHECKING, Any, Iterable, Literal

from pydantic import BaseModel, Field

from ..agents.explain import in_words
from ..agents.gaps import words_of
from ..agents.formats import CLOSING, format_of, main_section, sections_of
from ..rules.conditions import how_to_check, is_condition, when_due
from ..rules.engine import about_a_loan
from ..rules.equity import yearly_return
from ..rules.figures import D, Fig, fact_amount, forward_multiple, peer_name, same_company
from ..rules.lender import INTANGIBLES_ADDED_BACK, LOSS_ADDED_BACK
from ..rules.lacking import lacking, words_for
from ..rules.prices import AUTOMATIC, price_origin
from ..rules.prices import say as day_words
from ..rules.results import NOT_FOUND, Results, fuller_lines, history_lines, latest_lines
from ..rules.verdict import missing_reason, without_decision
from ..schemas import Ratio, Sentence
from ..settings import config, report_formats
from .citations import source_link

if TYPE_CHECKING:
    from ..api.reports import FactView, ReportView

ORIGINAL = "AI-generated report. Not reviewed by a person."
NO_REASON = "No reason is stored"
LEVELS = {"healthy": "Healthy", "warning": "Warning", "high": "High"}
CLAIMS = {"proven": "Proven", "unproven": "Unproven", "contradicted": "Contradicted", "untested": "Untested"}
STATUS = {"partly": "Partly confirmed", "verified": "Verified", "single_source": "Single source", "conflicting": "Conflicting", "not_found": "Not found", "no_access": "No access", "open": "Open"}
JUDGED = "Likelihood and impact are the agent’s judgement. They don’t change the decision."
_WHY = {"not_found": "We looked and didn’t find it", "no_access": "The source couldn’t be opened", "limit_reached": "The research ended before it was found", "error": "A source failed while we looked", "not_disclosed": "The company doesn’t publish it"}
_TOPICS = {"COM-1": "Company and owners", "COM-2": "Directors and managers", "COM-3": "Business and market", "COM-4": "Warning events", "COM-5": "Recent news", "EQ-1": "Growth", "EQ-2": "Profit and cash", "EQ-3": "Value", "EQ-4": "Use of capital", "EQ-5": "Minority shareholders", "EQ-6": "Events",
           "EQ-7": "Audit", "EQ-8": "Debt", "LEN-1": "The request", "LEN-2": "Cash flow", "LEN-3": "Debt", "LEN-4": "Working capital", "LEN-5": "Audit and covenants", "LEN-6": "Security", "LEN-7": "Authority", "STA-1": "Founders", "STA-2": "Revenue", "STA-3": "Cash and customers", "STA-4": "Market",
           "STA-5": "Technology", "STA-6": "The round"}
_FIGURES = {
    "ordinary": (("Revenue", ("revenue",)), ("Adjusted EBITDA", ("adjusted_ebitda",)), ("Operating profit", ("operating_profit",)), ("Net profit", ("net_profit",)), ("Cash", ("cash_unrestricted", "cash_balance"))),
    "bank": (("Net profit", ("net_profit", "net_profit_attributable")), ("Total assets", ("total_assets",)), ("Customer deposits", ("customer_deposits", "deposits")), ("Total equity", ("total_equity",))),
    "insurer": (("Net profit", ("net_profit", "net_profit_attributable")), ("Total assets", ("total_assets",)), ("Total equity", ("total_equity",))),
}
_OWN_COVER = {"bank": ("K1", "K6", "K4"), "insurer": ("N1", "N2", "N3")}  # For a lender
# Graded by a rule of their own, so their general limits would mislead (A4.9, A5.2)
_OWN_RULE = {"K1", "K7", "L18", "S7", "S8", "M4"}
_INTERNAL = re.compile(r"rule version|^In [A-Z]{3}$|^Shortfall after interest")  # Notes for the reviewers of the rules, and what the report shows elsewhere
BY_CODE = ("Analysis result: ", "Model result: ", "This result was made without: ", "Verdict: ", "Conditions: ", "The numbers behind it: ", "Rule used: ", "Confidence: ", "12-month target", "Decided by ")
_HOLDER = re.compile(r"holder|shareholder|stake|owner|interest_in_shares", re.I)


_GOES_ON = re.compile(r"(so|that|this|these|those|it|they|such|which|but|and|however|therefore|hence)\b", re.I)
_MONTH_NAMES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


class Metric(BaseModel):
    label: str
    value: str
    note: str = ""


class Column(BaseModel):
    name: str
    width: int  # A share of the table, in percent


class Bars(BaseModel):
    name: str
    values: list[float | None]


class Range(BaseModel):
    label: str
    low: float
    middle: float
    high: float


class Chart(BaseModel):
    """Figures for one chart. Each design draws it in its own style, always with the exact values beside the marks."""
    id: str
    kind: Literal["range", "bars"]
    title: str  # A question
    unit: str
    places: int = 1  # Digits after the point
    labels: list[str] = Field(default_factory=list)  # Of the groups of bars
    bars: list[Bars] = Field(default_factory=list)
    ranges: list[Range] = Field(default_factory=list)
    line: float | None = None  # One line across everything, such as today's price
    line_label: str = ""
    source: str
    words: str  # The same in one sentence


class Item(BaseModel):
    kind: Literal["h3", "p", "ul", "table", "note", "chart"]
    text: str = ""
    items: list[str] = Field(default_factory=list)
    caption: str = ""
    columns: list[Column] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    places: list[str] = Field(default_factory=list)  # An ID for each row, so a source can be linked to
    chart: str | None = None


class Part(BaseModel):
    key: str
    title: str
    items: list[Item]


class View(BaseModel):
    verdict: str  # The decision in one or two sentences
    without: list[str] = Field(default_factory=list)
    reasons_title: str = "Three reasons"
    reasons: list[str]
    against_title: str = ""
    against: list[str] = Field(default_factory=list)
    main_risk: str = ""
    conditions: list[str] = Field(default_factory=list)
    would_change: list[str] = Field(default_factory=list)
    confidence: str
    confidence_reason: str
    settled: str | None = None
    rule: str
    key_facts: list[tuple[str, str]] = Field(default_factory=list)


class Content(BaseModel):
    title: str
    type: str
    date: str
    decision: str  # "Hold". What it covers is in `scope`
    scope: str = ""
    result_label: str
    headline: str
    metrics: list[Metric]
    view: View
    disclosure: str = ""  # Rule A2.7 asks for this note close to the decision
    body: list[Part]
    charts: list[Chart] = Field(default_factory=list)
    status: str = ORIGINAL
    levels_note: str  # Says that the levels are a draft
    problems: list[str] = Field(default_factory=list)  # What the final check found missing. The report says it openly


# ------------------------------------------------------------------ words
def e(text: object) -> str:
    return escape(str(text), quote=False)


def short(text: str, most: int) -> str:
    """Cut between two words, with a mark that something was left out."""
    return text if len(text) <= most else text[:most].rsplit(None, 1)[0].rstrip(" ,;:") + " …"


def long_date(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def short_date(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def money(amount: Decimal, currency: str | None) -> str:
    """RMB 11,432.3m. From 100,000 million it is written in billions."""
    size = abs(amount)
    value, unit = (amount / 10**9, "bn") if size >= 10**11 else (amount / 10**6, "m") if size >= 10**6 else (amount, "")
    places = ".1f" if unit else ",.0f" if amount == amount.to_integral_value() else ",.2f"
    return f"{f'{currency} ' if currency else ''}{value:{places if places.startswith(',') else ',' + places}}{unit}"


def stop(text: str) -> str:
    text = text.strip()
    return text if not text or text[-1] in ".!?…" else f"{text}."


def plain(text: str) -> str:
    """A sentence of an agent or of code, with stored names such as as_of_date in normal words."""
    text = stop(re.sub(r"\b[a-z]+(?:_[a-z0-9]+)+\b", lambda match: match[0].replace("_", " "), text))
    return e(text[:1].upper() + text[1:])


def _exact(text: str) -> set[str]:
    """The figures of a sentence that are exact enough to know it by, such as 5,403.5 and 0.25x."""
    return {found.rstrip(".,") for found in re.findall(r"-?\d[\d,]*\.\d+x?|\d{1,3}(?:,\d{3})+", text)}


def _percent(value: str | Decimal, places: str = "0.1") -> str:
    return f"{(Decimal(value) * 100).quantize(Decimal(places))}%".replace("-", "−")


def _round(value: Decimal) -> str:
    """25 for 25.00, and 2.5 for 2.50."""
    return f"{value.normalize():f}"


def _each(value: str | Decimal) -> str:
    """A price of one share."""
    return f"{Decimal(value).quantize(Decimal('0.01')):,}"


class Sources:
    """Numbers each source when it is first cited, so [1] is the first one that a reader meets."""

    def __init__(self, data: "ReportView"):
        self.numbers: dict[str, int] = {}
        self._facts = {fact.id: fact for fact in data.facts}
        self._ratios = {ratio.id: ratio for ratio in data.ratios}

    def number(self, document_id: str) -> int:
        return self.numbers.setdefault(document_id, len(self.numbers) + 1)

    def facts(self, fact_ids: Iterable[str], *, pages: bool = True) -> str:
        """[1, p.96, 104; 2] with a link to the list of sources."""
        found: dict[str, dict[int, str]] = {}
        for fact in (self._facts[item] for item in fact_ids if item in self._facts):
            found.setdefault(fact.document_id, {})[fact.page_number] = fact.citation.pages[0].text.removeprefix("p. ")
        parts = []
        for document_id, held in list(found.items())[:4]:
            names = [name for name in dict.fromkeys(text for _, text in sorted(held.items())) if name] if pages else []
            shown = ", ".join([str(self.number(document_id)), *([f"p.{names[0]}", *names[1:4]] if names else [])]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
            parts.append(f'<a href="#source-{self.number(document_id)}">{shown}</a>')
        return f" [{'; '.join(parts)}]" if parts else ""

    def sentences(self, sentences: Iterable[Sentence]) -> str:
        ids: list[str] = []
        for sentence in sentences:
            ids += sentence.fact_ids if sentence.kind == "judgement" or sentence.fact_ids else [fact_id for item in sentence.ratio_ids if item in self._ratios for fact_id in self._ratios[item].input_fact_ids]
        return self.facts(ids)


def one_line(text: str, goal: str, missing: list[str]) -> str:
    """The reason in one line. If information is missing, it names what: "the proof is too thin" tells a reader nothing (Y8)."""
    line, lacking = stop(without_decision(text, goal)).rstrip("."), missing_reason(missing)
    return lacking if lacking and len(words_of(line) & words_of(lacking)) < 2 else line


def _table(caption: str, columns: list[tuple[str, int]], rows: list[list[str]], places: list[str] | None = None) -> Item:
    return Item(kind="table", caption=caption, columns=[Column(name=name, width=width) for name, width in columns], rows=rows, places=places or [])


def _p(text: str) -> Item:
    return Item(kind="p", text=text)


def _note(text: str) -> Item:
    return Item(kind="note", text=text)


class Builder:
    def __init__(self, data: "ReportView"):
        self.data, self.case, self.goal, self.verdict = data, data.case, data.case.goal, data.verdict
        self.format, self.cite = format_of(self.goal), Sources(data)
        self.kind = data.case.company_type if data.case.company_type in ("bank", "insurer") else "ordinary"
        self.by_id = {fact.id: fact for fact in data.facts}
        self.ratios = {ratio.id: ratio for ratio in data.ratios}
        self.section = {section.key: section for section in data.report.sections}
        self.goes_on: dict[str, Sentence] = {}  # A table row -> the sentence after it that only makes sense beside it
        self.documents = {document.id: document for document in data.sources}
        self.pages = {fact.page_id: self.documents[fact.document_id] for fact in data.facts if fact.document_id in self.documents}
        self.decision = next((item for item in reversed(data.decisions) if item.final_draft_verdict), None)
        self.good = data.verdict.verdict in ("lend", "buy", "invest")
        self.parts = sections_of(self.case, data.sources, data.verdict.verdict)
        self.history, self.latest = history_lines(data.facts, self.pages, self.case), latest_lines(data.facts, self.pages, self.case)
        self.fuller = fuller_lines(data.facts, self.pages, self.case, self.latest) if self.latest else None
        self.old = "analysis" in self.section  # Written before each type had sections of its own
        own = {f"{data.verdict.review_status}.", data.verdict.settled_because}
        self.summary = [item for item in self.said("decision_summary") if not item.text.startswith(BY_CODE) and item.text not in own]
        self.charts = self._charts()

    # -------------------------------------------------------------- parts that many sections use
    def said(self, key: str) -> list[Sentence]:
        return self.section[key].sentences if key in self.section else []

    def words(self, sentence: Sentence) -> str:
        """A sentence with its sources. A weak one is marked, never shown as proven."""
        doubt = {"unsupported": " (not supported by its source)", "partly_supported": " (only partly supported by its source)"}.get(sentence.citation_result or "", "")
        tiers = [self.by_id[item].tier for item in sentence.fact_ids if item in self.by_id]
        if sentence.kind == "fact" and tiers and not sentence.ratio_ids and all(tier in ("C", "D") for tier in tiers) and not re.search(r"\b(news|outside|third-party|website|web page|press|media|reports? sa(y|id))\b", sentence.text, re.I):
            doubt += " (outside report only, not confirmed by an official source)"
        text, cited = e(sentence.text.strip()), f"{doubt}{self.cite.sentences([sentence])}"
        more = f" {self.words(next_one)}" if (next_one := self.goes_on.get(sentence.id)) else ""
        return (f"{text[:-1]}{cited}." if cited and text.endswith(".") else f"{text}{cited}") + more

    def _reason(self, text: str) -> str:
        """A reason of the Decision agent, which has no sources of its own. It gets those of the checked sentences with the same figures."""
        wanted, chosen = _exact(text), []
        checked = [(sentence, _exact(sentence.text) & wanted) for section in self.section.values() for sentence in section.sentences if sentence.kind == "fact" and sentence.citation_result == "supported" and not sentence.text.startswith(BY_CODE)]
        while wanted and len(chosen) < 3:
            sentence, shared = max(checked, key=lambda item: len(item[1] & wanted), default=(None, set()))
            if not shared & wanted:
                break
            chosen.append(sentence)
            wanted -= shared
        return f"{plain(text).rstrip('.')}{self.cite.sentences(chosen)}."

    def _paragraphs(self, sentences: list[Sentence]) -> list[Item]:
        """Three or four sentences to a paragraph."""
        groups: list[list[Sentence]] = []
        size = 0
        for sentence in sentences:
            if not groups or len(groups[-1]) >= 4 or size + len(sentence.text) > 480:
                groups.append([])
                size = 0
            groups[-1].append(sentence)
            size += len(sentence.text)
        return [_p(" ".join(map(self.words, group))) for group in groups]

    def _newest(self, names: tuple[str, ...]) -> "FactView | None":
        """The newest full-year or year-end figure that the ratios use, or the newest one there is."""
        used = {item for ratio in self.data.ratios if ratio.case_name == "base" for item in ratio.input_fact_ids}
        found = [fact for fact in self.data.facts if fact.item in names and fact.value is not None and fact.scope == "group" and same_company(fact.company, self.case.company.legal_name)]
        whole = lambda fact: not fact.period_start or not fact.period_end or (fact.period_end - fact.period_start).days > 350  # noqa: E731
        return max(found, key=lambda fact: (fact.id in used, whole(fact), fact.period_end or date.min, -ord(fact.tier)), default=None)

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
        """What code can say about a ratio. The agent's own sentence stands before it."""
        others = [other for other in self.data.ratios if other.code == ratio.code and other.case_name == "base" and other.variant != "main" and other.result == "ok"]
        why = next((note for note in ratio.notes if not _INTERNAL.search(note)), "")
        notes = [self._limits(ratio) or stop(why or ratio.formula)]
        if ratio.sector_level and ratio.sector_level != ratio.level:
            notes.append(f"Sector level: {LEVELS[ratio.sector_level]}.")
        if ratio.capped:
            notes.append("No professional benchmark, so capped at Warning.")
        notes += [f"{other.variant[0].upper()}{other.variant[1:]}: {self._result(other)}." for other in others[:2]]
        return " ".join(notes)

    def _as_at(self, ratio: Ratio) -> str:
        dated = re.sub(r"\d{4}-\d\d-\d\d", lambda found: short_date(date.fromisoformat(found[0])), ratio.period or "")
        return f"{dated[:1].upper()}{dated[1:]}"

    # -------------------------------------------------------------- charts
    def _charts(self) -> list[Chart]:
        """The main chart of the type, and the second one if the writer found it useful or if the main one can't be drawn (O15)."""
        wanted = list(self.format["charts"])
        if self.kind != "ordinary" and self.goal == "lender":
            wanted = list(report_formats()["bank_charts"])
        asked = any(sentence.cells.get("chart") for sentence in self.said("results_over_time"))
        made: list[Chart] = []
        for place, name in enumerate(wanted[:2]):
            if place and made and not asked:
                break
            if chart := getattr(self, f"_chart_{name}")():
                made.append(chart)
        return made

    def _source(self, fact_ids: Iterable[str]) -> str:
        numbers = list(dict.fromkeys(self.by_id[item].document_id for item in fact_ids if item in self.by_id))[:3]
        return "Source: " + "; ".join(self.data.source_labels.get(name, self.documents[name].title) for name in numbers) + "." if numbers else "Worked out by code from stored figures."

    def _chart_value_range(self) -> Chart | None:
        valuation = self.data.valuation
        methods = [method for method in valuation.methods if method.bear and method.base and method.bull] if valuation else []
        if not methods:
            return None
        ranges = []
        for method in methods:
            low, high = sorted((D(method.bear), D(method.bull)))
            ranges.append(Range(label=method.name, low=float(low), middle=float(D(method.base)), high=float(high)))
        price, money_ = D(valuation.price) if valuation.price else None, valuation.currency or ""
        said = ", and ".join(f"{method.name.lower()} gives {money_} {_each(method.bear)} to {_each(method.bull)}, with {_each(method.base)} in the middle" for method in methods)
        words = f"{said[:1].upper()}{said[1:]}. " + (f"Today’s price is {money_} {_each(price)}." if price is not None else "No share price was given, so there is no line for it.")
        when = f" at {day_words(date.fromisoformat(valuation.price_date))}" if valuation.price_date else ""
        return self._chart("value_range", "range", f"{money_} per share".strip(), places=2, ranges=ranges, line=float(price) if price is not None else None, line_label=f"Price{when}" if price is not None else "", source="Worked out by code from stored figures. An estimate, not a forecast.", words=words)

    def _chart(self, name: str, kind: str, unit: str, **rest: Any) -> Chart:
        return Chart(id=name.replace("_", "-"), kind=kind, title=report_formats()["charts"][name]["title"], unit=unit, **rest)

    def _over_years(self, name: str, *lines: str) -> Chart | None:
        found = self.history.charted(*lines) if self.history else []
        if not found:
            return None
        years = self.history.full_years()
        labels, size = [self.history.periods[index].label for index in years], self.history.size
        bars = [Bars(name=line.name, values=[None if line.values[index] is None else float(round(line.values[index] / size, 1)) for index in years]) for line in found]
        words = " ".join(f"{line.name} was {line.text(years[0], size)} in {labels[0]} and {line.text(years[-1], size)} in {labels[-1]}, in {self.history.unit}." for line in found if line.values[years[0]] is not None and line.values[years[-1]] is not None)
        return self._chart(name, "bars", self.history.unit, labels=labels, bars=bars, source=self._source(item for line in found for item in line.facts), words=words or "The table has every figure.")

    def _chart_results(self) -> Chart | None:
        return self._over_years("results", "Revenue", "Net profit")

    def _chart_operating_cash(self) -> Chart | None:
        return self._over_years("operating_cash", "Operating cash flow")

    def _chart_net_profit(self) -> Chart | None:
        return self._over_years("net_profit", "Net profit")

    def _chart_debt_by_year(self) -> Chart | None:
        due = {fact.period_end: fact for fact in self.data.facts if fact.item == "debt_due_by_year" and fact.value and fact.period_end and fact.tier != "D"}
        facts = [due[end] for end in sorted(due)]
        cash = self._newest(("cash_unrestricted",))
        if len(facts) < 2 or cash is None or len({fact.currency for fact in [*facts, cash]}) != 1:
            return None
        size, unit = (Decimal(10) ** 9, "billion") if max(map(fact_amount, [*facts, cash])) >= Decimal(10) ** 11 else (Decimal(10) ** 6, "million")
        value = lambda fact: float(round(fact_amount(fact) / size, 1))  # noqa: E731
        labels = [str(fact.period_end.year) for fact in facts]
        return self._chart("debt_by_year", "bars", f"{cash.currency} {unit}", labels=labels, bars=[Bars(name="Debt due", values=[value(fact) for fact in facts])], line=value(cash), line_label=f"Cash at {short_date(cash.period_end)}" if cash.period_end else "Cash",
                           source=self._source(fact.id for fact in [*facts, cash]), words=f"The largest amount is due in {max(facts, key=fact_amount).period_end.year}: {max(map(value, facts)):,} against cash of {value(cash):,}, in {cash.currency} {unit}.")

    def _chart_capital(self) -> Chart | None:
        ratio, rule = self._main("K1"), self.data.levels.get("K1")
        if ratio is None or rule is None or not rule.requirement:
            return None
        has, needs = (float(round(D(value) * 100, 1)) for value in (ratio.value, rule.requirement))
        return self._chart("capital", "bars", "% of risk-weighted assets", labels=["The bank", "Its requirement"], bars=[Bars(name="CET1 capital ratio", values=[has, needs])], source=self._source(ratio.input_fact_ids), words=f"The bank holds {has}%, and has to hold {needs}%.")

    def _chart_cash_months(self) -> Chart | None:
        ratio, rule = self._main("S1"), self.data.levels.get("S1")
        if ratio is None or rule is None or not rule.healthy:
            return None
        left, healthy = float(round(D(ratio.value), 1)), float(D(rule.healthy))
        return self._chart("cash_months", "bars", "months", labels=["Cash left now", "Healthy from"], bars=[Bars(name="Months", values=[left, healthy])], source=self._source(ratio.input_fact_ids), words=f"The cash lasts about {left:g} months at today’s spending. {healthy:g} or more is healthy.")

    # -------------------------------------------------------------- the cover
    def _metrics(self) -> list[Metric]:
        names = self.format["metrics"]
        if self.goal == "lender" and self.kind != "ordinary":
            names = _OWN_COVER[self.kind]
        elif self.goal == "lender" and not any(part["key"] == "request" for part in self.parts):
            names = self.format["metrics_without_loan"]
        made = [metric for name in names if (metric := getattr(self, f"_metric_{name}", lambda name=name: self._metric_ratio(name))())]
        return made[:4]

    def _metric_ratio(self, code: str) -> Metric | None:
        ratio = self._main(code)
        return Metric(label=f"{ratio.name}{', estimate' if ratio.estimate else ''}", value=self._result(ratio), note=self._limits(ratio)) if ratio else None

    def _price(self) -> tuple[str, str | None, str, date | None]:
        """(text, currency, source, day) of the share price."""
        intake = self.case.intake
        if intake.share_price:
            origin = price_origin(intake.share_price_source)
            source = f"{origin[:1].upper()}{origin[1:]}{'' if intake.share_price_source in AUTOMATIC else '. Not checked by our AI agent'}"
            return f"{intake.share_price_currency or ''} {intake.share_price}".strip(), intake.share_price_currency, e(source), intake.share_price_date
        fact = next((fact for fact in sorted(self.data.facts, key=lambda fact: -(fact.period_end.toordinal() if fact.period_end else 0)) if fact.item == "share_price" and fact.value and fact.tier != "D"), None)
        return (f"{fact.currency or ''} {fact.value}".strip(), fact.currency, self.cite.facts([fact.id]).strip(), fact.period_end) if fact else ("", None, "", None)

    def _metric_price(self) -> Metric | None:
        text, _, _, day = self._price()
        return Metric(label="Current price", value=text, note=long_date(day) if day else "Its date wasn’t given") if text else None

    def _metric_value(self) -> Metric | None:
        valuation = self.data.valuation
        if not valuation or not valuation.value:
            return None
        gap = D(valuation.above_price) if valuation.above_price else None
        return Metric(label="Estimated value", value=f"{valuation.currency or ''} {_each(valuation.value)}".strip(), note=f"{abs(gap) * 100:.0f}% {'above' if gap > 0 else 'below'} the price" if gap is not None and abs(gap) >= Decimal("0.005") else "About the same as the price" if gap is not None else "")

    def _metric_expected_return(self) -> Metric | None:
        valuation = self.data.valuation
        if not valuation or not valuation.expected_return:
            return None
        return Metric(label="Expected return", value=f"{_percent(valuation.expected_return)} a year", note=f"Required: {_percent(valuation.required_return)} a year" if valuation.required_return else "")

    def _metric_market_value(self) -> Metric | None:
        return Metric(label="Market value", value=self.data.market_value, note="Price × shares in the newest report") if self.data.market_value else None

    def _metric_amount(self) -> Metric | None:
        intake = self.case.intake
        if not intake.amount:
            return None
        terms = [f"{intake.tenor_months} months" if intake.tenor_months else "", f"{_percent(intake.interest_rate, '0.01')} a year" if intake.interest_rate else ""]
        return Metric(label="Amount asked for", value=money(D(intake.amount), intake.currency), note=", ".join(filter(None, terms)))

    def _metric_round_amount(self) -> Metric | None:
        fact, intake = self._newest(("new_investment",)), self.case.intake
        value = money(D(intake.proposed_amount), intake.currency) if intake.proposed_amount else money(fact_amount(fact), fact.currency) if fact else None
        return Metric(label="Amount raised", value=value, note=(intake.round_stage or "").replace("_", " ").capitalize()) if value else None

    def _metric_company_value(self) -> Metric | None:
        fact, intake = self._newest(("pre_money_valuation",)), self.case.intake
        value = money(D(intake.pre_money_valuation), intake.currency) if intake.pre_money_valuation else money(fact_amount(fact), fact.currency) if fact else None
        return Metric(label="Company value", value=value, note="Before the money") if value else None

    def _metric_revenue_growth(self) -> Metric | None:
        line = next((line for line in self.history.lines if line.name == "Revenue"), None) if self.history else None
        years = self.history.full_years() if line else []
        if len(years) < 2 or not (change := line.change(years[-2], years[-1])).endswith("%"):
            return None
        return Metric(label="Revenue growth", value=change, note=f"{self.history.periods[years[-1]].label} against {self.history.periods[years[-2]].label}")

    # -------------------------------------------------------------- our view
    def _lean(self, points: list[str]) -> int:
        """Above zero if the ratios that these reasons name are healthy, below zero if they are High."""
        said = _exact(" ".join(points))
        levels = [ratio.level for ratio in self.data.ratios if ratio.case_name == "base" and ratio.result == "ok" and ratio.display.split()[0].rstrip("%") in said]
        return levels.count("healthy") - levels.count("high")

    def _sides(self) -> tuple[list[str], str, list[str]]:
        """The agent's two lists of reasons, the ones behind the decision first: (these, the title of the others, the others).

        In live runs "for" meant "for lending" in one report and "for selling" in another. So the ratios say which list is the good one. Without them, both stand in one list.
        """
        if self.decision is None:
            return [], "", []
        one, two = self.decision.reasons_for, self.decision.reasons_against
        difference = self._lean(one) - self._lean(two)
        if not difference:
            return [*one, *two], "", []
        good, bad = (one, two) if difference > 0 else (two, one)
        other = "What holds it back" if self.goal == "lender" else "What holds us back" if self.goal == "equity" else "Main concerns"
        return (good, other, bad) if self.good else (bad, "What is attractive" if self.goal == "equity" else "What is good", good)

    def view(self) -> tuple[View, str]:
        """(our view, the reason in one line)"""
        verdict, decision = self.verdict, self.decision
        name, _, scope = self._decision()
        by_part = lambda part: [item for item in self.summary if item.cells.get("Part") == part]  # noqa: E731
        reasons, other, against = [self.words(item) for item in by_part("Reason")], "", []
        if not reasons:
            first, other, second = self._sides()
            reasons, against = [self._reason(text) for text in first], [self._reason(text) for text in second]
        if not reasons:
            reasons = [self.words(item) for item in self.summary] or [plain(text) for text in verdict.rule_reasons]
        risk = [*by_part("Main risk"), *([] if self.old else self.said("risks_and_changes"))]
        change = [self.words(item) for item in by_part("What would change it")]
        change = change or [plain(text) for text in (decision.would_change_verdict if decision else [])][:3]  # Each point once. The writer's sentence already holds them (Y12)
        more = "Information is missing, so this can change once it arrives" if verdict.missing_information else verdict.rule_used
        line = one_line(next((item.text for item in by_part("One line")), ""), self.goal, verdict.rule_reasons if verdict.missing_information else [])
        facts = []
        for label, names in _FIGURES[self.kind]:
            fact = self._newest(names)
            if fact is None or fact.unit != "currency":
                continue
            end, start = fact.period_end, fact.period_start
            year = bool(end and start and (end - start).days > 350)
            when = "" if not end else f", {end.year}" if year and end.month == 12 else f", year to {short_date(end)}" if year else f", {short_date(start)} to {short_date(end)}" if start else f", {short_date(end)}"
            facts.append((label + when, money(fact_amount(fact), fact.currency)))
        conditions = [plain(text) for text in verdict.conditions if is_condition(text)] if verdict.verdict.endswith("with_conditions") else []
        return View(verdict=f"{stop(name)} {stop(line or scope or more)}", without=self.data.started_without, reasons_title="Three reasons" if len(reasons) == 3 else "Reasons", reasons=reasons, against_title=other, against=against, main_risk=self.words(risk[0]) if risk else "", conditions=conditions, would_change=change,
                    confidence=verdict.confidence.capitalize(), confidence_reason=verdict.confidence_reason, settled=verdict.settled_because, rule=" ".join(stop(item) for item in dict.fromkeys([verdict.rule_used, *verdict.rule_reasons])), key_facts=facts[:5]), line or " ".join(stop(reason) for reason in (verdict.rule_reasons or [verdict.rule_used])[:2])  # Never the next step: "Send with conditions" under "Lend with conditions" reads like a typing mistake

    def _decision(self) -> tuple[str, str, str]:
        name, _, scope = self.verdict.headline.rstrip(")").partition(" (")
        label = f"{config()['labels']['model_result']}: "
        return name.removeprefix(label).removeprefix("Model result: "), label, scope[:1].upper() + scope[1:]

    # -------------------------------------------------------------- the sections of a type
    def _agent_rows(self, part: dict[str, Any]) -> tuple[list[Sentence], list[Sentence]]:
        """(the rows that the agent wrote, its other sentences)"""
        said = [item for item in self.said(part["key"]) if not item.cells.get("chart")]
        rows = [item for item in said if item.cells or (part.get("table") == "checks" and len(item.ratio_ids) == 1 and item.ratio_ids[0] in self.ratios)]
        rest, last = [], None
        for item in said:
            if item in rows:
                last = item
            elif last is not None and not item.fact_ids and _GOES_ON.match(item.text) and last.id not in self.goes_on:
                self.goes_on[last.id] = item  # "So the profit was backed by cash" belongs beside its row. Alone, nobody knows which profit
            else:
                rest.append(item)
                last = None
        return rows, rest

    def _coming(self, text: str) -> tuple[int, int]:
        """Coming events first, the next one at the top. Then those without a date, and then what has happened, the newest first."""
        found = re.search(r"(20\d\d)", text)
        if not found:
            return 1, 0
        month = next((number for number, name in enumerate(_MONTH_NAMES, 1) if re.search(rf"\b{name}", text, re.I)), None)
        day = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b(?!\d)", text.replace(found[1], " "))
        iso = re.search(r"20\d\d-(\d\d)(?:-(\d\d))?", text)
        month, number = (int(iso[1]), int(iso[2] or 28)) if iso else (month or 12, int(day[1]) if day and month else 28)
        when = int(found[1]) * 372 + month * 31 + min(number, 31)
        today = self.case.as_of_date.year * 372 + self.case.as_of_date.month * 31 + self.case.as_of_date.day
        return (0, when) if when >= today else (2, -when)

    def _row_table(self, part: dict[str, Any], rows: list[Sentence]) -> Item:
        cells = [[self.words(item) if name == part["words"] else e(item.cells.get(name) or "–") for name in part["columns"]] for item in rows]
        wide = 46 if len(part["columns"]) > 3 else 40 if len(part["columns"]) == 3 else 70
        rest = (100 - wide) // max(len(part["columns"]) - 1, 1)
        return _table("", [(name, wide if name == part["words"] else rest) for name in part["columns"]], cells)

    def part(self, part: dict[str, Any], first_text: bool) -> Part:
        """One section: what the agent says, then what code shows. A section without any data keeps its title and says why it is empty."""
        rows, said = self._agent_rows(part)
        if part["key"] == "price_events":
            rows = sorted(rows, key=lambda row: self._coming(row.cells.get("Date", "")))
        if self.old:
            said = self.said("company_snapshot") if first_text else self.said("analysis") if part.get("main") else said
        items = self._paragraphs(said)
        made = getattr(self, f"_table_{part['table']}")(part, rows) if part.get("table") else []
        if rows and part.get("columns") and part.get("table") not in ("checks", "conditions", "peers"):
            made = [self._row_table(part, rows), *made]
        for name, home in (("value-range", "valuation"), ("results", "results_over_time"), ("operating-cash", "results_over_time"), ("net-profit", "results_over_time"), ("debt-by-year", "repayment"), ("capital", "repayment"), ("cash-months", "numbers")):
            if home == part["key"] and any(chart.id == name for chart in self.charts):
                made = [Item(kind="chart", chart=name), *made]
        if first_text and self.case.assumptions and self.old:
            made.append(Item(kind="h3", text="Assumptions"))
            made.append(Item(kind="ul", items=list(map(plain, self.case.assumptions))))
        if not items and not made:
            items = [_p("Not found. The sources that we could read say nothing about this. “What we couldn’t confirm” names what would settle it.")]
        return Part(key=part["key"], title=part["title"], items=[*items, *made])

    def _table_key_facts(self, part, rows) -> list[Item]:
        text, _, source, day = self._price()
        company = self.case.company
        dividend = self._newest(("dividend_per_share",))
        holders = [fact for fact in self.data.facts if _HOLDER.search(fact.item) and fact.question_id in ("COM-1", "EQ-5") and fact.tier != "D" and not re.search(r"pledge", fact.item) and (fact.unit == "percent" or fact.text_value)]
        holders = list({fact.item: fact for fact in holders}.values())[:3]
        owned = "<br>".join(f"{e(stop(fact.text_value) if fact.text_value else f'{fact.item.replace(chr(95), chr(32)).capitalize()}: {self._amount(fact)}')}{self.cite.facts([fact.id])}" for fact in holders)  # Never cut: a share or a name can stand at the end (Y13)
        made = [["Stock code", e(company.stock_code or NOT_FOUND)], ["Price", f"{e(text)}{f' at {long_date(day)}' if day else ''}. {source}" if text else "Not found. No share price was given"], ["Market value", e(self.data.market_value or NOT_FOUND)],
                ["Main shareholders", owned or NOT_FOUND], ["Dividend", f"{e(self._amount(dividend))} a share{f', {self._when(dividend)}' if dividend.period_end else ''}{self.cite.facts([dividend.id])}" if dividend else NOT_FOUND]]
        return [_table("", [("Item", 24), ("Detail", 76)], made)]

    def _table_segments(self, part, rows) -> list[Item]:
        """Each segment's revenue, its share and its change (O6). Code read the rows and checked that they add up to the whole."""
        if self.kind != "ordinary":
            return []
        found: dict[str, dict[date, FactView]] = {}
        for fact in self.data.facts:
            whole_year = fact.period_start and fact.period_end and 350 <= (fact.period_end - fact.period_start).days <= 380
            if fact.item == "segment_revenue" and fact.value and fact.text_value and len(fact.text_value) <= 80 and whole_year and fact.tier in ("A", "B", "C") and same_company(fact.company, self.case.company.legal_name):
                if not any(fact.period_end in held and fact_amount(held[fact.period_end]) == fact_amount(fact) for name, held in found.items() if name != fact.text_value.strip()):  # "VAS" and "Value-added Services" are one
                    found.setdefault(fact.text_value.strip(), {}).setdefault(fact.period_end, fact)
        ends = sorted({end for held in found.values() for end in held}, reverse=True)[:2]
        now = ends[0] if ends else None
        shown = [(name, held) for name, held in found.items() if now in held]
        whole = sum((fact_amount(held[now]) for _, held in shown), Decimal(0))
        if len(shown) < 2 or whole <= 0:
            return [_p("Not found: revenue by segment. The reports that we could read don’t print it in a table that adds up to the whole.")]
        size, unit = (Decimal(10) ** 9, "billion") if whole >= Decimal(10) ** 11 else (Decimal(10) ** 6, "million")
        before = ends[1] if len(ends) > 1 and 350 <= (ends[0] - ends[1]).days <= 380 else None
        change = lambda held: f"{(fact_amount(held[now]) / fact_amount(held[before]) - 1) * 100:+.0f}%".replace("-", "−") if before in held and fact_amount(held[before]) > 0 else NOT_FOUND  # noqa: E731
        cells = [[e(name), f"{fact_amount(held[now]) / size:,.1f}", f"{fact_amount(held[now]) / whole * 100:.0f}%", change(held)] for name, held in sorted(shown, key=lambda entry: -fact_amount(entry[1][now]))]
        return [_table(f"Revenue by segment, year to {long_date(now)}", [(f"{shown[0][1][now].currency} {unit}", 40), ("Revenue", 20), ("Share", 20), ("Change in a year", 20)], cells), _note(f"Sources:{self.cite.facts(held[now].id for _, held in shown)}.")]

    def _amount(self, fact: "FactView") -> str:
        value = fact_amount(fact)
        if fact.unit == "percent":
            return f"{(value * 100).normalize():f}%"
        return money(value, fact.currency) if fact.unit == "currency" and abs(value) >= 10**4 else f"{fact.currency or ''} {fact.value}".strip()

    def _when(self, fact: "FactView") -> str:
        if fact.period_end is None:
            return ""
        if fact.period_start is None:
            return f"{short_date(fact.period_end)}"
        return f"year to {short_date(fact.period_end)}" if (fact.period_end - fact.period_start).days > 350 else f"{short_date(fact.period_start)} to {short_date(fact.period_end)}"

    def _results(self, found: Results, caption: str, change: tuple[int, int] | None, words: str) -> Item:
        columns = [(found.unit, 30), *((period.label, 0) for period in found.periods), *([(words, 0)] if change else [])]
        each = 70 // (len(columns) - 1)
        rows = [[e(line.name), *(line.text(index, found.size) for index in range(len(found.periods))), *([line.change(*change)] if change else [])] for line in found.lines]
        return _table(caption, [(name, width or each) for name, width in columns], rows)

    def _cited(self, found: Results, more: str = "") -> Item:
        return _note(f"Sources:{self.cite.facts((item for line in found.lines for item in line.facts), pages=False) or ' none'}. A percentage has no currency. {more}".strip())

    def _table_latest(self, part, rows) -> list[Item]:
        if self.latest is None:
            return [_p("Not found. No results after the last full year are stored, so the newest figures are those of the full year below.")]
        made = []
        for found in [self.latest, *([self.fuller] if self.fuller else [])]:  # A quarter often has few figures, and the half-year before it has the rest
            two = len(found.periods) == 2
            made += [self._results(found, f"{found.periods[-1].label}, not audited unless the source says so", (0, 1) if two else None, "Change in a year"), self._cited(found, "" if two else "The same months of the year before weren’t found.")]
        return made

    def _table_over_time(self, part, rows) -> list[Item]:
        if self.history is None:
            return [_p("Not found. No results of a full year are stored.")]
        years = self.history.full_years()
        half = "The last column is part of a year. Don’t compare it with a full year." if len(years) < len(self.history.periods) else ""
        if len(years) < 3:
            half = f"{half} Only {len(years)} full year{'s are' if len(years) > 1 else ' is'} stored: a report prints two, and the sources that we could read don’t show an earlier one.".strip()
        return [self._results(self.history, "Full years" + (" and the newest part of a year" if half else ""), (years[-2], years[-1]) if len(years) > 1 else None, f"Change, {self.history.periods[years[-1]].label}" if years else ""), self._cited(self.history, half)]

    def _table_checks(self, part, rows) -> list[Item]:
        """Every ratio that sets a level: High first, then Warning, then Healthy. The agent's sentence explains one, and code says where the limits are."""
        base = [ratio for ratio in self.data.ratios if ratio.case_name == "base" and ratio.variant == "main"]
        rank = {"high": 0, "warning": 1, "healthy": 2, None: 3}
        shown = sorted((ratio for ratio in base if ratio.sets_level and ratio.result != "not_found"), key=lambda ratio: rank[ratio.level])
        said: dict[str, list[Sentence]] = {}
        for item in rows:  # Two sentences about one ratio both stand in its row
            said.setdefault(item.ratio_ids[0], []).append(item)
        made: list[Item] = []
        if shown:
            cells = [[f"{e(ratio.name)}{', estimate' if ratio.estimate else ''}<br>{e(self._as_at(ratio))}".removesuffix("<br>"), f"<b>{e(self._result(ratio))}</b>", LEVELS[ratio.level] if ratio.level else "–", " ".join(filter(None, [" ".join(map(self.words, said.get(ratio.id, []))), e(self._meaning(ratio))]))] for ratio in shown]
            made += [_table("The ratios that matter", [("Check", 26), ("Result", 15), ("Level", 13), ("What it means", 46)], cells), _note(f"{e(stop(self.verdict.review_status))} The appendix shows how each one is worked out.")]
        lost, used = self._main("INTANGIBLES_IMPAIRED"), self._main("EBITDA")
        beside = {ratio.code: self._result(ratio) for ratio in self.data.ratios if ratio.case_name == "base" and ratio.variant == INTANGIBLES_ADDED_BACK and ratio.result == "ok"}
        if lost and used and "EBITDA" in beside:  # The usual EBITDA decides. The adjusted one is for the reader
            more = " and ".join(f"{name} {e(beside[code])}" for code, name in (("L16", "interest-only cover"), ("L4", "gross leverage")) if code in beside)
            made.append(_p(f"<b>Impairment of intangibles: {e(self._result(lost))}.</b> It used no cash, but it stays a cost in our EBITDA of {e(self._result(used))}, because it can come back every year. With it added back, EBITDA would be {e(beside['EBITDA'])}{f', {more}' if more else ''}. This is only shown and sets no level."))
        if missing := list({ratio.code: ratio for ratio in base if ratio.result == "not_found"}.values()):
            needs = lacking(self.goal, self.kind, self.case.company.legal_name, [fact for fact in self.data.facts if fact.tier != "D"])
            named = [f"{ratio.name} (needs {' and '.join(words_for(*pair) for pair in needs[ratio.code])})" for ratio in missing if ratio.code in needs]
            have, inputs = {fact.item for fact in self.data.facts if fact.value is not None}, config()["ratio_inputs"]
            named += [f"{ratio.name} (needs {' and '.join(words_for(item, None) for item in gone)})" for ratio in missing if ratio.code not in needs and (gone := [item for item in inputs.get(ratio.code, []) if item not in have])]
            rest = [ratio.name for ratio in missing if not any(text.startswith(f"{ratio.name} (") for text in named)]
            made += [_p(f"Not found: {e('; '.join(named))}.")] if named else []
            made += [_p(f"Not found: {e(', '.join(rest))}. A figure that they need isn’t in the sources.")] if rest else []
        made += [_p(re.sub(r"\d{4}-\d\d-\d\d", lambda found: short_date(date.fromisoformat(found[0])), plain(text))) for text in self.data.left_out]
        return made

    def _table_cases(self, part, rows) -> list[Item]:
        found = {(ratio.code, ratio.case_name): ratio for ratio in self.data.ratios if ratio.variant == "main" and ratio.result != "not_found"}
        codes = [code for code in ("L16", "L17") if (code, "downside") in found]
        if not codes:
            return [] if self.said("worse_cases") else [_p("Not found. The worse cases need EBITDA, tax, spending and interest, and one of them is missing." if self.kind == "ordinary" else "Not used. A bank or an insurer isn’t tested with these cases: its own ratios above decide.")]
        rules, points = config()["stress"], lambda value: _round(Decimal(value) * 100)  # noqa: E731
        cells = []
        for name in ("base", "downside", "severe"):
            rule = rules[name]
            told = "The figures as they are" if name == "base" else f"EBITDA {points(rule['ebitda_change'])}%, interest rate +{points(rule['rate_points'])} point{'s' if rule['rate_points'] > Decimal('0.01') else ''}{', the largest customer leaves' if rule['lose_largest_customer'] else ''}".replace("-", "−")
            ratio = found.get(("L16", name))
            lacks = next((note.split(": ", 1)[1] for note in ratio.notes if note.startswith("Shortfall after interest: ")), None) if ratio else None
            cells.append([name.capitalize(), told, *(e(found[code, name].display) if (code, name) in found else "–" for code in codes), money(D(lacks), self._currency(ratio)) if lacks else "None" if ratio and ratio.value and D(ratio.value) >= 1 else "–"])
            beside = next((other for other in self.data.ratios if (other.code, other.case_name, other.variant) == ("L16", name, LOSS_ADDED_BACK) and other.result == "ok"), None)
            if beside:  # The same case without a loss that used no cash. It sets no level
                cells.append([name.capitalize(), f"The same, {LOSS_ADDED_BACK}", *(e(beside.display) if code == "L16" else "–" for code in codes), "None" if beside.value and D(beside.value) >= 1 else "–"])
        return [_table("Three cases", [("Case", 13), ("Assumption", 35), *((found[code, "downside"].name, 32 // len(codes)) for code in codes), ("Shortfall after interest", 20)], cells)]

    def _table_claims(self, part, rows) -> list[Item]:
        if not self.data.claims:
            return [_p("Not found. No statement of the applicant that can be tested is stored." if self.goal == "lender" else "Not found. No claim that can be tested is stored.")]
        rank = {"contradicted": 0, "unproven": 1, "untested": 2, "proven": 3}
        ordered = sorted(self.data.claims, key=lambda claim: (rank[claim.label], not claim.key))
        cells = [[e(claim.text), CLAIMS[claim.label], e(claim.reason or "–") + self.cite.facts(claim.evidence_fact_ids)] for claim in ordered]
        return [_p("A claim is proven only with a signed document or an independent source."), _table("", [("Application" if self.goal == "lender" else "Claim", 36), ("Result", 17), ("Evidence" if self.goal == "lender" else "What we found", 47)], cells)]

    def _table_request(self, part, rows) -> list[Item]:
        intake = self.case.intake
        blank = "Left blank on the form" if any(document.document_type == "loan_application" for document in self.data.sources) else NOT_FOUND
        made = [("Amount", money(D(intake.amount), intake.currency) if intake.amount else None), ("Purpose", intake.purpose), ("Period", f"{intake.tenor_months} months" if intake.tenor_months else None), ("Interest rate", f"{_percent(intake.interest_rate, '0.01')} a year" if intake.interest_rate else None),
                ("Repaid from", intake.repayment_source), ("Security offered", intake.collateral), ("Guarantor", intake.guarantor)]
        return [_table("", [("Item", 28), ("What was asked for", 72)], [[name, e(value) if value else blank] for name, value in made]), _note("As the applicant gave it. Nobody has checked it.")]

    def _table_offer(self, part, rows) -> list[Item]:
        intake, raised, value = self.case.intake, self._metric_round_amount(), self._metric_company_value()
        return [_table("", [("Item", 28), ("Detail", 72)], [["Stage", e((intake.round_stage or NOT_FOUND).replace("_", " ").capitalize())], ["Amount raised", e(raised.value) if raised else NOT_FOUND], ["Company value before the money", e(value.value) if value else NOT_FOUND],
                                                           ["New option pool", _percent(intake.new_option_pool) if intake.new_option_pool else NOT_FOUND]])]

    def _table_peers(self, part, rows) -> list[Item]:
        peers: dict[str, dict[str, FactView]] = {}
        known: dict[str, dict[str, Fig]] = {}
        for fact in self.data.facts:
            if fact.item in ("peer_pe", "peer_ev_ebitda", "peer_price_to_book") and fact.value:
                name = peer_name(known, fact.company, fact.item, fact_amount(fact))
                known.setdefault(name, {}).setdefault(fact.item, Fig(fact_amount(fact)))
                peers.setdefault(name, {}).setdefault(fact.item, fact)
        names = [("peer_pe", "P/E"), *([("peer_ev_ebitda", "EV / EBITDA")] if self.kind == "ordinary" else []), *([("peer_price_to_book", "Price / book")] if self.kind != "ordinary" or any("peer_price_to_book" in held for held in peers.values()) else [])]
        if not peers:
            return [_p(f"Not found. No usable figures of similar companies are stored, and the rule needs at least {config()['equity']['minimum_peers']}. So they don’t count in the valuation.")]
        why = {item.cells.get("Company", ""): item for item in rows}
        told_by = {fact.company: fact for fact in self.data.facts if fact.item in ("peer_business", "peer_reason") and fact.text_value}

        def reason(company: str) -> str:
            """Why this company is a fair comparison (A4.4). A dash isn't a reason."""
            if said := next((self.words(item) for name, item in why.items() if name and same_company(name, company)), None):
                return said
            fact = next((fact for name, fact in told_by.items() if same_company(name, company)), None)
            return f"{e(stop(fact.text_value))}{self.cite.facts([fact.id])}" if fact else NO_REASON
        times = lambda fact: f"{D(fact.value).quantize(Decimal('0.1'))}x{', forecast' if forward_multiple(fact.text_value, fact.quote, value=fact.value) else ''}" if fact else NOT_FOUND  # noqa: E731
        cells = [[e(company), reason(company), *(times(held.get(item)) + (self.cite.facts([held[item].id]) if item in held else "") for item, _ in names)] for company, held in peers.items()]
        used = {"peer_pe": self._main("PE"), "peer_ev_ebitda": self._main("EV_EBITDA")}
        told = {item: re.search(r"Median of (\d+) peers: ([\d.]+x)", " ".join(ratio.notes)) for item, ratio in used.items() if ratio}  # What the valuation used: peers with a loss or a collapsed profit are left out (A4.4)
        middle = lambda item: [D(held[item].value) for held in peers.values() if item in held]  # noqa: E731
        cells.append(["<b>Median</b>", "", *(f"<b>{told[item][2]}</b> ({told[item][1]} used)" if told.get(item) else f"<b>{median(middle(item)).quantize(Decimal('0.1'))}x</b>" if middle(item) else NOT_FOUND for item, _ in names)])
        general = [item for item in rows if item.cells.get("Company") == "All"]
        note = f"The rule needs at least {config()['equity']['minimum_peers']} companies with the same ratio. A reason without a source is our own judgement."
        return [*self._paragraphs(general), _table("Similar companies", [("Company", 24), ("Why it is similar", 76 - 17 * len(names)), *((name, 17) for _, name in names)], cells), _note(note)]

    def _table_valuation(self, part, rows) -> list[Item]:
        valuation = self.data.valuation
        if not valuation or not valuation.methods:
            lacking = f" {e('. '.join(text.rstrip('.') for text in valuation.missing))}." if valuation and valuation.missing else ""
            return [_p(f"Not found. The shares couldn’t be valued, so there is no estimated value, return or target price, and no chart.{lacking}"), *self._unchecked_value()]
        rule, money_ = config()["equity"]["dcf"], e(valuation.currency or "")
        step = _round(rule["bear_bull_points"] * 100)
        cells, growth = [], {"bear": f"First-year growth {step} points lower", "base": "Growth as in our rule", "bull": f"First-year growth {step} points higher"}
        quarter = {"bear": "Lower quarter of the peers", "base": "Middle of the peers", "bull": "Upper quarter of the peers"}
        yearly = {table.method: {row.case: row for row in table.rows} for table in valuation.yearly}
        for method in valuation.methods:
            dcf = method.name == "Discounted cash flow"
            for name, word in (("bear", "Bear"), ("base", "Base"), ("bull", "Bull")):
                if not (value := getattr(method, name)):
                    continue
                row = yearly.get(method.name, {}).get(name)
                cells.append([f"{word}, {e(method.name.lower())}" if len(valuation.methods) > 1 else word, growth[name] if dcf else quarter[name] if method.name.startswith("Peer") else "–", f"{_round(rule['weights'][name] * 100)}%" if dcf else "–", f"{money_} {_each(value)}",
                              _percent(row.yearly_return) if row else "–", *([_each(amount) for amount in row.years] if row else ["–"] * 3)])
            if dcf:
                cells.append(["<b>Weighted</b>", "", "", f"<b>{money_} {_each(method.value)}</b>", f"<b>{_percent(valuation.expected_return)}</b>" if valuation.expected_return and valuation.leading_method == method.name else "–", "", "", ""])
        made = [_table("What one share could be worth", [("Case", 17), ("Assumption", 21), ("Weight", 9), ("Value today", 14), ("Yearly return", 11), ("After 1 year", 9), ("After 2 years", 9), ("After 3 years", 10)], cells),
                _note("An illustration based on our assumptions, not a forecast. The return is an average for each year over three years, after trading costs.")]
        if (dcf := valuation.dcf) and valuation.price:
            required = D(valuation.required_return or config()["equity"]["minimum_rate"])
            back = lambda value: _percent(yearly_return(D(value), D(valuation.price), required)) if D(value) > 0 else "–"  # noqa: E731
            change = [(f"Discount rate {_percent(dcf.lower_rate, '1') if dcf.lower_rate else ''}", dcf.value_at_lower_rate), (f"Discount rate {_percent(dcf.discount_rate, '1')} (used)", next((method.base for method in valuation.methods if method.name == "Discounted cash flow"), None)),
                      (f"Discount rate {_percent(dcf.higher_rate, '1')}", dcf.value_at_higher_rate), ("No growth in the first year", dcf.value_without_growth), ("With stakes in other companies", dcf.value_with_other_stakes), ("With pay in shares as a cost", dcf.value_after_share_pay)]
            made.append(_table("What happens if the main assumptions change", [("Change", 50), ("Value", 25), ("Yearly return", 25)], [[e(name), f"{money_} {_each(value)}", back(value)] for name, value in change if value]))
            if dcf.growth_the_price_needs:
                made.append(_p(f"<b>What the price expects.</b> Today’s price needs sales to change by about {_percent(dcf.growth_the_price_needs)} in the first year. Last year they changed by {_percent(dcf.last_growth)}."))
        made += [_p(f"<b>{'Nothing is left for the shares' if text.startswith('The debt is larger') else 'Why two figures differ'}.</b> {plain(text)}") for text in valuation.explained]
        made += self._unchecked_value()
        made += [_p(f"<b>12-month target.</b> {text}") for text in [self._target()] if text]
        if valuation.second_look:
            made.append(_p(f"<b>A second look.</b> {plain(valuation.second_look)}"))
        return made

    def _unchecked_value(self) -> list[Item]:
        """The 8% floor stands in for a missing cost of equity, and it can make a share look too cheap."""
        valuation = self.data.valuation
        if not valuation or not (shown := valuation.unchecked):
            return []
        money_, used = e(valuation.currency or ""), next((method.value for method in valuation.methods if method.name == shown.method), None)
        return [_p(f"<b>At an unchecked rate.</b> No checked source gives the cost of equity{f', so our minimum of {_percent(valuation.required_return)} is used' if used and valuation.required_return else ''}. Web pages that nobody has checked give {_percent(shown.cost_of_equity)}. "
                   f"At that rate, one share would be worth {money_} {_each(shown.value)}{f' instead of {money_} {_each(used)}' if used else ''}. This is only shown. It never counts in the decision.")]

    def _target(self) -> str:
        target = self.data.valuation.target if self.data.valuation else None
        if target is None:
            return ""
        money_ = e(target.currency or "")
        note = f" {plain(target.note)}" if target.note else ""
        if target.kind == "none":
            return f"None. {plain(target.reason or 'The shares couldn’t be valued')}"
        if target.kind == "range":
            return f"{money_} {_each(target.low)} to {_each(target.high)}. {plain(target.reason or '')}{note}".strip()
        return f"{money_} {_each(target.price)}, from {e((target.method or 'the leading method').lower())}.{note}"

    def _table_conditions(self, part, rows) -> list[Item]:
        """Each condition of the rules stands here word for word, also if the agent left it out."""
        every = self.verdict.conditions if self.verdict.verdict.endswith("with_conditions") else []
        given, remarks = [text for text in every if is_condition(text)], [text for text in every if not is_condition(text)]
        cells = [[self.words(item) if name == part["words"] else e(item.cells.get(name) or "–") for name in part["columns"]] for item in rows]
        told = " ".join(re.sub(r"\W+", " ", item.text.casefold()) for item in rows)
        known = lambda text: len((words := set(re.sub(r"\W+", " ", text.casefold()).split())) & set(told.split())) >= 0.7 * max(len(words), 1)  # noqa: E731
        for text in given:
            if not known(text):
                cells.insert(0, [plain(text) if name == part["words"] else when_due(text) if name == "When" else "The decision rules ask for it" if name == "Why" else how_to_check(text)[name == "Who"] for name in part["columns"]])
        bad = self.verdict.verdict in ("no_lend", "no_lend_for_now", "dont_invest", "dont_invest_for_now")
        intro = [_p("No conditions are offered now, because of the result. These are only what would be needed for a new application." if cells else "No conditions are offered now, because of the result.")] if bad else [] if cells else [_p("The decision has no conditions.")]
        wide = 46
        rest = (100 - wide) // (len(part["columns"]) - 1)
        table = [_table("", [(name, wide if name == part["words"] else rest) for name in part["columns"]], cells), _note("Conditions that no rule sets are our own judgement.")] if cells else []
        table += [_note(f"Also: {plain(text)}") for text in remarks]
        return [*intro, *table]

    # -------------------------------------------------------------- the parts that every report has
    def conflicts(self) -> list[Item]:
        claims, rank, rows = {claim.id: claim for claim in self.data.claims}, ["critical", "high", "medium", "low", None], []
        for conflict in sorted(self.data.conflicts, key=lambda conflict: rank.index(conflict.severity)):
            passages = [f"“{e(short(self.by_id[item].quote, 220))}”{self.cite.facts([item])}" for item in conflict.fact_ids if item in self.by_id] + [f"“{e(short(claims[item].quote, 220))}” (claim)" for item in conflict.claim_ids if item in claims]
            settled = "Already explained. " if conflict.state == "explained" else ""
            rows.append([passages[0] if passages else "–", "<br>".join(passages[1:]) or "–", plain(conflict.likely_explanation), f"{settled}{plain(conflict.settling_action)}"])
        said = self._paragraphs(self.said("contradictions"))
        if not rows:
            return [_p("No two sources in this case contradict each other.")]  # An agent's sentence about an empty table helps nobody
        return [*said, _table("", [("Figure or signal A", 27), ("Figure or signal B", 27), ("Likely reason", 24), ("What settles it", 22)], rows)]

    def risks(self) -> list[Item]:
        part = {"key": "risks_and_changes", **report_formats()["shared"]["risks_and_changes"]}
        rows, said = self._agent_rows(part)
        items = [Item(kind="ul", items=list(map(self.words, said)))] if said else []
        return [*([self._row_table(part, rows), _note(JUDGED)] if rows else []), *items] or [_p("Not found. No risk that a source supports is stored.")]

    def actions(self) -> list[Item]:
        section = self.section.get("actions")
        rows = [[e(action.what), e(action.why), e(action.owner), e(action.when)] for action in section.actions] if section else []
        return [*self._paragraphs(self.said("actions")), *([_table("", [("What", 38), ("Why", 30), ("Who", 16), ("When", 16)], rows)] if rows else [])] or [_p("Nothing is left to do.")]

    def unconfirmed(self) -> list[Item]:
        """What matters to the decision first. The rest is counted, and stands in the appendix."""
        most = report_formats()["shared"]["unconfirmed"]["most"]
        critical = {question.id for question in self.data.coverage if question.critical}
        gaps = list({gap.item.casefold(): gap for gap in self.data.gaps}.values())
        gaps.sort(key=lambda gap: 2 if gap.reason == "error" and gap.item.startswith(("A page of", "An answer of", "fetch_page")) else gap.question_id not in critical and gap.reason != "error")  # One page that didn't open matters least
        rows = [[plain(gap.item).rstrip("."), _WHY[gap.reason], plain(gap.request)] for gap in gaps]
        made = [_table("", [("Missing", 36), ("Why", 26), ("What would settle it", 38)], rows[:most])] if rows else [_p("No gap is on record.")]
        if len(rows) > most:
            made.append(_note(f"{len(rows) - most} more stand in the appendix."))
        return made + [_p(e(item.text)) for item in self.said("coverage") if item.text.startswith("Left out:")]

    def sources(self) -> list[Item]:
        pages: dict[str, dict[int, str]] = {}
        for fact in self.data.facts:
            pages.setdefault(fact.document_id, {})[fact.page_number] = fact.citation.pages[0].text.removeprefix("p. ")
        known = {document.id: document for document in self.data.sources if document.id in pages}
        for document_id in known:
            self.cite.number(document_id)
        rows, places = [], []
        for document_id, number in self.cite.numbers.items():
            if (document := known.get(document_id)) is None:
                continue
            address, used = source_link(document), [text for _, text in sorted(pages[document_id].items()) if text]
            title = e(short(document.title, 160))
            rows.append([str(number), (f'<a href="{escape(address)}">{title}</a>' if address else title) + (f"<br>{e(document.publisher)}" if document.publisher else ""), short_date(document.published_on) if document.published_on else "Unknown", document.tier, e(", ".join(used)) or "–"])
            places.append(f"source-{number}")
        return [_table("", [("No.", 8), ("Document", 46), ("Date", 16), ("Tier", 9), ("Pages used", 21)], rows, places)] if rows else [_p("No source supported a stored fact.")]

    def appendix(self) -> list[Item]:
        """Nothing is lost: every saved fact, every ratio with its inputs, every question, and what the main report only counts (O9)."""
        order = {question.id: place for place, question in enumerate(self.data.coverage)}
        facts = sorted(self.data.facts, key=lambda fact: (order.get(fact.question_id, 99), fact.item, fact.period_end or date.min))
        cells = [[e(_TOPICS.get(same[0].question_id, "Other")), self._fact(same[0]), e(self._when(same[0])) or "–", self.cite.facts([fact.id for fact in same]).strip(" []") or "–"] for same in self._once(facts)]
        made = [_table("Every saved fact, by topic", [("Topic", 17), ("Fact", 51), ("Date", 18), ("Source", 14)], cells)] if cells else []
        named = {fact.id: fact for fact in self.data.facts}
        ratios = [ratio for ratio in self.data.ratios if ratio.result != "not_found"]
        case = lambda ratio: "" if ratio.case_name == "base" else f", {ratio.case_name}"  # noqa: E731
        if ratios:
            made.append(_table("How each ratio was worked out", [("Ratio", 25), ("Formula", 30), ("Inputs", 31), ("Result", 14)], [[e(f"{ratio.name}{'' if ratio.variant == 'main' else f', {ratio.variant}'}{case(ratio)}"), e(ratio.formula), e(in_words(ratio, named)) or "–", e(self._result(ratio))] for ratio in ratios]))
        notes: dict[str, list[str]] = {}
        for ratio in self.data.ratios:
            if ratio.case_name == "base" and ratio.variant == "main" and ratio.sets_level and ratio.result == "ok":
                for note in ratio.notes:
                    if not _INTERNAL.search(note):
                        notes.setdefault(note, []).append(ratio.name)
        if notes:
            made += [Item(kind="h3", text="Notes on the ratios"), Item(kind="ul", items=[f"{e(stop(note))} Used in: {e(', '.join(names))}." for note, names in notes.items()])]
        if self.case.assumptions and not self.old:
            made += [Item(kind="h3", text="Assumptions"), Item(kind="ul", items=list(map(plain, self.case.assumptions)))]
        if self.data.coverage:
            made.append(_table("Every question and its status", [("No.", 8), ("Question", 70), ("Status", 22)], [[str(number), e(question.text) + (" *" if question.critical else ""), STATUS["partly" if question.id in self.data.partly_open else question.status]] for number, question in enumerate(self.data.coverage, 1)]))
            if any(question.critical for question in self.data.coverage):
                made.append(_note("* Critical questions decide the confidence."))
        gaps = list({gap.item.casefold(): gap for gap in self.data.gaps}.values())[report_formats()["shared"]["unconfirmed"]["most"]:]
        if gaps:
            made.append(_table("More that we couldn’t confirm", [("Missing", 36), ("Why", 26), ("What would settle it", 38)], [[plain(gap.item).rstrip("."), _WHY[gap.reason], plain(gap.request)] for gap in gaps]))
        return made

    def _once(self, facts: list["FactView"]) -> list[list["FactView"]]:
        """Each fact once, with all its sources (Y14). Two sources that give different figures stay two rows, so the difference can be seen."""
        groups: dict[tuple, list[FactView]] = {}
        names: list[str] = []
        for fact in facts:
            name = next((known for known in names if known == fact.company or same_company(known, fact.company)), None)
            if name is None:
                names.append(name := fact.company)
            if fact.value is None:
                key = (name, fact.item, re.sub(r"\W+", " ", (fact.text_value or fact.quote).casefold()).strip())
            else:
                part = re.sub(r"\W+", " ", (fact.text_value or "").casefold()).strip() if fact.scope == "segment" else ""
                key = (name, fact.item, fact_amount(fact), fact.currency, fact.period_end, bool(fact.period_start) and round((fact.period_end - fact.period_start).days / 30.4) if fact.period_end else 0, fact.scope, part)
            groups.setdefault(key, []).append(fact)
        return list(groups.values())

    def _fact(self, fact: "FactView") -> str:
        name = fact.item.replace("_", " ")
        other = "" if same_company(fact.company, self.case.company.legal_name) else f" ({e(fact.company)})"
        name = f"{name[:1].upper()}{name[1:]}"
        if fact.value is None:
            return f"{e(name)}{other}: {e(stop(fact.text_value or fact.quote))}"
        return f"{e(name)}{other}: {e(self._amount(fact))}{f'. {e(stop(fact.text_value))}' if fact.text_value else ''}"

    # -------------------------------------------------------------- everything
    def content(self) -> Content:
        view, headline = self.view()
        texts = [part["key"] for part in self.parts if part["key"] in ("business", "borrower", "company_offer")]
        body = [self.part(part, part["key"] in texts) for part in self.parts]
        shared = report_formats()["shared"]
        for key, make in zip((*CLOSING, "unconfirmed"), (self.conflicts, self.risks, self.actions, self.unconfirmed)):
            body.append(Part(key=key.replace("_", "-"), title=shared[key]["title"], items=make()))
        appendix = self.appendix()  # Before the sources, so a source that is only cited there is numbered too
        body += [Part(key="sources", title="Sources", items=self.sources()), Part(key="appendix", title="Appendix: full record", items=appendix)]
        name, label, scope = self._decision()
        return Content(title=self.case.company.legal_name, type=self.format["kind"], date=long_date(self.case.as_of_date), decision=name, scope=scope, result_label=label.rstrip(": "), headline=headline, metrics=self._metrics(), view=view, disclosure=self.verdict.disclosure, body=[part.model_copy(update={"key": part.key.replace("_", "-")}) for part in body],
                       charts=self.charts, levels_note=self.verdict.review_status)


def build_content(data: "ReportView") -> Content:
    return Builder(data).content()


FORMAT = 5  # Raise this when the record changes, so that an older one is made again from the same stored facts


def content_of(store: Any, data: "ReportView") -> Content:
    """The record of a finished report. It is made once and saved, so every page, file and design reads the same one, and no agent runs again (O16, O17)."""
    saved = store.report_content(data.case.id, data.report.id)
    if saved and saved.get("format") == FORMAT:
        return Content(**{**saved["content"], "disclosure": data.verdict.disclosure})
    content = build_content(data)
    content.problems = check_content(content, data.case.goal, loan=about_a_loan(data.case, data.sources), years=2 if data.case.borrower_type == "sme" else 3)
    store.save_report_content(data.case.id, data.report.id, {"format": FORMAT, "content": content.model_dump(mode="json")})
    return content


# ------------------------------------------------------------------ the final check (O18, step 4)
def check_content(content: Content, goal: str, *, loan: bool = True, years: int = 3) -> list[str]:
    """What a finished report lacks, by name. Empty if everything that its type needs is there, or says "Not found" with a reason."""
    kind, problems = format_of(goal), []
    there = {part.key: part for part in content.body}
    for section in kind["sections"]:
        key = section["key"].replace("_", "-")
        if key not in there:
            if not section.get("only_if") or (section["only_if"] == "loan" and loan):
                problems.append(f"The section “{section['title']}” is missing")
        elif not any(item.text or item.items or item.rows or item.chart for item in there[key].items):
            problems.append(f"The section “{section['title']}” is empty")
    for key, title in ((name, part["title"]) for name, part in report_formats()["shared"].items() if name != "decision_summary"):
        if key.replace("_", "-") not in there:
            problems.append(f"The section “{title}” is missing")
    for key, title in (("sources", "Sources"), ("appendix", "Appendix: full record")):
        if key not in there:
            problems.append(f"The section “{title}” is missing")
    for name, words in (("decision", "The decision"), ("date", "The date"), ("headline", "The reason in one line"), *([("disclosure", "The disclosure note close to the decision")] if config()["labels"]["show_disclosure"] else [])):
        if not getattr(content, name):
            problems.append(f"{words} is missing")
    if not content.view.reasons:
        problems.append("The reasons are missing")
    problems += _gaps_in_tables(there, years)
    if len(content.metrics) > 4:
        problems.append("The cover has more than four numbers")
    if len(content.charts) > 2:
        problems.append("The report has more than two charts")
    drawn = {item.chart for part in content.body for item in part.items if item.chart}
    problems += [f"The chart “{chart.title}” isn’t in any section" for chart in content.charts if chart.id not in drawn]
    return problems


def _gaps_in_tables(there: dict[str, Part], years: int = 3) -> list[str]:
    """What a table lacks although the section is there: a year, a whole row, a segment table or the reason for a peer (Y15). years: a small company may only have two."""
    found = []
    tables = lambda key: [item for item in there[key].items if item.kind == "table"] if key in there else []  # noqa: E731
    for table in tables("results-over-time"):
        full = [column.name for column in table.columns[1:] if re.fullmatch(r"20\d\d|Year to .+", column.name)]
        if len(full) < years:
            found.append(f"“Results over time” has {len(full)} full year{'' if len(full) == 1 else 's'} and not {'three' if years == 3 else 'two'}")
        found += [f"“{re.sub('<[^>]+>', '', row[0])}” in “Results over time” has no figure for any year" for row in table.rows if row[1:] and all(cell in (NOT_FOUND, "–", "") for cell in row[1:])]
    for table in tables("peers"):
        found += [f"No reason is given for comparing with {re.sub('<[^>]+>', '', row[0])}" for row in table.rows if len(row) > 1 and row[1] in (NO_REASON, "–")]
    if "latest-results" in there and any("No results after the last full year" in item.text for item in there["latest-results"].items):
        found.append("“Latest results” has no table")
    if "business" in there and any(item.text.startswith("Not found: revenue by segment") for item in there["business"].items):
        found.append("“The business” has no revenue by segment")
    return found


__all__ = ["Chart", "Content", "Item", "ORIGINAL", "build_content", "check_content", "e", "long_date", "main_section", "money", "short"]
