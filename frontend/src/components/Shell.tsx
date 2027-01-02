"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { useLogout, useMe } from "@/api/hooks";
import type { Case } from "@/api/types";
import { caseTitle } from "@/lib/words";
import { Logo } from "./icons";
import { Words } from "./Skeleton";

export type Step = "plan" | "research" | "report";

/** The frame of every screen after login. Screens that belong to a case show only the F logo, then "Company · Goal". bare: without the top bar, for a screen with a bar of its own. waiting: the case is still on its way, so the bar already has its shape. */
export function Shell({ page, current, step, className = "", bare = false, waiting = false, children }: { page: string; current?: Case; step?: Step; className?: string; bare?: boolean; waiting?: boolean; children: ReactNode }) {
  const me = useMe();
  const logout = useLogout();
  const router = useRouter();
  const unknown = waiting && !current;
  return (
    <div className={`pg-${page}`}>
      <div className={`app ${className}`}>
        {!bare && <header className="top">
          <Link className="brand" href="/" aria-label={current || unknown ? "Fine Print, my cases" : undefined}>
            <Logo />
            {!current && !unknown && "Fine Print"}
          </Link>
          {current && <div className="case">{caseTitle(current)}</div>}
          {unknown && (
            <div className="case">
              <Words w={190} />
            </div>
          )}
          {current && step && <Steps current={current} step={step} />}
          {unknown && step && <StepsWaiting step={step} />}
          <span className="user" style={step ? undefined : { marginLeft: "auto" }}>
            {me.data ? (
              <>Signed in as {me.data.name || me.data.email} · </>
            ) : (
              me.isPending && (
                <>
                  <Words w={140} />{" "}
                </>
              )
            )}
            <button className="linkish" type="button" onClick={() => logout.mutate(undefined, { onSettled: () => router.replace("/login") })}>
              Log out
            </button>
          </span>
        </header>}
        {children}
      </div>
    </div>
  );
}

const PLANNED = ["intake"];
const STARTED = ["intake", "awaiting_approval"];

const NAMES: [Step, string][] = [
  ["plan", "Plan"],
  ["research", "Research"],
  ["report", "Report"],
];

/** Which steps can be opened isn't known yet, so none of them is a link. */
const StepsWaiting = ({ step }: { step: Step }) => (
  <div className="steps" aria-hidden>
    {NAMES.map(([key, name]) => (
      <span key={key} className={key === step ? "here" : "later"}>
        {name}
      </span>
    ))}
  </div>
);

function Steps({ current, step }: { current: Case; step: Step }) {
  const stage = current.stage ?? "intake";
  const open: Record<Step, boolean> = { plan: true, research: !STARTED.includes(stage), report: !PLANNED.includes(stage) && (stage === "finished" || stage === "stopped" || stage === "failed") };
  return (
    <nav className="steps" aria-label="Case steps">
      {NAMES.map(([key, name]) =>
        open[key] || key === step ? (
          <Link key={key} prefetch href={`/cases/${current.id}/${key}`} aria-current={key === step ? "step" : undefined}>
            {name}
          </Link>
        ) : (
          <span key={key} className="later" aria-disabled="true">
            {name}
          </span>
        ),
      )}
    </nav>
  );
}
