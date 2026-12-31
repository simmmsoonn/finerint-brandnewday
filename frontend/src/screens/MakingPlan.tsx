"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useStartRun, useStopRun } from "@/api/hooks";
import { useProgress } from "@/api/stream";
import type { Case } from "@/api/types";
import { DetectiveDuck } from "@/components/icons";
import { ErrorNote } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { newestRun, sentence } from "@/lib/progress";

/** While the backend looks up the company and drafts the questions. The Plan screen follows by itself, because the stage of the case changes. */
export function MakingPlan({ current }: { current: Case }) {
  const router = useRouter();
  const start = useStartRun(current.id);
  const stop = useStopRun(current.id);
  const { events, lost, idle, restart } = useProgress(current.id, true, current.started);
  const waiting = !current.started || idle;
  const told = newestRun(events).filter((event) => event.id > 0 && event.stage === "intake");
  const begin = () => start.mutate(undefined, { onSuccess: restart });
  const cancel = () => stop.mutate(undefined, { onSuccess: () => router.push("/") });
  return (
    <Shell page="state" current={current} step="plan">
      <main className="state">
        <section className="scard">
          <DetectiveDuck />
          <h1>{waiting ? "No plan yet" : "Making your plan"}</h1>
          <p className="lead">We check the company and draft the research questions. Next, you approve them.</p>
          {!waiting && (
            <>
              <Filling since={told[0]?.time} />
              <ol className="said" aria-live="polite">
                {told.length === 0 && (
                  <li>
                    <i />
                    Starting
                  </li>
                )}
                {told.map((event) => (
                  <li key={`${event.id} ${event.time}`}>
                    <i />
                    <span>{sentence(event)}</span>
                  </li>
                ))}
              </ol>
              {lost && <p className="hint">Reconnecting…</p>}
            </>
          )}
          <ErrorNote error={start.error ?? stop.error} />
          <div className="sbtns">
            {waiting && (
              <button className="btn main" type="button" disabled={start.isPending} onClick={begin}>
                Make a plan
              </button>
            )}
            <button className="btn stop" type="button" disabled={stop.isPending} onClick={cancel}>
              Cancel
            </button>
          </div>
        </section>
      </main>
    </Shell>
  );
}

/** The bar only shows that time passes. After a reload it goes on from where it was. */
function Filling({ since }: { since?: string }) {
  const [delay, setDelay] = useState(0);
  useEffect(() => {
    if (since) setDelay(Math.min(0, (Date.parse(since) - Date.now()) / 1000));
  }, [since]);
  return (
    <div className="fill" role="progressbar" aria-label="Making your plan">
      <i style={{ animationDelay: `${delay}s` }} />
    </div>
  );
}
