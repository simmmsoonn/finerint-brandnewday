"""The run order as a LangGraph state machine. The stage is saved after every step, so a restart continues from it."""
from __future__ import annotations

import logging
import threading
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ..data.store import NotFound, OwnerStore
from ..observe.jsonl import forget_case
from ..observe.settings import observe_settings
from ..observe.trace import open_trace, start_of
from ..rules.equity import describe_valuation
from ..rules.verdict import VerdictInputs
from ..schemas import Case
from ..settings import config
from .checking import run_cross_check, worth_another_round
from .context import Context, Stopped
from .crucial import refresh_without
from .deciding import run_calculation, run_decision
from .gaps import close_answered, tidy_gaps
from .intake import OUT_OF_SCOPE, run_intake
from .models import ModelFailed
from .research import run_research
from .updating import check_update, run_update
from .writing import WritingFailed, explain_peers, keep_limits, leave_out_unsupported, run_verification, run_writing

log = logging.getLogger("finerint")
WORKING = ("intake", "researching", "cross_checking", "calculating", "deciding", "writing", "verifying")


class RunState(TypedDict):
    stage: str
    rewrites: int


def _saved(ctx: Context) -> dict:
    run = ctx.store.latest_run(ctx.case_id)
    return dict(run["state"]) if run else {}


def _save(ctx: Context, **changes: object) -> None:
    """The checkpoint. It is encrypted with the rest of the owner's data, never written by LangGraph itself."""
    ctx.store.save_run(ctx.run_id, state={**_saved(ctx), "round": ctx.round, "log": ctx.progress.since(ctx.key, 0), **changes})


def _inputs(ctx: Context) -> VerdictInputs:
    return VerdictInputs(**_saved(ctx)["verdict_inputs"])


def build_graph(ctx: Context):
    def move(stage: str, reason: str | None = None, **changes: object) -> dict:
        _save(ctx, **changes)
        ctx.store.set_stage(ctx.case_id, stage, reason)
        return {"stage": stage}

    def intake(state: RunState) -> dict:
        stage = run_intake(ctx)
        return move(stage, OUT_OF_SCOPE if stage == "out_of_scope" else None)

    def researching(state: RunState) -> dict:
        if told := _saved(ctx).get("update"):
            run_update(ctx, told)
            return move("cross_checking", research_finished=True)
        if run_research(ctx):
            return move("cross_checking")
        move("cross_checking", research_finished=True)
        return {"stage": "cross_checking"}

    def cross_checking(state: RunState) -> dict:
        if told := _saved(ctx).get("update"):
            check_update(ctx, told)
            return move("calculating", research_finished=True)
        run_cross_check(ctx)
        if not _saved(ctx).get("research_finished") and worth_another_round(ctx):
            ctx.round += 1
            return move("researching")
        return move("calculating", research_finished=True)

    def calculating(state: RunState) -> dict:
        tidy_gaps(ctx)  # Before the decision and the report read them
        close_answered(ctx)
        refresh_without(ctx.store, ctx.case_id)  # A researcher can have found the report that was missing
        results = run_calculation(ctx)
        return move("deciding", verdict_inputs=results.inputs.model_dump(mode="json"), valuation=describe_valuation(results.valuation) if results.valuation else None)

    def deciding(state: RunState) -> dict:
        stage = run_decision(ctx, _inputs(ctx))
        return move(stage)

    def writing(state: RunState) -> dict:
        rewrites = _saved(ctx).get("rewrites", 0)
        run_writing(ctx, _inputs(ctx), rewrite=rewrites > 0)
        return move("verifying")

    def verifying(state: RunState) -> dict:
        weak, rewrites = run_verification(ctx), _saved(ctx).get("rewrites", 0)
        if weak and rewrites < config()["limits"]["report_rewrites"]:
            return move("writing", rewrites=rewrites + 1)
        removed = leave_out_unsupported(ctx)
        keep_limits(ctx)
        explain_peers(ctx)
        ctx.store.set_report_state(ctx.case_id, ctx.store.report(ctx.case_id).id, "finished")
        return move("finished", unsupported=removed)

    steps = {"intake": intake, "researching": researching, "cross_checking": cross_checking, "calculating": calculating, "deciding": deciding, "writing": writing, "verifying": verifying}
    graph = StateGraph(RunState)

    def guarded(name, step):
        def run(state: RunState) -> dict:
            ctx.check_stop()
            ctx.wrapping_up = name in ("calculating", "deciding", "writing", "verifying")
            with ctx.trace.node(name, {"stage": state["stage"], "round": ctx.round, "counts": ctx.store.counts(ctx.case_id)}) as outcome:
                went = step(state)
                outcome.update({"next_stage": went["stage"], "reason": ctx.case.stage_reason, "round": ctx.round, "counts": ctx.store.counts(ctx.case_id)})
            return went
        return run

    def where(state: RunState) -> str:
        return state["stage"] if state["stage"] in steps else END

    for name, step in steps.items():
        graph.add_node(name, guarded(name, step))
        graph.add_conditional_edges(name, where, [*steps, END])
    graph.add_conditional_edges(START, where, [*steps, END])
    return graph.compile()


def begin_run(store: OwnerStore, case: Case, state: dict | None = None) -> str:
    """The record of a new run. state: what it starts with, such as the answers for a quick update."""
    limits = {name: str(value) for name, value in config()["limits"].items()}
    return store.start_run(case.id, dict(config()["models"]), {"rule_version": config()["rule_version"], "limits": limits, "as_of_date": str(case.as_of_date)}, state or {})


def run_case(ctx: Context) -> None:
    """Runs a case from its saved stage until it pauses or ends. Partial results are always kept."""
    problem: BaseException | None = None
    try:
        case = ctx.case
        if case.stage not in WORKING:
            return
        run = ctx.store.latest_run(ctx.case_id)
        if run is None or run["ended_at"]:
            ctx.run_id = begin_run(ctx.store, case)
        else:
            ctx.run_id, ctx.round = run["id"], run["state"].get("round", 1)
            ctx.progress.restore(ctx.key, run["state"].get("log") or [])
        ctx.trace = open_trace(ctx)
        ctx.trace.run_start(**start_of(ctx))
        build_graph(ctx).invoke({"stage": case.stage, "rewrites": 0}, {"recursion_limit": 60})
        stage = ctx.case.stage
        if stage in ("out_of_scope", "finished"):
            ctx.store.save_run(ctx.run_id, ended=True)
        ctx.say("system", {"awaiting_approval": "The plan is ready for you to approve", "finished": "The report is ready", "out_of_scope": OUT_OF_SCOPE}.get(stage, stage))
        _save(ctx)
    except Stopped:
        _end(ctx, "stopped", "You stopped this run. Everything found so far is kept.")
    except (WritingFailed, ModelFailed) as error:
        problem = error
        _end(ctx, "failed", f"{error}. All facts, ratios and any verdict are kept.")
    except Exception as error:  # noqa: BLE001 - the run must end in a visible state, whatever happened
        problem = error
        log.error("run failed: %s", type(error).__name__)  # Never the message: it could hold document text
        _end(ctx, "failed", f"The run stopped because of an unexpected problem ({type(error).__name__}). Everything found so far is kept.")
    finally:
        _close_trace(ctx, problem)
        ctx.close()


_STATUS = {"finished": "completed", "awaiting_approval": "paused", "out_of_scope": "out_of_scope", "stopped": "stopped"}


def _close_trace(ctx: Context, problem: BaseException | None) -> None:
    """The last line of the evaluation log, with the full error of a failed run."""
    try:
        ctx.trace.run_end("failed" if problem else _STATUS.get(ctx.case.stage, "failed"), str(problem) if problem else ctx.case.stage_reason, type(problem).__name__ if problem else None)
    except Exception as error:  # noqa: BLE001 - such as a case that was deleted meanwhile
        ctx.trace.run_end("failed", None, type(error).__name__)
        if isinstance(error, NotFound):  # The case was deleted while it ran, so its log goes too
            forget_case(observe_settings().log_dir, ctx.case_id)


def _end(ctx: Context, stage: str, reason: str) -> None:
    try:
        ctx.stop = threading.Event()  # So the last update can be saved
        if ctx.run_id:
            ctx.store.save_run(ctx.run_id, error=reason, ended=True)
        ctx.store.set_stage(ctx.case_id, stage, reason)
        ctx.say("system", reason)
        if ctx.run_id:
            _save(ctx)
    except Exception as error:  # noqa: BLE001
        log.error("couldn't save the end of a run: %s", type(error).__name__)
