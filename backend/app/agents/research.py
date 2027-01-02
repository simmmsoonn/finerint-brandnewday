"""Stage researching: the Supervisor assigns questions, and up to four researchers work at once."""
from __future__ import annotations

import json
import logging
import re
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from ..data.store import DuplicateDocument
from ..rules.checks import judge
from ..rules.engine import tested_company
from ..rules.figures import WORKED_OUT, SourceInfo
from ..rules.figures import code as currency_code
from ..rules.figures import SCALES, fact_amount, same_company, similar_company
from ..schemas import Fact, Question
from ..settings import checklist, config, figure_names, figures_for
from ..tools import call_tool
from ..tools.companies import subsidiary_list
from ..tools.own_site import find_website, import_own_reports
from ..tools.records import bonds_at_cost, coming_buffer, dated_deposits, dated_ratios, page_sources, read_by_column
from ..tools.report_files import another_company
from ..tools.research import import_filing, reportable_figures
from ..tools.services import ANNUAL_FORMS, Filing
from ..tools.statements import Line, adjusted_ebitda, cash_notes, current_totals, expense_notes, filing_figures, lease_notes, no_loans, quarter_results, revenue_parts, share_counts, share_earnings, stated_free_cash, statement_figures, summary_years
from .checking import confirm_early, loose_ends, missing_history, missing_interim, missing_key_figures, missing_rate_inputs, plain_name, reconciliation_pages, relevant_questions
from .common import as_json, case_facts, claims_to_test, prompt, warning_codes
from .context import Assignment, Stopped
from .crucial import company_key, needs, tried_before
from .gaps import tidy_gaps
from .models import ModelFailed, run_agent

if TYPE_CHECKING:
    from .context import Context

log = logging.getLogger("finerint")

ROLES = ("financial", "legal", "goal", "business")
NAMES = {"financial": "Financial researcher", "legal": "Legal and ownership researcher", "business": "Business and news researcher", "goal": "Goal specialist"}


def run_research(ctx: "Context") -> bool:
    """One round. Returns False if there is nothing left to research."""
    limits = config()["limits"]
    ctx.assignments, ctx.finished_reason = [], None
    waiting, missing = _waiting(ctx), missing_key_figures(ctx) if ctx.round == 2 else []
    loose = loose_ends(ctx) if ctx.round == 2 else {}
    interim = missing_interim(ctx) if ctx.round == 2 else None
    history = missing_history(ctx) if ctx.round == 2 else None
    peers, rates = (missing_peers(ctx), missing_rate_inputs(ctx)) if ctx.round == 2 else (0, [])
    if ctx.round > limits["research_rounds"] or ctx.out_of_time() or not (waiting or missing or interim or history or peers or rates or any(loose.values())):
        close_open_questions(ctx)
        return False
    if ctx.round == 1:
        if tried_before(ctx.store, ctx.case) is None:  # Not looked for while the plan was made, or the person chose another company since
            bring_own_reports(ctx)
        fill_all(ctx, fill_statements)
        note_missing_reports(ctx)
        read_by_code(ctx)  # Before any agent starts, so they see what is known and what is missing
    ctx.say("supervisor", f"Research round {ctx.round} of {limits['research_rounds']}", "started")
    done = lambda: bool(ctx.finished_reason) or len(ctx.assignments) >= limits["researchers_at_once"]  # noqa: E731
    try:
        if waiting:
            run_agent(ctx, "supervisor", "check", prompt("supervisor"), as_json({**case_facts(ctx), "round": ctx.round, "uploaded_and_stored_reports": [{"title": document.title, "type": document.document_type, "pages": document.page_count} for document in ctx.store.documents(ctx.case_id) if document.tier in ("A", "B")][:20],
                                                                                       "sites_that_are_never_opened": [*config()["blocked_sites"], *config()["no_automated_reading"]]}), steps=limits["supervisor_steps"], finished=done,
                      unfinished=lambda: None if ctx.assignments else "Assign research to the free researchers. If nothing useful is left, call finish_research.")
    except ModelFailed as error:
        ctx.say("supervisor", f"{error}. Questions go to their usual researchers")
    if ctx.finished_reason and ctx.round > 1 and not missing and not interim and not history and not peers and not rates and not any(loose.values()):
        ctx.say("supervisor", ctx.finished_reason, "finished")
        close_open_questions(ctx)
        return False
    if ctx.round == 1 or not ctx.finished_reason:
        _fill(ctx, waiting if ctx.round == 1 else [question for question in waiting if question.critical] if not ctx.assignments else [])
    if missing:
        _look_again(ctx, missing)
    if interim:
        _look_for_figures(ctx, *interim, "Looking in the interim report for the figures of the last 12 months")
    if history:
        _look_for_figures(ctx, *history, "Looking for the third year, the newest quarter and the figures that a ratio still needs")
    if any(loose.values()):
        _tie_up(ctx, loose)
    if peers:
        _look_for_peers(ctx, peers)
    if rates:
        _look_for_rates(ctx, rates)
    if not ctx.assignments:
        ctx.say("supervisor", "Nothing is left to look up", "finished")
        close_open_questions(ctx)
        return False
    ctx.say("supervisor", f"Questions given to {len(ctx.assignments)} researcher{'s' if len(ctx.assignments) > 1 else ''}", "finished")
    with ThreadPoolExecutor(limits["researchers_at_once"], thread_name_prefix="researcher") as pool:
        jobs = [pool.submit(_research, ctx.child(), assignment) for assignment in ctx.assignments]
        for job in jobs:
            job.result()  # Only a stop reaches here. Other failures are already gaps
    if ctx.round <= 2:  # The second look can bring in a new report
        read_by_code(ctx)
    else:
        check_figures(ctx)
    tidy_gaps(ctx)
    return True


def fill_all(ctx: "Context", *fills: Callable[["Context"], int]) -> None:
    """Runs each reader by itself. A safety net must never end a run, and one that fails doesn't stop the others."""
    for fill in fills:
        try:
            fill(ctx)
        except Stopped:
            raise
        except Exception as error:
            ctx.say("financial", f"Some reported figures couldn't be added by code ({type(error).__name__})")


def read_by_code(ctx: "Context") -> None:
    """Every reader that needs no model, and then the checks between the figures."""
    fill_all(ctx, *((fill_reported_figures,) if ctx.round == 1 else ()), fill_statements, fill_adjusted_ebitda, fill_deposits, fill_bank_notes, fill_bank_ratios, fill_exchange_rate)
    check_figures(ctx)


def check_figures(ctx: "Context") -> None:
    """Compares the saved figures with each other and writes down which ones are checked and which don't agree."""
    facts, sources = ctx.store.facts(ctx.case_id), page_sources(ctx)
    found = judge(facts, {fact.id: SourceInfo(sources[fact.page_id][0].tier, sources[fact.page_id][0].published_on) for fact in facts if fact.page_id in sources}, ctx.case.company.legal_name)
    for fact in facts:
        if fact.id in found and found[fact.id] != (fact.status, fact.check):
            ctx.store.judge_fact(ctx.case_id, fact.id, *found[fact.id])


def figure_table(ctx: "Context", names: list[str]) -> list[dict[str, Any]]:
    """What is known about each of these figures, and which ones nobody has found yet. Every agent that works with figures gets this table."""
    kinds, rows, sources = figure_names(), [], page_sources(ctx)
    held: dict[str, list[Fact]] = {}
    for fact in ctx.store.facts(ctx.case_id):
        if fact.item in names and fact.scope == "group" and (fact.item.startswith("peer_") or same_company(fact.company, ctx.case.company.legal_name)):
            held.setdefault(fact.item, []).append(fact)
    for name in names:
        seen = set()
        for fact in sorted(held.get(name, []), key=lambda fact: (-(fact.period_end.toordinal() if fact.period_end else 0), fact.status != "checked")):
            row = {"name": name, "amount": fact.value or (fact.text_value or "")[:120], "scale": fact.scale if fact.scale != "one" else None, "currency": fact.currency, "unit": fact.unit if fact.unit not in (None, "currency") else None,
                   "from": str(fact.period_start) if fact.period_start else None, "to": str(fact.period_end) if fact.period_end else None, "company": fact.company if name.startswith("peer_") else None, "basis": fact.basis if fact.basis != "actual" else None,
                   "status": {"checked": "checked", "disagrees": "doesn't agree"}.get(fact.status or "", "not checked"), "check": fact.check if fact.status == "disagrees" else None, "fact_id": fact.id, "page_id": fact.page_id, "source": sources[fact.page_id][0].title[:80] if fact.page_id in sources else None}
            key = (fact.value, fact.text_value, fact.currency, fact.period_start, fact.period_end, fact.company)
            if key not in seen and len(seen) < 6:
                seen.add(key)
                rows.append({key: value for key, value in row.items() if value is not None})
        if not held.get(name) and not kinds[name].get("rare"):
            rows.append({"name": name, "status": "not found"})
    return rows


def bring_own_reports(ctx: "Context") -> None:
    """Before round 1, code stores the newest reports from the company's own website. A company that files with the SEC has them there."""
    if ctx.case.company.cik:
        if ctx.case.goal == "startup":
            _bring_filings(ctx)
        return
    try:
        if not ctx.case.company.website and (site := find_website(ctx)):  # The person chose another company on the approval screen
            ctx.store.update_case(ctx.case_id, company=ctx.case.company.model_copy(update={"website": site}))
        stored, unread = import_own_reports(ctx)
        if stored:
            ctx.say("financial", f"Code found {' and '.join(document.title for document in stored)} on the company's own website")
        if unread:
            for entry in unread:
                ctx.say("financial", f"{entry['words'][0].upper()}{entry['words'][1:]}: {entry['reason']}")
        if ctx.run_id:
            state = ctx.store.latest_run(ctx.case_id)["state"]
            ctx.store.save_run(ctx.run_id, state={**state, "own_reports": {"company": company_key(ctx.case), "website": ctx.case.company.website, "stored": [document.id for document in stored], "unread": unread, **_problems(ctx, stored)}})
    except Stopped:
        raise
    except Exception as error:  # Only a head start. The researchers look for themselves too
        ctx.say("financial", f"The company's own reports couldn't be fetched by code ({type(error).__name__})")


def _problems(ctx: "Context", stored: list[Any]) -> dict[str, str]:
    """Why nothing was found, in words for the person: no search credits is another thing than a site that refuses us."""
    found = {}
    if ctx.search_problem:
        found["search_problem"] = ctx.search_problem.rstrip(".")
    if ctx.site_problem and not stored:
        refused = re.search(r"robots|automat|HTTP (401|402|403|406|429|451|5[67]\d)", ctx.site_problem)
        found["site_problem"] = "The company's own website doesn't allow automatic reading." if refused else "The company's own website didn't answer, also not at the second try." if re.search(r"answer|HTTP|redirects", ctx.site_problem) else ""
    return {name: words for name, words in found.items() if words}


def _bring_filings(ctx: "Context") -> None:
    """The newest prospectus or annual report of a start-up's group, and its list of subsidiaries. Without them, a live run judged Prenetics on the cash of March 2021,
    although its prospectus had the cash of June."""
    company, as_of = ctx.case.company, ctx.case.as_of_date
    try:
        filing = next((filing for filing in sorted(ctx.services.edgar.filings(int(company.cik), as_of), key=lambda filing: filing.filed, reverse=True) if filing.form in ANNUAL_FORMS or re.match(r"(F|S)-[14](/A)?$|424B[34]$", filing.form)), None)
        stored = [import_filing(ctx, filing, filing.main_document, "annual_report" if filing.form in ANNUAL_FORMS else "prospectus", f"Form {filing.form}, filed {filing.filed}")] if filing else []
        if found := subsidiary_list(ctx.services, company.legal_name, int(company.cik), as_of):
            hit, _ = found
            stored.append(import_filing(ctx, Filing(int(company.cik), hit["form"], date.fromisoformat(hit["filed"]), None, hit["accession"], hit["file"]), hit["file"], "company_announcement", f"List of subsidiaries, filed {hit['filed']}"))
        if stored:
            ctx.say("financial", f"Code stored {' and '.join(document['title'] for document in stored)}")
    except Stopped:
        raise
    except Exception as error:  # Only a head start. The researchers look for themselves too
        ctx.say("financial", f"The newest filing couldn't be fetched by code ({type(error).__name__})")


def note_missing_reports(ctx: "Context") -> None:
    """Each report that is really missing becomes a gap under its own name, and so does the share price. One that the person uploaded never does."""
    homes = _homes(ctx)
    home = homes.get("net_profit") or next((question.id for question in ctx.store.questions(ctx.case_id)), None)
    known = {gap.item for gap in ctx.store.gaps(ctx.case_id)}
    for need in needs(ctx.store, ctx.case, tried_before(ctx.store, ctx.case)):
        if need.key in ("annual_report", "interim_report") and home and need.title not in known:
            ctx.say("financial", f"Going on without the {need.title}. {need.reason} {need.without}")
            ctx.store.add_gap(ctx.case_id, question_id=home, item=need.title, reason="no_access", tried=["Your files", "The company's own website"], request=f"Upload the {need.title}{f' ({need.link})' if need.link else ''}")
        if need.key == "share_price" and need.title not in known and (place := homes.get("share_price")):
            ctx.store.add_gap(ctx.case_id, question_id=place, item=need.title, reason="no_access", tried=["Price websites don't allow automated collection"], request="Enter the latest share price with its date")


def _homes(ctx: "Context") -> dict[str, str]:
    """Figure name -> the question it belongs to, for the questions of this plan."""
    planned, homes = {question.id for question in ctx.store.questions(ctx.case_id)}, {}
    for rule in checklist(ctx.case.goal):
        for name in figures_for(rule, ctx.case.company_type) if rule["id"] in planned else ():
            homes.setdefault(name, rule["id"])
    if "receivables" in homes:  # Code reads these on the same balance sheet, for the current and the quick ratio. No researcher is asked for them
        for name in ("current_assets", "current_liabilities", "inventory"):
            homes.setdefault(name, homes["receivables"])
    return homes


def _own_documents(ctx: "Context") -> dict[str, list[tuple[str, str]]]:
    """The pages of each report that is the company's own, by document. pages: (page ID, text)."""
    own = {document.id for document in ctx.store.documents(ctx.case_id) if document.tier in ("A", "B") and document.kind != "figures"}
    grouped: dict[str, list[tuple[str, str]]] = {document_id: [] for document_id in own}
    for page in ctx.store.pages(ctx.case_id):
        if page.document_id in own:
            grouped[page.document_id].append((page.id, page.text))
    return grouped


def _months(start: date | None, end: date) -> int:
    """How many months a figure covers. 0 for a balance at a date. A quarter and nine months can end on the same day."""
    return round((end - start).days / 30.4) if start else 0


def fill_statements(ctx: "Context") -> int:
    """Code reads the standard lines from the company's own PDF reports, as fill_reported_figures does with SEC data. It only adds what is missing.

    It runs before the researchers start, so they use their time for what code can't read, and again after them for reports that they found.
    """
    case, added = ctx.case, 0
    refused: list[str] = []
    startup = case.goal == "startup"  # A start-up that files with the SEC has a prospectus, and its figures aren't in the SEC's data
    if case.company_type != "ordinary" or (case.company.cik and not startup):
        return 0
    homes = _homes(ctx)
    ranks = {document.id: (document.tier, -(document.published_on.toordinal() if document.published_on else 0)) for document in ctx.store.documents(ctx.case_id)}  # The newest report first: it holds the newest year, and corrects the one before
    sources = page_sources(ctx)
    mine = [fact for fact in ctx.store.facts(ctx.case_id) if fact.value is not None and fact.period_end and same_company(fact.company, case.company.legal_name) and fact.scope == "group" and fact.page_id in sources]
    good = {(fact.item, fact.period_end, _months(fact.period_start, fact.period_end)) for fact in mine if fact.saved_by == "code"}  # An agent's figure never keeps the one in the statements out. The checks compare the two
    reports = {document_id: pages for document_id, pages in sorted(_own_documents(ctx).items(), key=lambda item: ranks[item[0]])
               if case.company.cik or not another_company([text for _, text in pages], case.company.legal_name, tested_company(case))}  # A subsidiary's or a sister company's accounts are never the company's own figures
    read = {document_id: filing_figures(pages) if case.company.cik else statement_figures(pages) for document_id, pages in reports.items()}
    # Read first, because "3Q2026" in an interim report means July to September only if the annual report ends in December
    years = [(one.start, one.end) for lines in read.values() for one in lines if one.start] + [(fact.period_start, fact.period_end) for fact in mine if fact.period_start]
    december = not any((end.month, end.day) != (12, 31) and 350 <= (end - start).days <= 380 for start, end in years)
    for document_id, pages in reports.items():
        printed = read[document_id]
        if startup:
            # Its cash row leaves restricted cash out already. Saved beside it, the restricted cash would be taken off twice
            printed = [replace(line, item="cash_balance") if line.item == "cash_unrestricted" else line for line in printed if line.item != "cash_restricted"]
        noted = cash_notes(pages, printed)
        sure = {(line.item, line.start, line.end) for line in printed if line.check}
        ahead = [line for line in noted if (line.item, line.start, line.end) not in sure]  # A table that adds up to its printed total goes before a row that nothing confirms
        lines = [*ahead, *printed, *adjusted_ebitda(pages), *expense_notes(pages), *lease_notes(pages, printed), *no_loans(pages, printed), *current_totals(pages), *share_counts(pages), *_trusted_summary(pages, printed), *(quarter_results(pages) if december else [])]
        lines += share_earnings(pages, lines)
        _drop_parts(ctx, mine, [line for line in lines if line.sum and not line.worked_out], good)
        for line in lines:
            key = (line.item, line.end, _months(line.start, line.end))
            if line.item not in homes or key in good or line.end > case.as_of_date or (case.as_of_date - line.end).days > 1200:
                continue
            try:
                ctx.store.add_fact(ctx.case_id, question_id=homes[line.item], company=case.company.legal_name, scope="group", item=line.item, value=format(line.amount, "f"), text_value=(f"{WORKED_OUT}: {line.sum}" if line.worked_out else f"Code added up the rows of the statement: {line.sum}")[:700] if line.sum else None,
                                   unit="shares" if line.item == "shares_outstanding" else "per_share" if line.item == "earnings_per_share" else "currency", currency=line.currency or None, scale=line.scale, period_start=line.start, period_end=line.end, page_id=line.page_id, quote=line.row, saved_by="code",
                                   parts=[{"label": piece.label[:200] or line.item, "value": piece.value.replace(",", ""), "page_id": piece.page_id, "quote": piece.row} for piece in line.pieces], status="checked" if line.check else "not_checked", check=line.check)
            except ValueError as error:  # One row that can't be saved never costs the others. A live run lost every figure of a report this way
                refused.append(f"{line.item} at {line.end}")
                log.warning("A figure read by code couldn't be saved: %s %s (%s)", line.item, line.end, type(error).__name__)
                continue
            added += 1
            good.add(key)
        added += _save_segments(ctx, pages, printed, lines, homes)
        if "free_cash_flow" in homes and december:
            for line in stated_free_cash(pages):
                key = (line.item, line.end, _months(line.start, line.end))
                if key not in good and 0 <= (case.as_of_date - line.end).days <= 500:
                    ctx.store.add_fact(ctx.case_id, question_id=homes[line.item], company=case.company.legal_name, scope="group", item=line.item, value=line.value, unit="currency", currency=line.currency, scale=line.scale, period_start=line.start, period_end=line.end, page_id=line.page_id, quote=line.row, saved_by="code")
                    added += 1
                    good.add(key)
        bridge = next((line for line in lines if line.item == "adjusted_ebitda"), None)
        if bridge and "ebitda_adjustments_published" in homes and not _said_yes(ctx, "ebitda_adjustments_published"):
            call_tool(ctx, "financial", "save_fact", {"question_id": homes["ebitda_adjustments_published"], "item": "ebitda_adjustments_published", "text_value": "yes, the company's own table goes from its profit to adjusted EBITDA", "page_id": bridge.page_id, "quote": bridge.row})
    if added:
        ctx.say("financial", f"Code read {added} figures from the company's own financial statements")
    if refused:
        ctx.say("financial", f"Code couldn't save {', '.join(refused[:5])}. The researchers look for it")
    return added


def _save_segments(ctx: "Context", pages: list[tuple[str, str]], printed: list[Line], lines: list[Line], homes: dict[str, str]) -> int:
    """Revenue by segment, if the rows above the company's total revenue add up to it."""
    case = ctx.case
    if "segment_revenue" not in homes or any(fact.item == "segment_revenue" for fact in ctx.store.facts(ctx.case_id)):
        return 0
    sales = [line for line in [*printed, *lines] if line.item == "revenue" and line.start and 350 <= (line.end - line.start).days <= 380]
    if not sales:
        return 0
    scale, added = sales[0].scale, 0
    for name, line in revenue_parts(pages, {line.end: abs(line.amount) for line in sales if line.scale == scale}, scale):
        if 0 <= (case.as_of_date - line.end).days <= 800:
            ctx.store.add_fact(ctx.case_id, question_id=homes["segment_revenue"], company=case.company.legal_name, scope="segment", item="segment_revenue", value=format(line.amount, "f"), text_value=name.strip(" *#^†‡")[:200], unit="currency", currency=line.currency, scale=line.scale, period_start=line.start, period_end=line.end,
                               page_id=line.page_id, quote=line.row, saved_by="code")
            added += 1
    return added


def _trusted_summary(pages: list[tuple[str, str]], printed: list[Line]) -> list[Line]:
    """The older years of the company's own summary, if its newest year says the same as the statements. A summary can be restated or count in another unit."""
    held = {(line.item, line.end): (line.amount, line.scale) for line in printed}
    summary = summary_years(pages)
    shared = [(line.amount, line.scale) == held[line.item, line.end] for line in summary if (line.item, line.end) in held]
    return summary if len(shared) >= 2 and all(shared) else []


def _drop_parts(ctx: "Context", mine: list[Fact], summed: list[Line], good: set[tuple]) -> None:
    """A researcher can save one row, such as the amortisation alone, under the name of the total. The checked total takes its place."""
    for line in summed:
        for fact in [fact for fact in mine if fact.item == line.item and fact.saved_by != "code" and fact.period_end == line.end and _months(fact.period_start, fact.period_end) == _months(line.start, line.end)]:
            whole, part = abs(line.amount * SCALES[line.scale]), abs(fact_amount(fact))
            if line.sum and part < whole * Decimal("0.98") and re.sub(r"[(),]", "", fact.value).lstrip("-") in re.sub(r"[(),]", "", line.sum).split():
                ctx.store.remove_fact(ctx.case_id, fact.id)
                mine.remove(fact)
                good.discard((line.item, line.end, _months(line.start, line.end)))
                ctx.say("financial", f"Replaced one row of {line.item.replace('_', ' ')} with the total of all its rows")


def _said_yes(ctx: "Context", item: str) -> bool:
    sources = page_sources(ctx)
    return any(fact.item == item and (fact.text_value or "").strip().lower().startswith("yes") and sources[fact.page_id][0].tier != "D" for fact in ctx.store.facts(ctx.case_id))


def fill_bank_ratios(ctx: "Context") -> int:
    """Code reads a bank's capital, liquidity and bad loan ratios at their newest date, from tables in its own reports. A live run on ICBC used
    the ratio of December 2025 although its report for September 2026 was stored."""
    case, added = ctx.case, 0
    if case.company_type != "bank":
        return 0
    homes = _homes(ctx)
    held = {(fact.item, fact.period_end) for fact in ctx.store.facts(ctx.case_id) if fact.value is not None}
    found = dated_ratios([page for pages in _own_documents(ctx).values() for page in pages])
    for item, by_day in found.items():
        for day, (printed, page_id, row) in sorted(by_day.items(), reverse=True)[:2]:
            if item in homes and (item, day) not in held and 0 <= (case.as_of_date - day).days <= 500:
                answer = call_tool(ctx, "financial", "save_fact", {"question_id": homes[item], "item": item, "value": printed, "unit": "percent", "period_end": str(day), "page_id": page_id, "quote": row})
                added += "fact_id" in answer
    if added:
        ctx.say("financial", "Code read the bank's newest capital, liquidity and bad loan ratios from its own tables")
    return added


# Figures that a rule compares over three years, or averages.
_OLDER_YEARS = {"revenue", "operating_profit", "net_profit", "pre_tax_profit", "income_tax_expense", "operating_cash_flow", "capital_spending", "depreciation_amortisation", "associate_dividends_received", "interest_paid", "interest_received"}


def fill_reported_figures(ctx: "Context") -> int:
    """Code adds the standard figures that the researchers missed, from the company's own XBRL data at the SEC.

    The result then doesn't depend on an agent remembering every routine figure. Each one still has a page and a quote, and
    goes through the same checks as an agent's fact. Figures that aren't in XBRL, such as adjusted EBITDA, stay with the agents.
    """
    case = ctx.case
    if not case.company.cik:
        return 0  # Only for a company whose own SEC record was matched by name
    home: dict[str, str] = {}
    for rule in checklist(case.goal):
        for name in figures_for(rule, case.company_type):
            home.setdefault(name, rule["id"])
    questions = {question.id for question in ctx.store.questions(ctx.case_id)}
    wanted = [name for name in home if name in reportable_figures() and home[name] in questions]
    saved = {(fact.item, fact.period_end) for fact in ctx.store.facts(ctx.case_id) if fact.value is not None and same_company(fact.company, case.company.legal_name)}
    reported = call_tool(ctx, "financial", "edgar_figures", {"items": wanted, "years": 4}) if wanted else {}
    added = 0
    for line in reported.get("text", "").split("\n"):
        cells = [cell.strip() for cell in line.split(" | ")]
        if len(cells) != 6 or cells[0] not in home:
            continue
        item, _, value, unit, period, _ = cells
        days = [date.fromisoformat(day) for day in re.findall(r"\d{4}-\d{2}-\d{2}", period)]
        if not days or (item, days[-1]) in saved or Decimal(value) == 0:
            continue
        if (case.as_of_date - days[-1]).days > 800 and item not in _OLDER_YEARS:
            continue
        currency = unit.split("/")[0] if unit != "shares" else None
        answer = call_tool(ctx, "financial", "save_fact", {"question_id": home[item], "item": item, "value": value, "currency": currency, "unit": "shares" if unit == "shares" else "per_share" if "/" in unit else "currency",
                                                          "period_start": str(days[0]) if len(days) == 2 else None, "period_end": str(days[-1]), "page_id": reported["page_id"], "quote": line})
        added += "fact_id" in answer
    # The tag of each figure says which accounting rules it follows. Under US rules, rent is already taken off EBITDA (A3.3)
    if home.get("accounting_rules") in questions and not any(fact.item == "accounting_rules" for fact in ctx.store.facts(ctx.case_id)):
        line = next((line for line in reported.get("text", "").split("\n") if " | us-gaap:" in line or " | ifrs-full:" in line), None)
        if line:
            call_tool(ctx, "financial", "save_fact", {"question_id": home["accounting_rules"], "item": "accounting_rules", "text_value": "US GAAP" if "us-gaap:" in line else "IFRS", "page_id": reported["page_id"], "quote": line})
    if added:
        ctx.say("financial", f"Code added {added} reported figures that weren't found by hand")
    return added


def fill_adjusted_ebitda(ctx: "Context") -> int:
    """Code reads the company's adjusted EBITDA from its own reconciliation table, for each year that the researchers missed.

    It decides L1, L3, L4, L13, L16 and L17 when it is published, and it is never in XBRL. A live run without it gave 9.76x instead
    of 6.15x for L3. The year's column is found by the depreciation and net profit that are already stored.
    """
    case, added = ctx.case, 0
    if case.goal not in ("lender", "equity") or case.company_type != "ordinary":
        return 0
    mine = [fact for fact in ctx.store.facts(ctx.case_id) if fact.value is not None and same_company(fact.company, case.company.legal_name) and fact.scope == "group"]
    have = {fact.period_end for fact in mine if fact.item == "adjusted_ebitda"}
    years: dict[tuple[date, date, str], dict[str, set[Decimal]]] = {}
    for fact in mine:
        if fact.item in ("depreciation_amortisation", "net_profit", "income_tax_expense", "interest_expense") and fact.period_start and fact.currency and 350 <= (fact.period_end - fact.period_start).days <= 380 and fact.period_end not in have:
            years.setdefault((fact.period_start, fact.period_end, fact.currency), {}).setdefault(fact.item, set()).add(abs(fact_amount(fact)))
    home = next(rule["id"] for rule in checklist(case.goal) if "adjusted_ebitda" in rule.get("figures", []))
    pages = reconciliation_pages(ctx) if years and home in {question.id for question in ctx.store.questions(ctx.case_id)} else []
    for (start, end, currency), known in sorted(years.items(), key=lambda item: item[0][1], reverse=True):
        for page, row in pages:
            if read := read_by_column(page.text, row, known):
                answer = call_tool(ctx, "financial", "save_fact", {"question_id": home, "item": "adjusted_ebitda", "value": read[0], "currency": currency, "scale": read[1], "period_start": str(start), "period_end": str(end), "page_id": page.id, "quote": row})
                if "fact_id" in answer:
                    added += 1
                    break
    if not _said_yes(ctx, "ebitda_adjustments_published") and any(fact.item == "adjusted_ebitda" for fact in ctx.store.facts(ctx.case_id)) and (table := next(iter(reconciliation_pages(ctx)), None)):
        call_tool(ctx, "financial", "save_fact", {"question_id": home, "item": "ebitda_adjustments_published", "text_value": "yes, the company's own table goes from net income to adjusted EBITDA", "page_id": table[0].id, "quote": table[1]})
    if added:
        ctx.say("financial", "Code read adjusted EBITDA from the company's own reconciliation table")
    return added


def fill_deposits(ctx: "Context") -> int:
    """Code reads a bank's customer deposits at each date from its own reports, for the quarterly change in K7.

    The two dates usually stand in two reports. A live run on ICBC had both open and saved only one. The currency and the scale come
    from a deposit figure that a researcher saved from the same kind of table.
    """
    case, added = ctx.case, 0
    home = next((rule["id"] for rule in checklist(case.goal) if "deposits" in rule.get("bank_figures", [])), None)
    if case.company_type != "bank" or home not in {question.id for question in ctx.store.questions(ctx.case_id)}:
        return 0
    held = [fact for fact in ctx.store.facts(ctx.case_id) if fact.item == "deposits" and fact.value and fact.currency and same_company(fact.company, case.company.legal_name)]
    own = {document.id for document in ctx.store.documents(ctx.case_id) if document.tier in ("A", "B")}
    found = dated_deposits([(page.id, page.text) for page in ctx.store.pages(ctx.case_id) if page.document_id in own]) if held else {}
    for day, (printed, page_id, row) in sorted(found.items(), reverse=True):
        like = next((fact for fact in held if Decimal("0.5") < Decimal(printed.replace(",", "")) / Decimal(fact.value) < 2), None)
        if like is None or day in {fact.period_end for fact in held} or (case.as_of_date - day).days > 500:
            continue
        answer = call_tool(ctx, "financial", "save_fact", {"question_id": home, "item": "deposits", "value": printed, "currency": like.currency, "scale": like.scale, "period_end": str(day), "page_id": page_id, "quote": row})
        added += "fact_id" in answer
    if added:
        ctx.say("financial", f"Code read customer deposits at {added} more date{'s' if added > 1 else ''} from the bank's own reports")
    return added


def fill_bank_notes(ctx: "Context") -> int:
    """Code reads two things that researchers miss in a bank's notes: the fair value of bonds held at cost (K8), and a capital buffer that is about to change (K1)."""
    case, added = ctx.case, 0
    home = next((rule["id"] for rule in checklist(case.goal) if "bonds_at_cost_fair_value" in rule.get("bank_figures", [])), None)
    if case.company_type != "bank" or home not in {question.id for question in ctx.store.questions(ctx.case_id)}:
        return 0
    own = {document.id for document in ctx.store.documents(ctx.case_id) if document.tier in ("A", "B")}
    pages, held = [(page.id, page.text) for page in ctx.store.pages(ctx.case_id) if page.document_id in own], ctx.store.facts(ctx.case_id)
    known = {(fact.item, fact.period_end) for fact in held}
    like = next((fact for item in ("deposits", "cet1_capital", "total_loans", "net_profit") for fact in held if fact.item == item and fact.value and fact.currency and fact.scale != "one"), None)

    def save(**fields: object) -> bool:
        return "fact_id" in call_tool(ctx, "financial", "save_fact", {"question_id": home, **fields})

    for day, (book, fair, page_id, row) in bonds_at_cost(pages).items() if like else ():
        # The same report prints both dates, and all its tables count in one scale.
        if ("bonds_at_cost_fair_value", day) not in known and 0 <= (case.as_of_date - day).days <= 800:
            both = [save(item=item, value=value, currency=like.currency, scale=like.scale, period_end=str(day), page_id=page_id, quote=row) for item, value in (("bonds_at_cost_book_value", book), ("bonds_at_cost_fair_value", fair))]
            added += all(both)
    if not any(fact.item in ("cet1_requirement_next", "capital_buffer_next") for fact in held) and (coming := coming_buffer(pages, case.as_of_date)):
        day, new, now, page_id, passage = coming
        added += save(item="capital_buffer_next", value=new, unit="percent", period_end=str(day), page_id=page_id, quote=passage) and save(item="capital_buffer_now", value=now, unit="percent", page_id=page_id, quote=passage)
    if added:
        ctx.say("financial", "Code read the fair value of bonds held at cost, or a coming change in the bank's capital buffers, from its own reports")
    return added


def fill_exchange_rate(ctx: "Context") -> int:
    """The official rate between the currency of the share price, or of the loan, and that of the accounts, from the open data service of the Hong Kong Monetary Authority.

    Without it a loan in HKD to a company that reports in RMB was never tested against cash flow.
    A rate from an ordinary website is Tier D, so the calculator never used it, and the shares couldn't be compared with the accounts.
    """
    case, rule = ctx.case, config()["exchange_rates"]
    lending = case.goal == "lender" and case.intake.amount is not None
    if not lending and case.goal != "equity" or case.intake.fx_to_reporting_currency:
        return 0
    sources, facts = page_sources(ctx), ctx.store.facts(ctx.case_id)
    strong = [fact for fact in facts if sources[fact.page_id][0].tier != "D" and same_company(fact.company, case.company.legal_name)]
    counted = Counter(currency_code(fact.currency) for fact in strong if fact.value is not None and fact.currency and fact.item in ("revenue", "net_profit", "total_assets", "total_equity", "operating_cash_flow"))
    priced = currency_code(case.intake.currency) if lending else currency_code(case.intake.share_price_currency) if case.intake.share_price else next((currency_code(fact.currency) for fact in facts if fact.item == "share_price" and fact.currency), None)
    theirs = counted.most_common(1)[0][0] if counted else None
    priced = priced or ("HKD" if case.company.stock_code and not lending else None)  # A loan without a currency is taken as one in the currency of the accounts
    if not theirs or not priced or theirs == priced or {theirs, priced} == {"HKD", "USD"}:
        return 0
    day = case.as_of_date if lending else case.intake.share_price_date or case.as_of_date
    if any(fact.item == "fx_rate_closing" and fact.period_end and abs((fact.period_end - day).days) <= 45 for fact in strong):
        return 0
    homes = _homes(ctx)
    home = homes.get("fx_rate_closing") or (homes.get("new_loan_amount") or homes.get("short_term_debt") if lending else None)  # No researcher is asked for it
    wanted = [name for name in (theirs, priced) if name != "HKD"]
    if home is None or any(name not in rule["columns"] for name in wanted):
        return 0
    address = f"{rule['url']}?pagesize=100&sortby=end_of_day&sortorder=desc&choose=end_of_day&from={day - timedelta(days=75)}&to={day}"
    try:
        rows = json.loads(ctx.services.web.fetch(address).content)["result"]["records"]
        row = next(row for row in rows if row["end_of_day"] <= str(day) and all(row.get(rule["columns"][name]) for name in wanted))
    except Stopped:
        raise
    except Exception as error:  # Only a help. Without it the report says that the rate is missing
        ctx.say("goal", f"The official exchange rate couldn't be read ({type(error).__name__})")
        return 0
    lines = [f"1 {name} = {Decimal(str(row[rule['columns'][name]])).quantize(Decimal('0.000001')).normalize():f} HKD" for name in wanted]
    text = "\n".join([f"Hong Kong Monetary Authority, exchange rates in HKD, end of day {row['end_of_day']}", *lines])
    try:
        document = ctx.store.add_document(ctx.case_id, title=f"HKMA exchange rates, {row['end_of_day']}", kind="web_extract", document_type="official_statistics", tier="B", content=text.encode(), pages=[{"text": text}], published_on=None if case.as_of_date >= date.today() else date.fromisoformat(row["end_of_day"]), publisher="hkma.gov.hk", url=address, origin="hkma.gov.hk")
    except DuplicateDocument:
        return 0
    page = ctx.store.pages(ctx.case_id, document.id)[0]
    added = 0
    for name, line in zip(wanted, lines):
        answer = call_tool(ctx, "goal", "save_fact", {"question_id": home, "item": "fx_rate_closing", "value": line.split(" = ")[1].split(" ")[0], "unit": "ratio", "text_value": f"{name}/HKD", "period_end": row["end_of_day"], "page_id": page.id, "quote": line})
        added += "fact_id" in answer
    if added:
        ctx.say("goal", f"Code read the official exchange rate of {row['end_of_day']} from the Hong Kong Monetary Authority")
    return added


def _tie_up(ctx: "Context", loose: dict[str, list[Fact]]) -> None:
    """Sends researchers after the end of each unfinished event, and after the company's own source for facts that rest on news."""
    planned = {question.id for question in ctx.store.questions(ctx.case_id)}

    def send(role: str, facts: list[Fact], focus: str) -> None:
        mine = next((assignment for assignment in ctx.assignments if assignment.researcher == role), None)
        if mine is None:
            if len(ctx.assignments) >= config()["limits"]["researchers_at_once"]:
                return
            mine = Assignment(role, [])
            ctx.assignments.append(mine)
        mine.question_ids = list(dict.fromkeys([*mine.question_ids, *(fact.question_id for fact in facts if fact.question_id in planned)]))[: config()["limits"]["questions_per_assignment"]]
        mine.focus, mine.second_look = f"{mine.focus} {focus}".strip(), True

    said = lambda fact: f'"{(fact.text_value or "")[:260]}"'  # noqa: E731
    parts = []
    if loose["pending"]:
        parts.append(f"These events weren't over when they were last reported. Find out how each one ended by {ctx.case.as_of_date}: completed, approved, refused or withdrawn, on what date, and what it changed, such as the money raised or each large shareholder's new stake. "
                     f"Search in English and Chinese with words such as completed, result, 完成, 发行结果, and prefer the company's own announcement. Save the outcome with its date, or report a gap that names the date of the last report: {'; '.join(said(fact) for fact in loose['pending'])}.")
    if loose["original"]:
        parts.append(f"These facts come from news, but the company published them itself. Find the company's own document and save them again from it: {'; '.join(said(fact) for fact in loose['original'])}.")
    if loose["sale"]:
        sale = loose["sale"][0]
        document = ctx.store.document(ctx.case_id, ctx.store.page(ctx.case_id, sale.page_id).document_id)
        told = f"Shares were sold after the ownership figures that are saved: {said(sale)}. Read document_id {document.id} ({document.title[:80]})."
        send("legal", [fact for fact in ctx.store.facts(ctx.case_id) if fact.unit == "percent" and re.search("sharehold|stake|holding", fact.item)][:1] or [sale], f"{told} Find the list of large shareholders AFTER the sale. Save each one's new stake under the same item name as before, with period_end = the day of the sale.")
        if ctx.case.company_type == "bank":
            home = next((rule["id"] for rule in checklist(ctx.case.goal) if "cet1_capital_raised_after" in rule.get("bank_figures", [])), None)
            send("financial", [sale.model_copy(update={"question_id": home})] if home else [sale], f"{told} Save the net money raised as cet1_capital_raised_after, with period_end = the day of the sale.")
    if parts:
        send("business", [*loose["pending"], *loose["original"]], " ".join(parts))
    if loose["figures"]:
        send("financial", loose["figures"], "These results are saved only from news. Find each one in the company's own report for the same period, and save it from there under the same name. Take total net profit and the shareholders' part as two figures: "
             + "; ".join(f"{plain_name(fact.item)} for {fact.period_start or ''} to {fact.period_end}" for fact in loose["figures"]) + ".")
    ctx.say("supervisor", "Following up on " + " and ".join(words for words, found in (("events that weren't over", loose["pending"]), ("a share sale that changes older figures", loose["sale"]), ("facts that rest on news", [*loose["original"], *loose["figures"]])) if found))


def _waiting(ctx: "Context") -> list[Question]:
    """Round 1 takes every question. Later rounds take what is open, conflicting or missing."""
    questions = ctx.store.questions(ctx.case_id)
    if ctx.round == 1:
        return questions
    return [question for question in relevant_questions(ctx) if question.status in ("open", "conflicting", "not_found", "no_access") or (question.critical and question.status == "single_source")]


def _fill(ctx: "Context", waiting: list[Question]) -> None:
    """Makes sure no question is skipped: anything left over goes to its usual researcher, or to one with room."""
    limits = config()["limits"]
    most = limits["questions_per_assignment"]
    given = {question_id for assignment in ctx.assignments for question_id in assignment.question_ids}
    # Critical questions first, so only a less important one is ever passed to another researcher.
    for question in sorted(waiting, key=lambda question: not question.critical):
        if question.id in given:
            continue
        order = [question.researcher, *(role for role in ROLES if role != question.researcher)]
        for role in order:
            assignment = next((item for item in ctx.assignments if item.researcher == role), None)
            if assignment is None and len(ctx.assignments) < limits["researchers_at_once"]:
                assignment = Assignment(role, [])
                ctx.assignments.append(assignment)
            if assignment is not None and len(assignment.question_ids) < most:
                assignment.question_ids.append(question.id)
                break
        else:
            if ctx.round == 1:  # Thirteen questions for four researchers with three each. In a live run nobody got the one about directors
                fewest = min(ctx.assignments, key=lambda item: (len(item.question_ids), item.researcher != question.researcher))
                fewest.question_ids.append(question.id)


def latest_quarter(as_of: date) -> tuple[date, date]:
    """The last quarter whose results should be out by the cut-off date, about a month after it ends, and the quarter before it."""
    ends = [date(year, month, day) for year in (as_of.year - 1, as_of.year) for month, day in ((3, 31), (6, 30), (9, 30), (12, 31))]
    ends = [date(as_of.year - 2, 12, 31), *ends]
    index = max(index for index, end in enumerate(ends) if (as_of - end).days >= 30)
    return ends[index], ends[index - 1]


def _look_again(ctx: "Context", missing: list[list[str]]) -> None:
    """Sends the financial researcher after the figures that the decision turns on, by name."""
    names = [name for group in missing for name in group]
    homes = [rule["id"] for rule in checklist(ctx.case.goal) if set(names) & set(figures_for(rule, ctx.case.company_type))]
    planned = {question.id for question in ctx.store.questions(ctx.case_id)}
    kinds = figure_names()
    focus = "The decision needs these figures, and none is saved yet. Look for each one by name before anything else: " + "; ".join(" or ".join(f"{name} ({kinds[name]['text']})" for name in group) for group in missing)
    if ["adjusted_ebitda"] in missing:
        focus += ". The company's own table is on page_id " + " or ".join(page.id for page, _ in reconciliation_pages(ctx)[:2])
    if {"latest_quarter_profit", "deposits_prior_quarter"} & set(names):
        now, before = latest_quarter(ctx.case.as_of_date)
        focus += (f". The latest quarter should be the one to {now}. Find the bank's results for it on its own site, in English or Chinese, and save its profit and its deposits at {now}. "
                  f"For the deposits at {before}, open the report for that date if the newer one doesn't show them. If the bank reports only every six months, use its latest half-year and the one before. If it prints profit only since the start of the year, save net_profit for that period and for the one that ended a quarter earlier: code takes the difference")
    mine = next((assignment for assignment in ctx.assignments if assignment.researcher == "financial"), None)
    if mine is None:
        if len(ctx.assignments) >= config()["limits"]["researchers_at_once"]:
            ctx.assignments.pop()
        mine = Assignment("financial", [])
        ctx.assignments.append(mine)
    mine.question_ids = list(dict.fromkeys([*(home for home in homes if home in planned), *mine.question_ids]))[: config()["limits"]["questions_per_assignment"]]
    mine.focus, mine.second_look = f"{focus}. {mine.focus}".strip(), True
    ctx.say("supervisor", f"Looking again for: {', '.join(dict.fromkeys(group[0].replace('_', ' ') for group in missing))}")


def _look_for_figures(ctx: "Context", focus: str, names: list[str], words: str) -> None:
    """Sends the financial researcher after figures that are missing, by name."""
    homes = _homes(ctx)
    mine = next((assignment for assignment in ctx.assignments if assignment.researcher == "financial"), None)
    if mine is None:
        if len(ctx.assignments) >= config()["limits"]["researchers_at_once"]:
            ctx.assignments.pop()
        mine = Assignment("financial", [])
        ctx.assignments.append(mine)
    mine.question_ids = list(dict.fromkeys([*mine.question_ids, *(homes[name] for name in names if name in homes)]))[: config()["limits"]["questions_per_assignment"]]
    mine.focus, mine.second_look = f"{mine.focus} {focus}.".strip(), True
    ctx.say("supervisor", words)


def missing_peers(ctx: "Context") -> int:
    """How many comparable companies still need a P/E, an EV/EBITDA or a price-to-book. Without enough of them there is no second valuation method."""
    if ctx.case.goal != "equity" or "peer_pe" not in _homes(ctx):
        return 0
    facts = ctx.store.facts(ctx.case_id)
    explained = [fact.company for fact in facts if fact.item == "peer_business" and fact.text_value]
    have = {fact.company.casefold() for fact in facts if fact.item.startswith("peer_") and fact.item != "peer_beta" and fact.value is not None and any(similar_company(fact.company, name) for name in explained)}
    return max(0, config()["equity"]["minimum_peers"] - len(have))


def _look_for_peers(ctx: "Context", missing: int) -> None:
    """The goal specialist does only this in round 2. A live run opened pages on two peers, looked up other things again, and saved neither."""
    home = _homes(ctx)["peer_pe"]
    mine = next((assignment for assignment in ctx.assignments if assignment.researcher == "goal"), None)
    if mine is None:
        if len(ctx.assignments) >= config()["limits"]["researchers_at_once"]:
            return
        mine = Assignment("goal", [])
        ctx.assignments.append(mine)
    mine.question_ids, mine.second_look = [home], True
    mine.focus = (f"Do this first, and nothing else before it is done: {missing} more comparable listed companies need a multiple. For each one search its name and stock code with \"P/E TTM EV/EBITDA\", store the best result with fetch_page, and save peer_pe or peer_ev_ebitda at once, only on past earnings and never a forward one, with the peer's name in company, "
                  f"before you search for the next. A search extract is enough for a peer. Choose companies of the same business, save peer_business for each with the words that show what it sells, and use multiples of the last 12 months. Don't look for the share price or older multiples of the company itself. {mine.focus}").strip()
    ctx.say("supervisor", f"Looking for {missing} more comparable companies")


_RATE_WORDS = {"beta": r"\bbeta\b[^\n]{0,60}?\b\d\.\d+", "risk_free_rate": r"(?:10[- ]year|ten[- ]year)[^\n]{0,80}?\b\d\.\d+\s*%", "equity_risk_premium": r"(?:equity|market) risk premium[^\n]{0,80}?\b\d+\.\d+\s*%"}


def seen_rates(ctx: "Context", names: list[str]) -> dict[str, tuple[str, str]]:
    """Where a stored web page already prints a figure that nobody saved: its page ID and words. A beta counts only on a page that is about this company."""
    company, code, seen = ctx.case.company.legal_name, (ctx.case.company.stock_code or "").split(".")[0].lstrip("0"), {}
    for document in ctx.store.documents(ctx.case_id):
        if document.kind == "filing":
            continue
        for page in ctx.store.pages(ctx.case_id, document.id):
            for name in names:
                about = name != "beta" or (code and re.search(rf"(?<!\d)0*{re.escape(code)}(?!\d)", document.title)) or similar_company(document.title, company)
                if name not in seen and about and (match := re.search(_RATE_WORDS[name], page.text, re.I)):
                    seen[name] = (page.id, " ".join(match.group(0).split()))
    return seen


def _look_for_rates(ctx: "Context", names: list[str]) -> None:
    """Sends the goal specialist after what the cost of equity still needs, with the page if one is stored already."""
    homes, kinds, seen = _homes(ctx), figure_names(), seen_rates(ctx, names)
    mine = next((assignment for assignment in ctx.assignments if assignment.researcher == "goal"), None)
    if mine is None:
        if len(ctx.assignments) >= config()["limits"]["researchers_at_once"]:
            ctx.assignments.pop()
        mine = Assignment("goal", [])
        ctx.assignments.append(mine)
    mine.question_ids = list(dict.fromkeys([*mine.question_ids, *(homes[name] for name in names)]))[: config()["limits"]["questions_per_assignment"]]
    shown = "; ".join(f"{name} ({kinds[name]['text']})" + (f", which page_id {seen[name][0]} seems to print: \"{seen[name][1]}\"" if name in seen else "") for name in names)
    mine.focus, mine.second_look = f"{mine.focus} Save these too, because the cost of equity can't be worked out without them: {shown}. Open a page that is named here and save the figure from it at once if it is the right one.".strip(), True
    ctx.say("supervisor", f"Looking for what the cost of equity needs: {', '.join(name.replace('_', ' ') for name in names)}")


def _figures_for(ctx: "Context", question_ids: list[str]) -> dict[str, str]:
    kinds = figure_names()
    wanted = [name for rule in checklist(ctx.case.goal) if rule["id"] in question_ids for name in figures_for(rule, ctx.case.company_type)]
    by_hand = {"share_price", "fx_rate_closing"} if ctx.case.goal == "equity" else set()  # The user gives the price, and code reads the official rate
    return {name: f"{kinds[name]['text']} ({kinds[name]['kind']})" for name in dict.fromkeys(wanted) if name not in by_hand}


def _research(ctx: "Context", assignment: Assignment) -> None:
    """One researcher's work. It always says once that it started and once that it finished, however it ends."""
    role, name = assignment.researcher, NAMES[assignment.researcher]
    questions = {question.id: question for question in ctx.store.questions(ctx.case_id)}
    mine = [questions[question_id] for question_id in assignment.question_ids if question_id in questions]
    ctx.say(role, f"{name} started on {', '.join(question.id for question in mine)}", "started")
    ending = f"{name} finished"
    try:
        parts = shared_out(ctx, assignment)
        with ThreadPoolExecutor(len(parts), thread_name_prefix=f"researcher-{role}") as pool:
            for job in [pool.submit(_answer_part, ctx.child(), part, mine) for part in parts]:
                job.result()
        confirm_early(ctx, role)
    except Stopped:
        ending = f"{name} was stopped"
        raise
    finally:
        ctx.say(role, ending, "finished")


def shared_out(ctx: "Context", assignment: Assignment) -> list[Assignment]:
    """Three or more questions of round 1 go to two researchers of the same kind, who work at the same time. The one that needs the most figures stands alone.

    One researcher took all of its five minutes for three questions, one after another, and ran out of steps with figures still missing. Each half now has its own steps and time.
    """
    asked = assignment.question_ids
    if ctx.round > 1 or len(asked) < config()["limits"]["questions_to_share_out"]:
        return [assignment]
    heavy = max(asked, key=lambda question_id: len(_figures_for(ctx, [question_id])))
    return [replace(assignment, question_ids=part, shared=True) for part in ([heavy], [question_id for question_id in asked if question_id != heavy])]


def _answer_part(ctx: "Context", assignment: Assignment, questions: list[Question]) -> None:
    mine = [question for question in questions if question.id in assignment.question_ids]
    ctx.working_on = [question.id for question in mine]
    _look_for_answers(ctx, assignment, mine)


def _steps_for(ctx: "Context", assignment: Assignment) -> str:
    """Which limit of the settings holds for this work."""
    if ctx.round == 1:
        return "shared_researcher_steps" if assignment.shared else "researcher_steps"
    priced = ctx.round == 2 and ctx.case.goal == "equity" and "peer_pe" in _figures_for(ctx, assignment.question_ids)
    return "valuation_steps" if priced else "second_look_steps" if assignment.second_look else "follow_up_steps"


def _look_for_answers(ctx: "Context", assignment: Assignment, mine: list[Question]) -> None:
    role, name = assignment.researcher, NAMES[assignment.researcher]
    facts = ctx.store.facts(ctx.case_id)
    rare = figure_names()
    claims = claims_to_test(ctx) if role in ("legal", "goal") else []
    user = as_json({**case_facts(ctx), "round": ctx.round, "your_questions": [{"id": question.id, "text": question.text} for question in mine], "focus": assignment.focus or None, "figure_names": _figures_for(ctx, assignment.question_ids),
                    "warning_event_codes": warning_codes(ctx), **({"claims_to_test": claims} if claims else {}), "stored_documents": [{"document_id": document.id, "title": document.title, "type": document.document_type, "tier": document.tier, "published_on": document.published_on} for document in ctx.store.documents(ctx.case_id)],
                    "figures": figure_table(ctx, list(_figures_for(ctx, assignment.question_ids))),
                    "other_facts_saved": [{"item": fact.item, "words": (fact.text_value or fact.value or "")[:160]} for fact in facts if fact.question_id in assignment.question_ids and fact.item not in rare][:60]})

    def answered() -> set[str]:
        return {fact.question_id for fact in ctx.store.facts(ctx.case_id)} | {gap.question_id for gap in ctx.store.gaps(ctx.case_id)} | {claim.question_id for claim in ctx.store.claims(ctx.case_id)}

    wanted, reminded = [name for name in _figures_for(ctx, assignment.question_ids) if not rare[name].get("rare")], []

    def unfinished() -> str | None:
        """One reminder with the exact figures that are missing. After that the agent may stop."""
        saved = {fact.item for fact in ctx.store.facts(ctx.case_id)} | {gap.item for gap in ctx.store.gaps(ctx.case_id)}
        missing = [item for item in wanted if item not in saved]
        still_open = [question.id for question in mine if question.id not in answered()]
        if reminded or not (missing or still_open):
            return None
        reminded.append(True)
        printed = "".join(f" Page_id {page_id} seems to print {name}: \"{words}\"." for name, (page_id, words) in seen_rates(ctx, [name for name in missing if name in _RATE_WORDS]).items())
        return f"Not finished yet. Questions without a fact or gap: {', '.join(still_open) or 'none'}. Figures not saved yet: {', '.join(missing) or 'none'}. Save the ones you can find, report one gap for the rest, then answer done.{printed}"

    def halfway() -> str | None:
        """In a live run, a researcher read 40 pages and ran out of time with nothing saved."""
        empty = [question.id for question in mine if question.id not in answered()]
        if not empty and "peer_pe" in wanted and ctx.round > 1 and (left := missing_peers(ctx)):
            return f"Half of your time is used, and {left} more peers are needed. Save the multiple of every peer that you have already seen now, with its page and quote. Then look for the next one."
        return f"Half of your time is used, and nothing is saved for {', '.join(empty)}. Save what you have already read about them now, with its page and quote. Then go on." if empty else None

    try:
        # The agent says when it is done. Having one fact for each question isn't enough to stop early.
        run_agent(ctx, role, "research", prompt(f"researcher_{role}"), user, steps=config()["limits"][_steps_for(ctx, assignment)], finished=lambda: False, name=f"researcher_{role}", minutes=config()["limits"]["shared_round_minutes" if assignment.shared else "round_minutes"],
                  unfinished=unfinished, halfway=halfway)
    except Stopped:
        raise
    except ModelFailed as error:
        ctx.say(role, f"{name} stopped early: {error}")
    except Exception as error:  # One researcher failing never ends the run (TECH_SPEC section 10)
        ctx.say(role, f"{name} stopped early ({type(error).__name__})")
    for question in mine:
        if question.id not in answered():
            ctx.store.add_gap(ctx.case_id, question_id=question.id, item=question.text[:200], reason="limit_reached", tried=[f"{name}, round {ctx.round}"], request="Provide a document that answers this question")


def close_open_questions(ctx: "Context") -> None:
    """Whatever is still open when research ends becomes a gap with the reason limit_reached."""
    gaps = {gap.question_id for gap in ctx.store.gaps(ctx.case_id)}
    for question in ctx.store.questions(ctx.case_id):
        if question.status == "open" and question.id not in gaps:
            ctx.store.add_gap(ctx.case_id, question_id=question.id, item=question.text[:200], reason="limit_reached", tried=[f"{ctx.round - 1} research rounds"], request="Provide a document that answers this question")
