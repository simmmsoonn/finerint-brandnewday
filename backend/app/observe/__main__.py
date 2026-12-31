"""Look at the internal logs and test Langfuse, from the backend folder:

python -m app.observe list            the newest logs, with status, time and tokens
python -m app.observe show [file]     one run in short lines (the newest one without a name)
python -m app.observe check           is Langfuse set up, are the keys right, and does a test trace arrive
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from . import langfuse_sink
from .jsonl import read
from .settings import observe_settings


def _logs() -> list[Path]:
    folder = observe_settings().log_dir
    return sorted(folder.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True) if folder.is_dir() else []


def _tokens(counts: dict[str, Any]) -> str:
    extra = "".join(f", {counts[name]:,} {name}" for name in ("cached", "reasoning") if counts.get(name))
    return f"{counts.get('input', 0):,} in, {counts.get('output', 0):,} out{extra}"


def show_list() -> int:
    paths = _logs()
    print(f"{len(paths)} logs in {observe_settings().log_dir}")
    for path in paths[:20]:
        last = next(iter(read(path)[-1:]), None)
        last = last if last and last["event"] in ("run_end", "run_pause") else None  # It went on after the approval
        print(f"{path.name}\n    " + (f"{last['status']}, {last['seconds']:.0f} s, {_tokens(last['tokens'])}, {last['llm_calls']} model calls, {last['tool_calls']} tool calls" if last else "still running, or cut off"))
    return 0


def show_run(name: str | None) -> int:
    path = Path(name) if name and Path(name).is_file() else next((path for path in _logs() if not name or name in path.name), None)
    if path is None:
        print("No log was found")
        return 1
    print(path)
    for line in read(path):
        event, who, took = line["event"], line.get("agent") or line.get("node") or "", f"{line['seconds']:.1f}s" if "seconds" in line else ""
        detail = {
            "llm": lambda: f"{line['model']} {_tokens(line['tokens'])} -> {', '.join(call['tool'] for call in line['reply']['tool_calls']) or str(line['reply']['text'])[:90]}",
            "llm_error": lambda: f"{line['model']} {line['error_type']} {line.get('status_code') or ''}: {line['error'][:110]}",
            "tool": lambda: f"{line['tool']} {str(line['arguments'])[:90]}", "tool_error": lambda: f"{line['tool']} {line['error_type']}: {line['error'][:110]}",
            "thinking": lambda: str(line["text"])[:110].replace("\n", " "), "agent_step": lambda: str(line["note"])[:120], "agent_end": lambda: f"{line['ended_because'] or line.get('error_type')}, {line['steps']} steps, {_tokens(line['tokens'])}",
            "node_end": lambda: f"-> {line.get('next_stage') or line.get('error_type')}", "run_end": lambda: f"{line['status']}, {_tokens(line['tokens'])}, {line['llm_calls']} model calls, {line['tool_calls']} tool calls", "run_pause": lambda: f"{line['status']}, {_tokens(line['tokens'])}",
        }.get(event, lambda: "")()
        print(f"{line['time'][11:19]} {event:<11} {who:<24} {took:>7}  {detail}")
    end = next((line for line in reversed(read(path)) if line["event"] == "run_end"), None)
    if end:
        print("\nTokens by agent")
        for agent, used in sorted(end["tokens_by_agent"].items(), key=lambda item: -item[1].get("total", 0)):
            print(f"  {agent:<26} {_tokens(used):<48} {used.get('llm_calls', 0)} model calls, {used.get('tool_calls', 0)} tool calls")
    return 0


def check() -> int:
    settings = observe_settings()
    print(f"Local logs: {'on' if settings.log_enabled else 'off'}, in {settings.log_dir}{', with whole prompts' if settings.log_full else ''}")
    langfuse = langfuse_sink.client(settings)
    if langfuse is None:
        print("Langfuse: not used. Runs work without it. See the warning above for the reason")
        return 1
    print(f"Langfuse: {settings.langfuse_base_url or 'https://cloud.langfuse.com'}, {'with short pieces of prompts and answers' if settings.langfuse_content else 'names, times, tokens and error types only'}")
    try:
        langfuse.auth_check()
    except Exception as error:  # noqa: BLE001
        print(f"Langfuse refused the keys or couldn't be reached ({type(error).__name__}). Check both keys, and that LANGFUSE_BASE_URL is the region where the project was made")
        return 1
    run = langfuse_sink.LangfuseRun(langfuse, run_id="observe-check", case_id="observe-check", user_id="local", goal="check", kind="test", metadata={})
    root = run.start(None, "Test trace of Fine Print", "agent")
    call = run.start(root, "test model call", "generation", model="test-model")
    run.end(call, usage_details=langfuse_sink.usage_details({"input": 120, "output": 30, "cached": 20, "reasoning": 10}))
    run.end(root, output={"status": "completed"})
    langfuse_sink.shutdown()
    print("The keys are right, and a test trace with 150 tokens was sent. In Langfuse, open Tracing to see it")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    parser = argparse.ArgumentParser(prog="python -m app.observe", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["list", "show", "check"])
    parser.add_argument("file", nargs="?")
    given = parser.parse_args()
    sys.exit({"list": show_list, "show": lambda: show_run(given.file), "check": check}[given.action]())
