"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { useCase, usePlan, useStartRun, useStopRun } from "@/api/hooks";
import { useProgress } from "@/api/stream";
import type { Case, PlanQuestion } from "@/api/types";
import { ErrorNote, Loading, Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { bars, barsAt, countedTo, ducks, headline, logLines, newestRun, RUNNING, type Duck, type Room, type SeenEvent, usualTime } from "@/lib/progress";
import "@/styles/progress.css";
import "@/styles/state.css";
import { Dialog } from "./Dialog";
import { Ended } from "./Ended";
import { Flow } from "./Flow";

export function ResearchScreen({ id }: { id: string }) {
  const found = useCase(id);
  const router = useRouter();
  const stage = found.data?.stage;
  const early = stage === "intake" || stage === "awaiting_approval" || stage === "out_of_scope";
  useEffect(() => {
    if (early) router.replace(`/cases/${id}/plan`);
  }, [early, id, router]);

  if (!found.data || early) {
    return (
      <Shell page="state" current={found.data}>
        {found.error && !found.data ? <Problem error={found.error} retry={() => void found.refetch()} /> : <Loading />}
      </Shell>
    );
  }
  return stage === "stopped" || stage === "failed" ? <Ended current={found.data} /> : <Following current={found.data} />;
}

const SHOW_LAST_BAR = 1_800;

function Following({ current }: { current: Case }) {
  const router = useRouter();
  const running = RUNNING.includes(current.stage ?? "");
  const { events, lost, idle, restart } = useProgress(current.id, running);
  const plan = usePlan(current.id);
  const stop = useStopRun(current.id);
  const start = useStartRun(current.id);

  // The report opens by itself only for a person who watched it being finished, so the Research tab of an old case still opens.
  const watched = useRef(false);
  useEffect(() => {
    if (running) watched.current = true;
    if (current.stage !== "finished" || !watched.current) return;
    const open = setTimeout(() => router.replace(`/cases/${current.id}/report`), SHOW_LAST_BAR);
    return () => clearTimeout(open);
  }, [current.id, current.stage, router, running]);

  return (
    <Watch
      current={current}
      events={events}
      questions={plan.data?.questions ?? NONE}
      hint={lost ? "Reconnecting…" : null}
      paused={idle && running}
      stopping={stop.isPending || stop.isSuccess}
      onStop={() => stop.mutate()}
      onContinue={() => start.mutate(undefined, { onSettled: restart })}
      error={stop.error ?? start.error}
    />
  );
}

const NONE: PlanQuestion[] = [];
const ROOMS: { room: Room; look: string; name: string }[] = [
  { room: "supervisor", look: "supervisor", name: "Supervisor" },
  { room: "finance", look: "finance", name: "Finance" },
  { room: "business", look: "business", name: "Business" },
  { room: "legal", look: "legal", name: "Legal" },
  { room: "goal", look: "gym", name: "Goal specialist" },
];

type Watching = { current: Case; events: SeenEvent[]; questions: PlanQuestion[]; hint: string | null; paused: boolean; stopping: boolean; onStop: () => void; onContinue: () => void; error: unknown };

/** The Research screen itself. It only draws, so it can also be fed with a saved run. */
export function Watch({ current, events, questions, hint, paused, stopping, onStop, onContinue, error }: Watching) {
  const finished = current.stage === "finished";
  const now = useNow(!finished);
  const run = useMemo(() => newestRun(events), [events]);
  const flow = useMemo(() => {
    if (finished) return bars([{ ...STAND_IN, stage: "finished" }], now);
    const planned = !run.length || run.at(-1)!.stage === "awaiting_approval"; // Approved a moment ago, before the first event of the research
    return bars(planned ? [...run, { ...STAND_IN, time: new Date(now).toISOString() }] : run, now);
  }, [finished, now, run]);
  const fill = useCounted(flow.fill);
  const rooms = useMemo(() => ducks(finished ? run.map((event) => ({ ...event, stage: "finished" as const })) : run), [finished, run]);
  const lines = useMemo(() => logLines(run, questions), [run, questions]);
  const [asking, setAsking] = useState(false);

  return (
    <Shell page="progress" current={current} step="research">
      <main className="watch">
        <div className="upper">
          <div className="row">
            <div className="grow">
              <h1>{finished ? "The report is ready" : headline(run)}</h1>
              <p className="hint" style={{ marginTop: 2, fontSize: 15 }}>
                {finished ? "The research is finished." : `Nothing more is needed from you. The report opens here when it is finished, usually in ${usualTime(run)}.`}
                {hint && <span role="status"> {hint}</span>}
              </p>
            </div>
            {finished ? (
              <Link className="btn main" href={`/cases/${current.id}/report`}>
                See the report
              </Link>
            ) : (
              <button className="btn stop" type="button" disabled={stopping} onClick={() => setAsking(true)}>
                {stopping ? "Stopping…" : "Stop and keep results"}
              </button>
            )}
          </div>
          {paused && !stopping && (
            <div className="note row">
              <p className="grow">The research isn&apos;t running at the moment. Everything found so far is kept.</p>
              <button className="btn" type="button" onClick={onContinue}>
                Continue
              </button>
            </div>
          )}
          <ErrorNote error={error} />
          <section className="funnel" aria-label="Steps of the research">
            <Flow fill={fill} />
            <ol>
              {barsAt(fill).map((bar) => (
                <li key={bar.name} className={bar.state} aria-current={bar.state === "now" ? "step" : undefined}>
                  <b>{bar.share}%</b>
                  <span>{bar.name}</span>
                </li>
              ))}
            </ol>
          </section>
        </div>
        <div className="floor">
          <div className="rooms">
            {ROOMS.map(({ room, look, name }) => (
              <DuckRoom key={room} look={look} name={name} duck={rooms[room]} />
            ))}
          </div>
          <section className="alog">
            <h2>Agent Log</h2>
            <ol aria-live="polite" tabIndex={0} aria-label="Agent Log, newest first">
              {lines.length === 0 && <li className="none">{finished ? "The log of this run is no longer kept." : "The agents are starting."}</li>}
              {lines.map((line) => (
                <li key={line.key}>
                  <i className={line.dot} />
                  <span>{line.text}</span>
                  <small>{line.time}</small>
                </li>
              ))}
            </ol>
          </section>
        </div>
      </main>
      {asking && (
        <Dialog title="Stop the research?" onClose={() => setAsking(false)}>
          <p>Everything found so far is kept. You can run it again later.</p>
          <div className="row">
            <button className="btn" type="button" onClick={() => setAsking(false)}>
              Keep going
            </button>
            <button className="btn stop" type="button" onClick={() => (setAsking(false), onStop())}>
              Stop and keep results
            </button>
          </div>
        </Dialog>
      )}
    </Shell>
  );
}

const STAND_IN: SeenEvent = { id: 0, time: "1970-01-01T00:00:00Z", stage: "researching", agent: "system", message: "", counts: {} };

/** The time, once a second while something runs. */
function useNow(ticking: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!ticking) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [ticking]);
  return now;
}

/** Follows the real progress. A step that ends is counted up quickly, number by number. Going back, as for a new run, is shown at once. */
function useCounted(target: number): number {
  const [shown, setShown] = useState(target);
  const place = useRef(target);
  useEffect(() => {
    const from = place.current;
    const put = (fill: number) => {
      place.current = fill;
      setShown(fill);
    };
    if (target - from <= 2 || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return put(target);
    const began = performance.now();
    const step = () => {
      put(countedTo(from, target, performance.now() - began));
      if (place.current < target) frame = requestAnimationFrame(step);
    };
    let frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [target]);
  return shown;
}

const WALK = 1_700; // The Legal duck's way out of its room

function DuckRoom({ look, name, duck }: { look: string; name: string; duck: Duck }) {
  const [leaving, setLeaving] = useState(false);
  const before = useRef(duck.on);
  useEffect(() => {
    const stopped = before.current && !duck.on;
    before.current = duck.on;
    if (look !== "legal" || !stopped) return setLeaving(false);
    setLeaving(true);
    const gone = setTimeout(() => setLeaving(false), WALK);
    return () => clearTimeout(gone);
  }, [duck.on, look]);
  const pose = duck.on ? "working" : leaving ? "leaving" : "idle";
  return (
    <section className={`rm ${look} ${duck.on ? "on" : "off"} ${pose}`}>
      <div className="art" role="img" aria-label={`${name} duck, ${duck.word}`}>
        <span className="spr" />
      </div>
      <h2 className="tagname">{name}</h2>
    </section>
  );
}
