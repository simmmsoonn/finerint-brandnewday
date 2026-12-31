"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useStartRun } from "@/api/hooks";
import type { Case } from "@/api/types";
import { RingDuck } from "@/components/icons";
import { ErrorNote } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { casePath } from "@/lib/words";

/** After a run was stopped by the person, or ended by a problem. What was found stays, and it can run again. */
export function Ended({ current }: { current: Case }) {
  const router = useRouter();
  const start = useStartRun(current.id);
  const failed = current.stage === "failed";
  const count = (name: string) => current.counts[name] ?? 0;
  const found = count("facts") > 0 || count("sources_read") > 0;
  const unplanned = count("questions_total") === 0; // It ended while the plan was being made
  const kept: [string | number, string][] = [
    [`${count("questions_answered")} of ${count("questions_total")}`, "questions answered"],
    [count("sources_read"), count("sources_read") === 1 ? "source read" : "sources read"],
    [count("conflicts"), count("conflicts") === 1 ? "conflict" : "conflicts"],
    [count("gaps"), "still missing"],
  ];
  const again = () => start.mutate(undefined, { onSuccess: (next) => router.replace(casePath(next)) }); // Without an approved plan, it begins with the plan
  return (
    <Shell page="state" current={current} step="research">
      <main className="state">
        <section className="scard">
          {failed ? <RingDuck /> : <span className="nap" role="img" aria-label="A pixel duck asleep" />}
          <h1>{failed ? "Something went wrong" : unplanned ? "You stopped before the plan was ready" : "You stopped the research"}</h1>
          {failed ? (
            <p className="note">
              <b>What happened:</b> {current.stage_reason || "The run ended early. Everything found so far is kept."}
            </p>
          ) : (
            <p className="lead">{unplanned ? "Your answers and files are kept." : "Everything found so far is kept."}</p>
          )}
          {!unplanned && (
            <div className="kept">
              {kept.map(([number, words]) => (
                <div key={words}>
                  <b>{number}</b>
                  <span>{words}</span>
                </div>
              ))}
            </div>
          )}
          <ErrorNote error={start.error} />
          <div className="sbtns">
            <button className="btn main" type="button" disabled={start.isPending} onClick={again}>
              {start.isPending ? "Starting…" : failed ? "Try again" : unplanned ? "Make a plan" : "Run it again"}
            </button>
            {found && (
              <Link className="btn" href={`/cases/${current.id}/report`}>
                See what we found
              </Link>
            )}
            <Link className="btn" href="/">
              Back to my cases
            </Link>
          </div>
          {!unplanned && <p className="hint">{failed ? "Trying again" : "Running it again"} uses the same files and facts, and takes 10 to 20 minutes.</p>}
        </section>
      </main>
    </Shell>
  );
}
