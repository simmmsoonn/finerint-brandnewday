"""How every tool is called: checked arguments, only the agent's own tools, one more try if a service fails, and a log entry."""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from urllib.parse import urlsplit
from typing import TYPE_CHECKING, Annotated, Any, Callable

from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError

from ..data.encryption import KeyDropped
from ..data.net import Blocked, QuotaUsed, ServiceError
from ..data.quotes import find_quote
from ..data.store import NotFound, Refused
from ..settings import checklist, figures_for

if TYPE_CHECKING:
    from ..agents.context import Context


log = logging.getLogger("finerint")


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


def clipped(most: int) -> Any:
    """Text for an explanation, shortened between two words if it is too long. Refusing it would cost a turn and change nothing. Never used for quotes, facts or claims."""
    def cut(value: Any) -> Any:
        return value if not isinstance(value, str) or len(value) <= most else value[: most - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    return Annotated[str, BeforeValidator(cut)]


class ToolProblem(Exception):
    """The tool refuses this call. The agent sees the message and can correct itself."""


@dataclass(frozen=True)
class Tool:
    name: str
    text: str
    arguments: type[Arguments]
    run: Callable[["Context", str, Any], Any]

    def schema(self) -> dict[str, Any]:
        """The OpenAI-style description the model sees."""
        parameters = self.arguments.model_json_schema()
        parameters.pop("title", None)
        parameters.pop("description", None)
        return {"type": "function", "function": {"name": self.name, "description": self.text, "parameters": parameters}}


TOOLS: dict[str, Tool] = {}


def tool(name: str, text: str, arguments: type[Arguments]) -> Callable:
    def add(run: Callable) -> Callable:
        TOOLS[name] = Tool(name, text, arguments, run)
        return run
    return add


_RESEARCH = ("search_documents", "read_page", "web_search", "fetch_page", "save_fact", "report_gap")
# PRD 7.6. Only researchers can reach the web, and no agent can change a ratio, a severity level or a tier.
AGENT_TOOLS: dict[str, tuple[str, ...]] = {
    "intake": ("find_company", "search_documents", "read_page", "save_plan"),
    "supervisor": ("get_progress", "assign_research", "finish_research"),
    "financial": (*_RESEARCH, "edgar_search", "edgar_figures"),
    "legal": (*_RESEARCH, "edgar_search", "find_company", "label_claim"),
    "business": _RESEARCH,
    "goal": (*_RESEARCH, "edgar_search", "edgar_figures", "save_claim"),
    "updater": ("search_documents", "read_page", "save_fact", "label_claim", "report_gap"),  # Reads files that were added to a finished report
    "cross_checker": ("list_facts", "read_page", "compare_facts", "log_conflict", "label_claim", "set_question_status", "report_gap"),
    "decision": ("read_page", "submit_decision"),
    "writer": ("submit_section", "create_chart"),
    "citation_checker": ("read_page", "mark_citation"),
}


def tools_for(agent: str) -> list[Tool]:
    return [TOOLS[name] for name in AGENT_TOOLS[agent]]


def _plain(error: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(part) for part in item['loc']) or 'input'}: {item['msg']}" for item in error.errors()[:4])


def call_tool(ctx: "Context", agent: str, name: str, raw: str | dict[str, Any]) -> dict[str, Any]:
    """Runs one tool for one agent. Always returns an answer the model can read, and always logs the call."""
    ctx.check_stop()
    started, error, wrong = time.monotonic(), None, None
    result: dict[str, Any]
    given: Any = raw
    ctx.hide_new_uploads()
    record = ctx.trace.tool_start(agent, name, raw)
    try:
        if name not in AGENT_TOOLS[agent]:
            raise ToolProblem(f"The {agent} agent doesn't have a tool called {name}")
        try:
            given = json.loads(raw or "{}") if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            raise ToolProblem("The arguments weren't valid JSON. Send them again") from None
        chosen = TOOLS[name]
        if isinstance(given, dict) and name in ("save_fact", "report_gap") and not given.get("question_id") and (home := _home(ctx, given.get("item"))):
            given = {**given, "question_id": home}
        if isinstance(given, dict) and name == "save_fact" and not given.get("page_id") and (place := _only_page(ctx, given.get("quote"))):
            given = {**given, "page_id": place}
        arguments = chosen.arguments(**given) if isinstance(given, dict) else chosen.arguments()
        try:
            result = chosen.run(ctx, agent, arguments)
        except QuotaUsed:
            raise
        except ServiceError:
            time.sleep(1)
            result = chosen.run(ctx, agent, arguments)  # Once more, then a gap
    except ValidationError as problem:
        error, wrong = _plain(problem), problem
        result = {"error": error}
    except (ToolProblem, Refused, Blocked) as problem:
        error, wrong = str(problem), problem
        result = {"error": error}
    except NotFound as problem:
        error, wrong = f"{problem}", problem
        result = {"error": f"{error}. Use an ID from this case"}
    except QuotaUsed as problem:
        error, wrong = str(problem), problem
        result = {"error": f"{error}. Don't search the web again. Use stored documents, or pages whose address you know"}
        if _record_gap(ctx, agent, name, given, error, item="Web search for news and newer documents", request="Run this case again when the search service has credits, or upload the latest results and announcements"):
            ctx.say("system", f"{error}. This run goes on with the documents it has")
    except ServiceError as problem:
        error, wrong = str(problem), problem
        result = {"error": f"{error}. It was tried twice. Use another source, or report a gap"}
        _record_gap(ctx, agent, name, given, error)
    except BaseException as problem:
        from ..agents.context import Stopped  # Here, because that module needs the tools first
        if not isinstance(problem, Exception) or isinstance(problem, (KeyDropped, Stopped)) or ctx.stop.is_set():  # The run itself is ending
            ctx.trace.tool_end(record, {"error": type(problem).__name__}, problem, given)
            raise
        # A fault in the tool, such as a page that can't be parsed. One page must never cost the whole run
        log.error("tool %s failed: %s", name, type(problem).__name__)  # Never the message: it could hold document text
        error, wrong = f"{name} had an unexpected problem ({type(problem).__name__})", problem
        result = {"error": f"{error}. Use another page or source, or report a gap"}
    ctx.trace.tool_end(record, result, wrong, given)
    ctx.store.log_call(ctx.case_id, ctx.run_id, agent=agent, tool=name, input=given, result=_short(result), error=error, milliseconds=int((time.monotonic() - started) * 1000))
    return result


def _home(ctx: "Context", item: Any) -> str | None:
    """The question that a researcher forgot to name: their only question, or the first of theirs that needs this figure, or else the first of the plan that does.

    The checklist says which question a figure is for, so this is no guess. In live runs up to 15 complete figures in a row were refused for it, and each one cost a turn."""
    if len(ctx.working_on) < 2:
        return ctx.working_on[0] if ctx.working_on else None
    case = ctx.case
    planned = {question.id for question in ctx.store.questions(ctx.case_id)}
    for kind in dict.fromkeys([case.company_type, "ordinary"]):  # A bank has an operating cash flow too, although its own list doesn't ask for it
        homes = [rule["id"] for rule in checklist(case.goal) if rule["id"] in planned and item in figures_for(rule, kind)]
        if homes:
            return next((home for home in homes if home in ctx.working_on), homes[0])
    return None


def _only_page(ctx: "Context", quote: Any) -> str | None:
    """The page that an agent forgot to name, if its exact quote stands on one stored page and no other."""
    if not isinstance(quote, str) or len(quote.strip()) < 12:
        return None
    longest, found = max(re.findall(r"[^\s|]+", quote), key=len, default=""), []
    for page in ctx.store.pages(ctx.case_id):
        if longest in page.text and find_quote(page.text, quote) is not None:
            found.append(page.id)
            if len(found) > 1:
                return None
    return found[0] if found else None


def _record_gap(ctx: "Context", agent: str, name: str, given: Any, error: str, item: str | None = None, request: str = "Try this source again later, or upload the document") -> bool:
    """One gap for each source and problem, however often it was tried. True if it is new."""
    question = given.get("question_id") if isinstance(given, dict) else None
    known = [item.id for item in ctx.store.questions(ctx.case_id)]
    if item is None:  # In words that a reader of the report understands
        site = urlsplit(str(given.get("url") or "")).hostname if isinstance(given, dict) else None
        item = f"A page of {site}" if site else f"An answer of {name.replace('_', ' ')}"
    if not known or any(gap.item == item and gap.tried == [error] for gap in ctx.store.gaps(ctx.case_id)):
        return False
    ctx.store.add_gap(ctx.case_id, question_id=question if question in known else known[0], item=item, reason="error", tried=[error], request=request)
    return True


def _short(value: Any) -> Any:
    text = json.dumps(value, ensure_ascii=False, default=str)
    return value if len(text) < 4000 else {"shortened": re.sub(r"data:image/[^\"]+", "[image]", text)[:4000]}
