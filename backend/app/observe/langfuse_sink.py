"""Langfuse: one trace for each run, with the graph's steps, agents, model calls and tool calls inside each other.

The agents call the model platform directly, not through LangChain, so Langfuse's own LangGraph handler would see the steps but no
tokens. The spans are therefore made here, at the two places that every model call and every tool call goes through.
Nothing in this file can stop a run: every problem is logged once and then ignored.
"""
from __future__ import annotations

import base64
import logging
import threading
from typing import Any

from ..data.net import tls
from .settings import ObserveSettings, observe_settings

log = logging.getLogger("finerint")
_lock = threading.Lock()
_client: Any = None
_asked = False


def client(settings: ObserveSettings | None = None) -> Any:
    """The one shared client, or None with a warning if Langfuse is switched off, not set up or not installed."""
    global _client, _asked
    with _lock:
        if _asked:
            return _client
        _asked, settings = True, settings or observe_settings()
        if not settings.langfuse_enabled:
            log.warning("Langfuse is switched off (LANGFUSE_ENABLED=false). Runs go on with the local logs only")
            return None
        if not (settings.langfuse_public_key and settings.langfuse_secret_key):
            log.warning("Langfuse isn't set up: LANGFUSE_PUBLIC_KEY or LANGFUSE_SECRET_KEY is missing. Runs go on with the local logs only")
            return None
        try:
            _client = _connect(settings)
        except Exception as error:  # noqa: BLE001 - not installed, or a wrong address
            log.warning("Langfuse couldn't be started (%s). Runs go on with the local logs only", type(error).__name__)
            _client = None
        return _client


def _connect(settings: ObserveSettings) -> Any:
    """Langfuse's own client, with certificates checked against this computer's trust store like every other connection of the backend.

    On a computer whose security software signs web traffic again, Langfuse's default sender refuses every connection and loses all traces.
    """
    import httpx
    import requests
    from langfuse import Langfuse, __version__
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from requests.adapters import HTTPAdapter

    class SystemTrust(HTTPAdapter):
        def init_poolmanager(self, *given: Any, **named: Any) -> None:
            super().init_poolmanager(*given, **{**named, "ssl_context": tls()})

    public, secret, address = settings.langfuse_public_key, settings.langfuse_secret_key, settings.langfuse_base_url or "https://cloud.langfuse.com"
    session = requests.Session()
    session.mount("https://", SystemTrust())
    headers = {"Authorization": "Basic " + base64.b64encode(f"{public}:{secret}".encode()).decode(), "x-langfuse-sdk-name": "python", "x-langfuse-sdk-version": __version__, "x-langfuse-public-key": public, "x-langfuse-ingestion-version": "4"}
    exporter = OTLPSpanExporter(endpoint=f"{address}/api/public/otel/v1/traces", headers=headers, timeout=10, session=session)
    return Langfuse(public_key=public, secret_key=secret, base_url=address, environment=settings.langfuse_environment, timeout=10, httpx_client=httpx.Client(verify=tls(), timeout=10), span_exporter=exporter)


def _within(seconds: float, work: Any) -> None:
    """Waits for a network job, but never for long: a run must end even if Langfuse can't be reached."""
    thread = threading.Thread(target=work, name="langfuse", daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        log.warning("Langfuse didn't answer in %d seconds. It goes on in the background", int(seconds))


def flush(seconds: float = 15) -> None:
    """Sends what is waiting, and waits for it."""
    if _client is not None:
        _within(seconds, _quiet(_client.flush))


def send_soon() -> None:
    """The same without waiting. A person's answer, or the end of a run, must never wait for Langfuse. shutdown() sends what is left."""
    if _client is not None:
        threading.Thread(target=_quiet(_client.flush), name="langfuse", daemon=True).start()


def shutdown(seconds: float = 15) -> None:
    """Sends what is left and closes the client. A later run would start a new one."""
    global _client, _asked
    with _lock:
        old, _client, _asked = _client, None, False
    if old is not None:
        _within(seconds, _quiet(old.shutdown))


def _quiet(work: Any) -> Any:
    def run() -> None:
        try:
            work()
        except Exception as error:  # noqa: BLE001
            log.warning("Langfuse reported a problem (%s)", type(error).__name__)
    return run


def usage_details(tokens: dict[str, int]) -> dict[str, int]:
    """Langfuse adds its buckets up, so cached and reasoning tokens are taken out of the input and output that contain them."""
    cached, reasoning = tokens.get("cached", 0), tokens.get("reasoning", 0)
    found = {"input": max(0, tokens.get("input", 0) - cached), "input_cached_tokens": cached, "output": max(0, tokens.get("output", 0) - reasoning), "output_reasoning_tokens": reasoning}
    return {name: count for name, count in found.items() if count or name in ("input", "output")}


class LangfuseRun:
    """The trace of one run. Children get their parent explicitly, because agents work in several threads."""

    def __init__(self, langfuse: Any, *, run_id: str, case_id: str, user_id: str, goal: str, kind: str, metadata: dict[str, Any]):
        self._langfuse, self._warned = langfuse, False
        short = lambda text: str(text).encode("ascii", "replace").decode()[:200]  # noqa: E731 - Langfuse drops longer or other values
        self._about = {"session_id": short(case_id), "user_id": short(user_id or "local"), "trace_name": short(f"{goal} {kind}"), "tags": [f"goal:{goal}", f"kind:{kind}"], "metadata": {name: short(value) for name, value in {**metadata, "run_id": run_id}.items()}}
        self._where = {"trace_id": langfuse.create_trace_id(seed=run_id)}  # A run that goes on after the approval stays in one trace

    def start(self, parent: Any, name: str, as_type: str, **fields: Any) -> Any:
        """A new observation under parent, or the first one of the trace. None if Langfuse has a problem."""
        try:
            from langfuse import propagate_attributes
            with propagate_attributes(**self._about):  # In each thread again: the attributes don't travel between threads
                if parent is None:
                    return self._langfuse.start_observation(trace_context=self._where, name=name, as_type=as_type, **fields)
                return parent.start_observation(name=name, as_type=as_type, **fields)
        except Exception as error:  # noqa: BLE001
            self._problem(error)
            return None

    def end(self, observation: Any, **fields: Any) -> None:
        if observation is None:
            return
        try:
            if fields:
                observation.update(**fields)
            observation.end()
        except Exception as error:  # noqa: BLE001
            self._problem(error)

    def _problem(self, error: Exception) -> None:
        if not self._warned:
            self._warned = True
            log.warning("Part of a Langfuse trace was lost (%s). The run goes on", type(error).__name__)
