"""The content record as sheets of simple HTML. The web page shows and edits them, and the PDF and the Word file are drawn from the same sheets, so all three have the same words, figures and order.

A sheet knows kinds of text, such as a caption or a level, and never how the chosen design shows them. A chart is only its name: each place draws it from the same figures.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Iterable

from pydantic import BaseModel, ConfigDict, Field

from ..settings import config, report_formats
from .clean import LONGEST, clean
from .record import ORIGINAL, Content, Item, build_content, e, long_date, stop

if TYPE_CHECKING:
    from ..api.reports import ReportView

KINDS = {goal: kind["kind"] for goal, kind in report_formats()["types"].items()}
EDITED = "AI-generated report, edited by a person. Edits were not checked against the sources."

_CRITICAL, _HIGH, _WARNING, _GOOD, _NEUTRAL = "#8c1d18", "#b3261e", "#a85b00", "#22633d", "#555a63"
# A level is always a word. Its colour only helps. The colours are the same in every design, so none changes a meaning
_PILLS = {"Critical": _CRITICAL, "High": _HIGH, "Warning": _WARNING, "Medium": _WARNING, "Low": _NEUTRAL, "Healthy": _GOOD, "Proven": _GOOD, "Unproven": _WARNING, "Contradicted": _HIGH, "Untested": _NEUTRAL, "Not found": _NEUTRAL,
          "Verified": _GOOD, "Single source": _WARNING, "Conflicting": _HIGH, "No access": _NEUTRAL, "Open": _NEUTRAL, "Good": _GOOD, "Bad": _HIGH, "Either": _NEUTRAL, "Neutral": _NEUTRAL}
_PILL_COLUMNS = {"Level", "Result", "Status", "Likelihood", "Good or bad", "Checked?"}
_FIGURES = re.compile(r"(?:<b>)?[A-Z$]{0,4}\s?[+\-−]?\d[\d,.]*\s?(?:%|x|points|months|bn|m)?(?:</b>)?|Not found|–|(?:<b>)?None(?:</b>)?|")


class Sheet(BaseModel):
    """One part of the report, shown as a sheet of paper."""
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    title: str = Field(max_length=200)  # For the outline
    html: str = Field(max_length=LONGEST)  # Only the tags and classes that the server allows. Everything else is removed


# ------------------------------------------------------------------ small pieces of HTML
def _list(items: Iterable[str]) -> str:
    rows = "".join(f"<li>{item}</li>" for item in items if item)
    return f"<ul>{rows}</ul>" if rows else ""


def _cell(name: str, text: str) -> str:
    return f'<span class="sv" style="background-color:{_PILLS[text]}">{text}</span>' if name in _PILL_COLUMNS and text in _PILLS else text


def _table(item: Item) -> str:
    """Columns that hold only figures stand on the right, so their digits line up."""
    right = [index > 0 and len(item.rows) > 1 and all(len(row) <= index or _FIGURES.fullmatch(row[index].strip()) for row in item.rows) and any(re.search(r"\d", row[index]) for row in item.rows if len(row) > index) for index in range(len(item.columns))]
    side = lambda index: ";text-align:right" if right[index] else ""  # noqa: E731
    top = "".join(f'<th scope="col" style="width:{column.width}%{side(index)}">{e(column.name)}</th>' for index, column in enumerate(item.columns))
    named = all(len(re.sub(r"<[^>]*>", "", row[0])) <= 60 for row in item.rows)  # A short name is bold, a whole sentence isn't
    first = ('<th scope="row">', "</th>") if named else ("<td>", "</td>")
    marks = [f' id="{place}"' for place in item.places] if item.places else [""] * len(item.rows)
    cell = lambda index, text: f'<td{" style=" + chr(34) + "text-align:right" + chr(34) if right[index] else ""}>{_cell(item.columns[index].name, text)}</td>'  # noqa: E731
    body = "".join(f"<tr{mark}>{first[0]}{row[0]}{first[1]}{''.join(cell(index, text) for index, text in enumerate(row[1:], 1))}</tr>" for mark, row in zip(marks, item.rows))
    return f'<table class="dt"><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table>'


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


class _Drawer:
    """Numbers sections, tables and figures, so no agent ever writes "Table 2"."""

    def __init__(self, content: Content):
        self.content, self.sections, self.tables, self.figures = content, 0, 0, 0
        self.charts = {chart.id: chart for chart in content.charts}

    def item(self, item: Item) -> str:
        if item.kind == "table":
            caption = ""
            if item.caption:
                self.tables += 1
                caption = f'<p class="cap">Table {self.tables}. {e(item.caption)}</p>'
            return caption + _table(item)
        if item.kind == "chart" and (chart := self.charts.get(item.chart or "")):
            self.figures += 1
            return f'<p class="cap">Figure {self.figures}. {e(chart.title)}</p><div class="chart" data-chart="{chart.id}"></div><p class="note">{e(stop(chart.unit[:1].upper() + chart.unit[1:]))} {e(chart.source)}</p><p><b>In words.</b> {e(chart.words)}</p>'
        if item.kind == "ul":
            return _list(item.items)
        return {"h3": f"<h3>{item.text}</h3>", "p": f"<p>{item.text}</p>", "note": f'<p class="note">{item.text}</p>'}.get(item.kind, "")

    def cover(self) -> Sheet:
        made = self.content
        cells = "".join(f'<div><p>{e(metric.label)}</p><p class="num">{e(metric.value)}</p>{f"<p>{e(metric.note)}</p>" if metric.note else ""}</div>' for metric in made.metrics)
        return Sheet(id="cover", title="Cover", html=f'<h1>{e(made.title)}</h1><p class="lead">{e(stop(made.headline))}</p>{f"<hr><div class={chr(34)}two2{chr(34)}>{cells}</div>" if cells else ""}')

    def view(self) -> Sheet:
        """The decision on one page: why, the main risk, and what would change it."""
        view = self.content.view
        left = f"<h3>{e(view.reasons_title)}</h3>{_list(view.reasons)}" + (f"<h3>{e(view.against_title)}</h3>{_list(view.against)}" if view.against else "")
        left += (f"<h3>The main risk</h3><p>{view.main_risk}</p>" if view.main_risk else "") + (f"<h3>Conditions</h3>{_list(view.conditions)}" if view.conditions else "") + (f"<h3>What would change the decision</h3>{_list(view.would_change)}" if view.would_change else "")
        figures = "".join(f"<p>{e(label)}<br><b>{e(value)}</b></p>" for label, value in view.key_facts)
        side = f'<p>Confidence</p><p class="num">{e(view.confidence)}</p><p>{e(view.confidence_reason)}</p>' + (f"<p><b>How it was settled</b><br>{e(view.settled)}</p>" if view.settled else "") + (f"<hr>{figures}" if figures else "")
        lacks = f'<p><b>This report isn’t complete:</b> {e(". ".join(self.content.problems[:4]))}{f", and {len(self.content.problems) - 4} more" if len(self.content.problems) > 4 else ""}.</p>' if self.content.problems else ""
        without = f'<p><b>This result was made without:</b> {e(" ".join(stop(text) for text in view.without))}</p>' if view.without else ""
        return Sheet(id="view", title="Our view", html=f'<h1>Our view</h1><p class="call">{e(view.verdict)}</p>{lacks}{without}<div class="side"><div>{left}</div><aside>{side}</aside></div><p class="rule"><b>Rule behind the decision</b><br>{e(view.rule)}</p>{about(self.content.disclosure)}')

    def sheets(self) -> list[Sheet]:
        made = [self.cover(), self.view()]
        for part in self.content.body:
            self.sections += 1
            made.append(Sheet(id=part.key, title=f"{self.sections}. {part.title}", html=f"<h2><span>{self.sections}</span> {e(part.title)}</h2>" + "".join(map(self.item, part.items))))
        return made


def about(note: str) -> str:
    """The disclosure note, once in each report and in every design (A2.7)."""
    return f'<p class="note"><b>About this report.</b> {e(note)}</p>' if note else ""


def with_note(sheets: list[dict[str, Any]], note: str) -> list[dict[str, Any]]:
    """A person's copy carries the note too, or doesn't, as the settings say. It may have been saved when that was different."""
    if not note:
        return [{**sheet, "html": re.sub(r'<p class="note"><b>About this report\.</b> We prepared this report on .*?</p>', "", sheet["html"], flags=re.S)} for sheet in sheets]
    if any("independent student project" in sheet["html"] for sheet in sheets):
        return sheets
    return [{**sheet, "html": sheet["html"] + about(note)} if sheet["id"] == "view" else sheet for sheet in sheets]


def draw_sheets(content: Content, codes: dict[str, str] | None = None) -> list[Sheet]:
    """codes: rule codes and their names, for people who don't know that L16 is interest-only cover."""
    return [sheet.model_copy(update={"html": clean(sheet.html if sheet.id == "sources" else _no_codes(sheet.html, codes or {}))}) for sheet in _Drawer(content).sheets()]


def rule_names(ratios: Iterable[Any]) -> dict[str, str]:
    ratios = list(ratios)
    used = {ratio.code for ratio in ratios}
    return {code: rule["name"] for code, rule in config()["levels"].items() if code in used} | {ratio.code: ratio.name for ratio in ratios if re.fullmatch(r"[A-Z]\d{1,2}", ratio.code)}


def build_sheets(data: "ReportView") -> list[Sheet]:
    """The agents' report, for people who don't know the rule codes."""
    return draw_sheets(build_content(data), rule_names(data.ratios))


__all__ = ["EDITED", "KINDS", "ORIGINAL", "Sheet", "build_sheets", "about", "draw_sheets", "long_date", "rule_names", "with_note"]
