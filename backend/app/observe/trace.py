"""Writes down everything a run does, to its own local file and to Langfuse. For internal evaluation only.

Agents call these methods and never see where the lines go. A Context without a run has QUIET, which does nothing.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Iterator

from ..settings import config, secrets
from . import langfuse_sink
from .clean import UPLOADED, Cleaner, cited
from .jsonl import JsonlFile, path_for, read
from .langfuse_sink import LangfuseRun, usage_details
from .settings import ObserveSettings, observe_settings

if TYPE_CHECKING:
    from ..agents.context import Context

log = logging.getLogger("finerint")
def thinking_of(options: dict[str, Any]) -> str:
    """How much the model may think on this call, in one word. Without a setting the model chooses itself, and a trace that showed nothing looked like a mistake."""
    return "off" if options.get("enable_thinking") is False else str(options.get("reasoning_effort") or "model default")


KINDS = ("input", "output", "total", "reasoning", "cached")
READER = "reader"  # Copies scanned uploads into text, so nothing it says may be written down


def tokens_of(usage: Any) -> dict[str, int]:
    """The token counts of one answer, as the platform gives them. Input holds the cached ones, and output the reasoning ones."""
    if usage is None:
        return {"input": 0, "output": 0, "total": 0}
    read_one = lambda item, name: (item.get(name) if isinstance(item, dict) else getattr(item, name, None)) or 0  # noqa: E731
    given, made = read_one(usage, "prompt_tokens"), read_one(usage, "completion_tokens")
    found = {"input": given, "output": made, "total": read_one(usage, "total_tokens") or given + made}
    reasoning = read_one(read_one(usage, "completion_tokens_details") or {}, "reasoning_tokens")
    cached = read_one(read_one(usage, "prompt_tokens_details") or {}, "cached_tokens")
    return {**found, **({"reasoning": reasoning} if reasoning else {}), **({"cached": cached} if cached else {})}


@dataclass
class Scope:
    """A graph step or an agent at work, and what it used so far."""
    trace: "Trace"
    name: str
    span: Any = None
    turns: int = 0
    tools: int = 0
    wrong: int = 0  # Tool calls that were refused or failed
    tokens: dict[str, int] = field(default_factory=lambda: defaultdict(int))


_scope: ContextVar[Scope | None] = ContextVar("agent_at_work", default=None)


class Open:
    """One model call or tool call that is under way."""

    def __init__(self, trace: "Trace", line: dict[str, Any], span: Any, scope: Scope | None):
        self.trace, self.line, self.span, self.scope, self.began = trace, line, span, scope, time.monotonic()

    @property
    def seconds(self) -> float:
        return round(time.monotonic() - self.began, 3)


class Trace:
    def __init__(self, *, file: JsonlFile | None, langfuse: LangfuseRun | None, cleaner: Cleaner, settings: ObserveSettings, about: dict[str, Any]):
        self._file, self._langfuse, self.clean, self._settings, self._about = file, langfuse, cleaner, settings, about
        self._lock, self._began, self._number = threading.Lock(), time.monotonic(), 0
        self._agents: dict[str, dict[str, Any]] = defaultdict(lambda: defaultdict(int))
        self._tools: dict[str, int] = defaultdict(int)
        self._tool_errors: dict[str, int] = defaultdict(int)
        self._setups: dict[str, set[tuple[str, str]]] = defaultdict(set)  # The models and thinking levels each agent really used
        self._root: Any = None
        self._node: Scope | None = None
        self._earlier = 0.0  # Seconds of the parts before a pause
        self.path = file.path if file else None

    def hide(self, pages: dict[str, str]) -> None:
        """Pages of a file that was uploaded after the run began."""
        self.clean.add(pages)

    # ---------------------------------------------------------------- lines
    def _write(self, event: str, **fields: Any) -> None:
        if self._file is None:
            return
        with self._lock:
            self._number += 1
            number = self._number
        node = self._node.name if self._node and "node" not in fields else None
        self._file.write({"time": datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z"), "event": event, "seq": number, "run_id": self._about["run_id"], **({"node": node} if node else {}), **{name: value for name, value in fields.items() if value is not None}})

    def _safe(self, value: Any, most: int = 300) -> Any:
        """For the local file: shortened, or whole if EVAL_LOG_FULL is on."""
        return self.clean.value(value, most=None, items=None, depth=12) if self._settings.log_full else self.clean.value(value, most=most)

    def _words(self, value: Any, most: int = 2000) -> Any:
        """For Langfuse: None unless LANGFUSE_SEND_CONTENT is on, because it is a service outside this computer."""
        return self.clean.value(value, most=most) if self._settings.langfuse_content else None

    @property
    def _parent(self) -> Any:
        scope = _scope.get()
        if scope is not None and scope.trace is self:
            return scope.span
        return self._node.span if self._node else self._root

    def _start_span(self, name: str, as_type: str, parent: Any = None, **fields: Any) -> Any:
        return self._langfuse.start(parent if parent is not None else self._parent, name, as_type, **{key: value for key, value in fields.items() if value is not None}) if self._langfuse else None

    def _end_span(self, span: Any, **fields: Any) -> None:
        if self._langfuse:
            self._langfuse.end(span, **{key: value for key, value in fields.items() if value is not None})

    # ---------------------------------------------------------------- the run
    def run_start(self, **fields: Any) -> None:
        """Also adds up what the parts before a pause or a restart used, from the same file."""
        earlier = read(self.path) if self.path else []
        for line in earlier:
            if line.get("event") in ("llm", "llm_error"):
                self._count(line.get("agent", ""), line.get("tokens") or {}, line.get("seconds", 0), failed=line["event"] == "llm_error")
                self._setups[line.get("agent", "")].add((line.get("model", ""), (line.get("settings") or {}).get("reasoning") or thinking_of(line.get("settings") or {})))
            elif line.get("event") in ("tool", "tool_error"):
                self._count_tool(line.get("agent", ""), line.get("tool", ""), failed=line["event"] == "tool_error")
        self._number = max((line.get("seq", 0) for line in earlier), default=0)
        self._earlier = sum(line.get("part_seconds", 0) for line in earlier if line.get("event") in ("run_pause", "run_end"))
        self._write("run_resume" if earlier else "run_start", **self._about, **self._safe(fields, most=2000))
        if self._langfuse:
            self._root = self._langfuse.start(None, f"{self._about['goal']} {self._about['kind']}{' (continued)' if earlier else ''}", "agent", metadata={"models": fields.get("models"), "rule_version": fields.get("rule_version"), "uploads": len(fields.get("uploaded_documents") or [])}, **({"input": words} if (words := self._words(fields.get("request"))) else {}))

    def run_end(self, status: str, reason: str | None = None, error_type: str | None = None) -> None:
        """status: completed, paused (it waits for the user's approval), stopped, out_of_scope or failed."""
        part = round(time.monotonic() - self._began, 3)
        with self._lock:
            agents = {name: {key: round(value, 3) if isinstance(value, float) else value for key, value in used.items()} for name, used in sorted(self._agents.items())}
            tools, wrong = dict(sorted(self._tools.items())), {name: count for name, count in sorted(self._tool_errors.items()) if count}
            setups = {name: [{"model": model, "reasoning": reasoning} for model, reasoning in sorted(used)] for name, used in sorted(self._setups.items())}
        total = {kind: sum(used.get(kind, 0) for used in agents.values()) for kind in KINDS}
        fields = {"status": status, "reason": self.clean.text(reason) if reason else None, "error_type": error_type, "seconds": round(self._earlier + part, 3), "part_seconds": part, "tokens": total, "tokens_by_agent": agents, "llm_calls": sum(used.get("llm_calls", 0) for used in agents.values()),
                  "llm_errors": sum(used.get("llm_errors", 0) for used in agents.values()), "tool_calls": sum(tools.values()), "tool_errors": sum(used.get("tool_errors", 0) for used in agents.values()), "tool_calls_by_name": tools, "tool_errors_by_name": wrong, "models_by_agent": setups}
        self._write("run_pause" if status == "paused" else "run_end", **fields)
        bad = status == "failed"
        self._end_span(self._root, output={name: fields[name] for name in ("status", "seconds", "llm_calls", "llm_errors", "tool_calls", "tool_errors")}, metadata={"tokens": total, "tool_calls_by_name": tools, "tool_errors_by_name": wrong, "models_by_agent": setups, "used_by_agent": agents}, level="ERROR" if bad else None, status_message=(error_type or "failed") if bad else None)
        if self._file:
            self._file.close()
        if self._langfuse:
            langfuse_sink.send_soon()

    # ---------------------------------------------------------------- graph steps and agents
    @contextmanager
    def node(self, name: str, state: dict[str, Any]) -> Iterator[dict[str, Any]]:
        """One step of the graph. The caller puts the next stage into what this gives back."""
        began, outcome = time.monotonic(), {}
        scope = Scope(self, name, self._start_span(name, "chain", self._root, input=state))
        self._node = scope
        self._write("node_start", node=name, state=state)
        try:
            yield outcome
        except BaseException as error:
            self._write("node_end", node=name, seconds=round(time.monotonic() - began, 3), ok=False, error_type=type(error).__name__)
            self._end_span(scope.span, level="ERROR", status_message=type(error).__name__)
            self._node = None
            raise
        self._write("node_end", node=name, seconds=round(time.monotonic() - began, 3), ok=True, **self._safe(outcome))
        self._end_span(scope.span, output=outcome)
        self._node = None

    @contextmanager
    def agent(self, name: str, role: str, steps: int) -> Iterator[dict[str, Any]]:
        """One agent at work. The caller puts why it ended into what this gives back."""
        began, outcome = time.monotonic(), {"ended_because": "steps_used_up"}
        scope = Scope(self, name, self._start_span(name, "agent", metadata={"role": role, "most_steps": steps}))
        self._write("agent_start", agent=name, role=role, most_steps=steps)
        token, wrong = _scope.set(scope), None
        try:
            yield outcome
        except BaseException as error:
            wrong = type(error).__name__
            raise
        finally:
            _scope.reset(token)
            used = {"steps": scope.turns, "tool_calls": scope.tools, "tool_errors": scope.wrong, "tokens": dict(scope.tokens)}
            self._write("agent_end", agent=name, role=role, seconds=round(time.monotonic() - began, 3), ok=wrong is None, ended_because=None if wrong else outcome["ended_because"], error_type=wrong, **used)
            self._end_span(scope.span, output={**used, "seconds": round(time.monotonic() - began, 3), "ended_because": None if wrong else outcome["ended_because"]}, level="ERROR" if wrong else None, status_message=wrong)

    def note(self, agent: str, message: str, kind: str | None) -> None:
        """What an agent or a check reported on its way: findings of critics, routing and decisions."""
        self._write("agent_step", agent=agent, note=self._safe(message, most=800), kind=kind)

    # ---------------------------------------------------------------- model calls
    def llm_start(self, agent: str, role: str, model: str, messages: list[dict[str, Any]], options: dict[str, Any], attempt: int) -> Open:
        scope = _scope.get()
        scope = scope if scope is not None and scope.trace is self else None
        if scope and attempt == 1:
            scope.turns += 1
        size = sum(len(str(message.get("content") or "")) for message in messages)
        summary = {"messages": len(messages), "characters": size, "tools_offered": len(options.get("tools") or [])}
        settings = {"reasoning": thinking_of(options), "max_tokens": options.get("max_tokens", config()["model_call"]["max_tokens"]), **{name: value for name, value in options.items() if name in ("reasoning_effort", "enable_thinking", "temperature")}}
        hidden = agent == READER
        prompt = {**summary, **({"content": UPLOADED} if hidden else {"content": self._safe(messages)} if self._settings.log_full else {"last": self._safe({"role": messages[-1].get("role"), "content": messages[-1].get("content")}, most=400)} if messages else {})}
        line = {"agent": agent, "role": role, "model": model, "step": scope.turns if scope else None, "attempt": attempt, "settings": settings, "prompt": prompt}
        span = self._start_span(f"{agent} model call", "generation", model=model, metadata={**summary, "role": role, "attempt": attempt}, model_parameters={name: str(value) for name, value in settings.items()}, input=None if hidden else self._words(messages[-4:]) or summary)
        return Open(self, line, span, scope)

    def llm_end(self, call: Open, reply: Any) -> None:
        tokens, agent, hidden = tokens_of(reply.usage), call.line["agent"], call.line["agent"] == READER
        asked = [{"tool": item.name, "arguments": self._arguments(item.arguments)} for item in reply.calls]
        if reply.reasoning and not hidden:
            self._write("thinking", agent=agent, role=call.line["role"], step=call.line["step"], characters=len(reply.reasoning), text=self._safe(reply.reasoning, most=4000))
        self._write("llm", **call.line, seconds=call.seconds, waited_seconds=reply.waited, tokens=tokens, finish_reason=reply.finish, reply={"characters": len(reply.text), "text": UPLOADED if hidden else self._safe(reply.text, most=1500), "tool_calls": asked})
        self._used(call, tokens)
        output = {"characters": len(reply.text), "tool_calls": [item.name for item in reply.calls]}
        if self._settings.langfuse_content and not hidden:
            output |= {"text": self._words(reply.text), "tool_calls": self._words(asked)}
        self._end_span(call.span, output=output, usage_details=usage_details(tokens), metadata={"finish_reason": reply.finish, "seconds": call.seconds, "waited_seconds": reply.waited})

    def llm_error(self, call: Open, error: BaseException, usage: Any = None) -> None:
        tokens, code = tokens_of(usage), getattr(error, "status_code", None)
        self._write("llm_error", **call.line, seconds=call.seconds, tokens=tokens, error=self.clean.text(str(error))[:4000], error_type=type(error).__name__, status_code=code)
        self._used(call, tokens, failed=True)
        self._end_span(call.span, level="ERROR", status_message=self._words(str(error)) or f"{type(error).__name__}{f' {code}' if code else ''}", usage_details=usage_details(tokens))

    def _used(self, call: Open, tokens: dict[str, int], failed: bool = False) -> None:
        with self._lock:
            self._setups[call.line["agent"]].add((call.line["model"], call.line["settings"]["reasoning"]))
        self._count(call.line["agent"], tokens, call.seconds, failed)
        if call.scope:
            for kind, count in tokens.items():
                call.scope.tokens[kind] += count

    def _count(self, agent: str, tokens: dict[str, int], seconds: float, failed: bool) -> None:
        with self._lock:
            used = self._agents[agent]
            used["llm_calls"] += 1
            used["llm_errors"] += failed
            used["llm_seconds"] += seconds
            for kind in KINDS:
                used[kind] += tokens.get(kind, 0)

    # ---------------------------------------------------------------- tool calls
    def _arguments(self, given: Any) -> Any:
        if isinstance(given, str):
            import json
            try:
                given = json.loads(given or "{}")
            except json.JSONDecodeError:
                pass
        return self._safe(given)

    def tool_start(self, agent: str, name: str, given: Any) -> Open:
        scope = _scope.get()
        scope = scope if scope is not None and scope.trace is self else None
        if scope:
            scope.tools += 1
        who = scope.name if scope else agent
        arguments = self._arguments(given)
        span = self._start_span(name, "tool", input=self._words(given) or {"arguments": sorted(arguments) if isinstance(arguments, dict) else "not an object"}, metadata={"agent": who})
        return Open(self, {"agent": who, "role": agent, "tool": name, "step": scope.turns if scope else None, "arguments": arguments}, span, scope)

    def tool_end(self, call: Open, result: dict[str, Any], problem: BaseException | None, given: Any) -> None:
        call.line["arguments"] = self._arguments(given)
        self._count_tool(call.line["agent"], call.line["tool"], failed=problem is not None)
        links = cited(given if isinstance(given, dict) else {}, result)
        if problem is not None:
            if call.scope:
                call.scope.wrong += 1
            code = getattr(problem, "status_code", None)
            self._write("tool_error", **call.line, seconds=call.seconds, result={"ok": False, "data": None, "citations": links, "error": self.clean.text(str(result.get("error") or problem))[:4000]}, error=self.clean.text(str(problem))[:4000], error_type=type(problem).__name__, status_code=code, tokens={"input": 0, "output": 0, "total": 0})
            self._end_span(call.span, level="ERROR", status_message=self._words(str(problem)) or type(problem).__name__, output={"ok": False})
            return
        self._write("tool", **call.line, seconds=call.seconds, result={"ok": True, "data": self._safe(result, most=600), "citations": links, "error": None})
        self._end_span(call.span, output=self._words(result) or {"ok": True, "citations": len(links)})

    def _count_tool(self, agent: str, name: str, failed: bool) -> None:
        with self._lock:
            self._tools[name] += 1
            self._agents[agent]["tool_calls"] += 1
            self._agents[agent]["tool_errors"] += failed
            self._tool_errors[name] += failed


class _Quiet:
    """Stands in when nothing is recorded, such as in a tool that a test calls by itself."""
    path = None

    @contextmanager
    def node(self, *_: Any) -> Iterator[dict[str, Any]]:
        yield {}

    @contextmanager
    def agent(self, *_: Any) -> Iterator[dict[str, Any]]:
        yield {}

    def __getattr__(self, name: str) -> Any:
        return lambda *_, **__: None


QUIET: Any = _Quiet()


def open_trace(ctx: "Context", *, kind: str = "run", run_id: str | None = None) -> Any:
    """A recorder for this run. Never raises: without a log and without Langfuse the run is the same."""
    try:
        settings, case = observe_settings(), ctx.case
        run_id = run_id or ctx.run_id or "unknown"
        langfuse = langfuse_sink.client(settings)
        if not settings.log_enabled and langfuse is None:
            return QUIET
        private = ctx.private_pages()
        cleaner = Cleaner({page.id: page.text for page in ctx.store.pages(ctx.case_id) if page.id in private} if private else {}, _secrets(settings))
        about = {"run_id": run_id, "session_id": ctx.case_id, "case_id": ctx.case_id, "user_id": ctx.key[0] or None, "goal": case.goal, "kind": kind}
        file = JsonlFile(path_for(settings.log_dir, case.goal if kind == "run" else kind, ctx.case_id, run_id)) if settings.log_enabled else None
        trace = LangfuseRun(langfuse, run_id=run_id, case_id=ctx.case_id, user_id=ctx.key[0], goal=case.goal, kind=kind, metadata={"company_type": case.company_type, "as_of_date": case.as_of_date, "rule_version": config()["rule_version"]}) if langfuse else None
        return Trace(file=file, langfuse=trace, cleaner=cleaner, settings=settings, about=about)
    except Exception as error:  # noqa: BLE001
        log.warning("This run isn't recorded (%s)", type(error).__name__)
        return QUIET


def _secrets(settings: ObserveSettings) -> list[str]:
    try:
        keys = secrets()
        known = [keys.tavily_api_key, keys.llm_api_key, keys.smtp_password, keys.sec_contact_email, keys.smtp_user]
    except Exception:  # noqa: BLE001 - a test without a master key
        known = []
    return [*known, settings.langfuse_secret_key]


def start_of(ctx: "Context") -> dict[str, Any]:
    """What a run starts with: the request, the uploaded files (never their text) and the model settings."""
    case, rules = ctx.case, config()
    words = {"lender": "Check this borrower before we lend", "equity": "Check this listed share before we buy", "startup": "Check this start-up before we invest"}[case.goal]
    uploads = [{"document_id": document.id, "title": document.title, "type": document.document_type, "tier": document.tier, "pages": document.page_count, "published_on": document.published_on} for document in ctx.store.documents(ctx.case_id) if document.kind == "upload"]
    return {"request": {"text": f"{words}: {case.company.legal_name}", "as_of_date": str(case.as_of_date), "stage": case.stage, "answers": case.intake.model_dump(exclude_none=True)}, "uploaded_documents": uploads, "rule_version": rules["rule_version"],
            "models": dict(rules["models"]), "model_options": rules.get("model_options"), "agent_options": rules.get("agent_options"), "model_call": {name: str(value) for name, value in rules["model_call"].items()}, "limits": {name: str(value) for name, value in rules["limits"].items()}}


@contextmanager
def recorded(ctx: "Context", kind: str) -> Iterator[None]:
    """Records model calls outside a run, such as a chat question or reading a scanned upload, in a file of their own."""
    from ..data.store import new_id
    ctx.trace = open_trace(ctx, kind=kind, run_id=new_id(kind))
    ctx.trace.run_start(models=dict(config()["models"]))
    try:
        yield
    except BaseException as error:
        ctx.trace.run_end("failed", str(error)[:500], type(error).__name__)
        raise
    ctx.trace.run_end("completed")


__all__ = ["QUIET", "Trace", "open_trace", "recorded", "start_of", "tokens_of"]
