"""Stage researching: the Supervisor assigns questions, and up to four researchers work at once."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from ..rules.figures import fact_amount, same_company
from ..schemas import Fact, Question
from ..settings import checklist, config, event_rules, figure_names, figures_for
from ..tools import call_tool
from ..tools.own_site import find_website, import_own_reports
from ..tools.records import bonds_at_cost, coming_buffer, dated_deposits, dated_ratios, page_sources, read_by_column
from ..tools.research import reportable_figures
from ..tools.statements import adjusted_ebitda, statement_figures
from .checking import loose_ends, missing_key_figures, plain_name, reconciliation_pages, relevant_questions
from .common import as_json, case_facts, prompt
from .context import Assignment, Stopped
from .models import ModelFailed, run_agent

if TYPE_CHECKING:
    from .context import Context

ROLES = ("financial", "legal", "goal", "business")
NAMES = {"financial": "Financial researcher", "legal": "Legal and ownership researcher", "business": "Business and news researcher", "goal": "Goal specialist"}


def run_research(ctx: "Context") -> bool:
    """One round. Returns False if there is nothing left to research."""
    limits = config()["limits"]
    ctx.assignments, ctx.finished_reason = [], None
    waiting, missing = _waiting(ctx), missing_key_figures(ctx) if ctx.round == 2 else []
    loose = loose_ends(ctx) if ctx.round == 2 else {}
    if ctx.round > limits["research_rounds"] or ctx.out_of_time() or not (waiting or missing or any(loose.values())):
        close_open_questions(ctx)
        return False
    if ctx.round == 1:
        bring_own_reports(ctx)
    ctx.say("supervisor", f"Research round {ctx.round} of {limits['research_rounds']}", "started")
    done = lambda: bool(ctx.finished_reason) or len(ctx.assignments) >= limits["researchers_at_once"]  # noqa: E731
    try:
        if waiting:
            run_agent(ctx, "supervisor", "check", prompt("supervisor"), as_json({**case_facts(ctx), "round": ctx.round}), steps=limits["supervisor_steps"], finished=done,
                      unfinished=lambda: None if ctx.assignments else "Assign research to the free researchers. If nothing useful is left, call finish_research.")
    except ModelFailed as error:
        ctx.say("supervisor", f"{error}. Questions go to their usual researchers")
    if ctx.finished_reason and ctx.round > 1 and not missing and not any(loose.values()):
        ctx.say("supervisor", ctx.finished_reason, "finished")
        close_open_questions(ctx)
        return False
    if not ctx.finished_reason:
        _fill(ctx, waiting if ctx.round == 1 else [question for question in waiting if question.critical] if not ctx.assignments else [])
    if missing:
        _look_again(ctx, missing)
    if any(loose.values()):
        _tie_up(ctx, loose)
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
        try:
            if ctx.round == 1:
                fill_reported_figures(ctx)
            fill_statements(ctx)
            fill_adjusted_ebitda(ctx)
            fill_deposits(ctx)
            fill_bank_notes(ctx)
            fill_bank_ratios(ctx)
        except Stopped:
            raise
        except Exception as error:  # A safety net must never end a run
            ctx.say("financial", f"Reported figures couldn't be added by code ({type(error).__name__})")
    return True


def bring_own_reports(ctx: "Context") -> None:
    """Before round 1, code stores the newest reports from the company's own website. A company that files with the SEC has them there."""
    if ctx.case.company.cik:
        return
    try:
        if not ctx.case.company.website and (site := find_website(ctx)):  # The person chose another company on the approval screen
            ctx.store.update_case(ctx.case_id, company=ctx.case.company.model_copy(update={"website": site}))
        stored, unread = import_own_reports(ctx)
        if stored:
            ctx.say("financial", f"Code found {' and '.join(document.title for document in stored)} on the company's own website")
        own = [document for document in ctx.store.documents(ctx.case_id) if document.tier in ("A", "B") and document.kind != "figures"]
        if unread or not (stored or own):
            wanted = " and ".join(unread) if unread else "the newest annual report and interim report"
            why = "The site that holds them doesn't allow automatic reading" if unread else "The company's own reports couldn't be found or read automatically"
            ctx.say("financial", f"{why}. Upload {wanted} for a full result")
            home = _homes(ctx).get("net_profit") or next((question.id for question in ctx.store.questions(ctx.case_id)), None)
            if home and ctx.case.company.listed_on_hkex:
                ctx.store.add_gap(ctx.case_id, question_id=home, item="The company's own annual and interim report", reason="no_access", tried=["The company's own website"], request=f"Upload {wanted}")
    except Stopped:
        raise
    except Exception as error:  # Only a head start. The researchers look for themselves too
        ctx.say("financial", f"The company's own reports couldn't be fetched by code ({type(error).__name__})")


def _homes(ctx: "Context") -> dict[str, str]:
    """Figure name -> the question it belongs to, for the questions of this plan."""
    planned, homes = {question.id for question in ctx.store.questions(ctx.case_id)}, {}
    for rule in checklist(ctx.case.goal):
        for name in figures_for(rule, ctx.case.company_type) if rule["id"] in planned else ():
            homes.setdefault(name, rule["id"])
    return homes


def _own_documents(ctx: "Context") -> dict[str, list[tuple[str, str]]]:
    """The pages of each report that is the company's own, by document. pages: (page ID, text)."""
    own = {document.id for document in ctx.store.documents(ctx.case_id) if document.tier in ("A", "B") and document.kind != "figures"}
    grouped: dict[str, list[tuple[str, str]]] = {document_id: [] for document_id in own}
    for page in ctx.store.pages(ctx.case_id):
        if page.document_id in own:
            grouped[page.document_id].append((page.id, page.text))
    return grouped


def fill_statements(ctx: "Context") -> int:
    """Code reads the standard lines from the company's own PDF statements, as fill_reported_figures does with SEC data. It only adds what is missing."""
    case, added = ctx.case, 0
    if case.company_type != "ordinary" or case.company.cik:
        return 0
    homes, ranks = _homes(ctx), {document.id: document.tier for document in ctx.store.documents(ctx.case_id)}
    sources = page_sources(ctx)
    good = {(fact.item, fact.period_end, bool(fact.period_start)) for fact in ctx.store.facts(ctx.case_id) if fact.value is not None and same_company(fact.company, case.company.legal_name) and fact.scope == "group" and sources[fact.page_id][0].tier in ("A", "B")}
    for document_id, pages in sorted(_own_documents(ctx).items(), key=lambda item: ranks[item[0]]):
        lines = [*statement_figures(pages), *adjusted_ebitda(pages)]
        for line in lines:
            if line.item not in homes or (line.item, line.end, bool(line.start)) in good or line.end > case.as_of_date or (case.as_of_date - line.end).days > 1200:
                continue
            if line.sum:  # The total isn't printed, so the tool would refuse it. The rows and the sum are kept with it
                ctx.store.add_fact(ctx.case_id, question_id=homes[line.item], company=case.company.legal_name, scope="group", item=line.item, value=line.value, text_value=f"Code added up the rows of the statement: {line.sum}",
                                   unit="currency", currency=line.currency, scale=line.scale, period_start=line.start, period_end=line.end, page_id=line.page_id, quote=line.row, saved_by="code")
                added += 1
                good.add((line.item, line.end, True))
                continue
            answer = call_tool(ctx, "financial", "save_fact", {"question_id": homes[line.item], "item": line.item, "value": line.value, "currency": line.currency, "scale": line.scale, "period_start": str(line.start) if line.start else None, "period_end": str(line.end), "page_id": line.page_id, "quote": line.row})
            if "fact_id" in answer:
                added += 1
                good.add((line.item, line.end, bool(line.start)))
        bridge = next((line for line in lines if line.item == "adjusted_ebitda"), None)
        if bridge and "ebitda_adjustments_published" in homes and not _said_yes(ctx, "ebitda_adjustments_published"):
            call_tool(ctx, "financial", "save_fact", {"question_id": homes["ebitda_adjustments_published"], "item": "ebitda_adjustments_published", "text_value": "yes, the company's own table goes from its profit to adjusted EBITDA", "page_id": bridge.page_id, "quote": bridge.row})
    if added:
        ctx.say("financial", f"Code read {added} figures from the company's own financial statements")
    return added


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


def _figures_for(ctx: "Context", question_ids: list[str]) -> dict[str, str]:
    kinds = figure_names()
    wanted = [name for rule in checklist(ctx.case.goal) if rule["id"] in question_ids for name in figures_for(rule, ctx.case.company_type)]
    return {name: f"{kinds[name]['text']} ({kinds[name]['kind']})" for name in dict.fromkeys(wanted)}


def _research(ctx: "Context", assignment: Assignment) -> None:
    """One researcher's work. It always says once that it started and once that it finished, however it ends."""
    role, name = assignment.researcher, NAMES[assignment.researcher]
    questions = {question.id: question for question in ctx.store.questions(ctx.case_id)}
    mine = [questions[question_id] for question_id in assignment.question_ids if question_id in questions]
    ctx.say(role, f"{name} started on {', '.join(question.id for question in mine)}", "started")
    ctx.working_on = [question.id for question in mine]
    ending = f"{name} finished"
    try:
        _look_for_answers(ctx, assignment, mine)
    except Stopped:
        ending = f"{name} was stopped"
        raise
    finally:
        ctx.say(role, ending, "finished")


def _look_for_answers(ctx: "Context", assignment: Assignment, mine: list[Question]) -> None:
    role, name = assignment.researcher, NAMES[assignment.researcher]
    facts = ctx.store.facts(ctx.case_id)
    events = {code: rule["text"] for code, rule in event_rules().items() if ctx.case.goal in rule.get("goals", [ctx.case.goal])} if role in ("legal", "business") else {}
    user = as_json({**case_facts(ctx), "round": ctx.round, "your_questions": [{"id": question.id, "text": question.text} for question in mine], "focus": assignment.focus or None, "figure_names": _figures_for(ctx, assignment.question_ids),
                    "warning_event_codes": events or None, "stored_documents": [{"document_id": document.id, "title": document.title, "type": document.document_type, "tier": document.tier, "published_on": document.published_on} for document in ctx.store.documents(ctx.case_id)],
                    "already_saved": sorted({f"{fact.item} ({fact.period_end or 'no date'})" for fact in facts if fact.question_id in assignment.question_ids})})

    def answered() -> set[str]:
        return {fact.question_id for fact in ctx.store.facts(ctx.case_id)} | {gap.question_id for gap in ctx.store.gaps(ctx.case_id)} | {claim.question_id for claim in ctx.store.claims(ctx.case_id)}

    rare = figure_names()
    wanted, reminded = [name for name in _figures_for(ctx, assignment.question_ids) if not rare[name].get("rare")], []

    def unfinished() -> str | None:
        """One reminder with the exact figures that are missing. After that the agent may stop."""
        saved = {fact.item for fact in ctx.store.facts(ctx.case_id)} | {gap.item for gap in ctx.store.gaps(ctx.case_id)}
        missing = [item for item in wanted if item not in saved]
        still_open = [question.id for question in mine if question.id not in answered()]
        if reminded or not (missing or still_open):
            return None
        reminded.append(True)
        return f"Not finished yet. Questions without a fact or gap: {', '.join(still_open) or 'none'}. Figures not saved yet: {', '.join(missing) or 'none'}. Save the ones you can find, report one gap for the rest, then answer done."

    def halfway() -> str | None:
        """In a live run, a researcher read 40 pages and ran out of time with nothing saved."""
        empty = [question.id for question in mine if question.id not in answered()]
        return f"Half of your time is used, and nothing is saved for {', '.join(empty)}. Save what you have already read about them now, with its page and quote. Then go on." if empty else None

    try:
        # The agent says when it is done. Having one fact for each question isn't enough to stop early.
        run_agent(ctx, role, "research", prompt(f"researcher_{role}"), user, steps=config()["limits"]["researcher_steps" if ctx.round == 1 else "second_look_steps" if assignment.second_look else "follow_up_steps"], finished=lambda: False, name=f"researcher_{role}", minutes=config()["limits"]["round_minutes"],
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
