"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { useLogout, useMe } from "@/api/hooks";
import type { Case } from "@/api/types";
import { caseTitle } from "@/lib/words";
import { Logo } from "./icons";

export type Step = "plan" | "research" | "report";

/** The frame of every screen after login. Screens that belong to a case show only the F logo, then "Company · Goal". bare: without the top bar, for a screen with a bar of its own. */
export function Shell({ page, current, step, className = "", bare = false, children }: { page: string; current?: Case; step?: Step; className?: string; bare?: boolean; children: ReactNode }) {
  const me = useMe();
  const logout = useLogout();
  const router = useRouter();
  return (
    <div className={`pg-${page}`}>
      <div className={`app ${className}`}>
        {!bare && <header className="top">
          <Link className="brand" href="/" aria-label={current ? "Fine Print, my cases" : undefined}>
            <Logo />
            {!current && "Fine Print"}
          </Link>
          {current && <div className="case">{caseTitle(current)}</div>}
          {current && step && <Steps current={current} step={step} />}
          <span className="user" style={step ? undefined : { marginLeft: "auto" }}>
            {me.data && <>Signed in as {me.data.name || me.data.email} · </>}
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

function Steps({ current, step }: { current: Case; step: Step }) {
  const stage = current.stage ?? "intake";
  const open: Record<Step, boolean> = { plan: true, research: !STARTED.includes(stage), report: !PLANNED.includes(stage) && (stage === "finished" || stage === "stopped" || stage === "failed") };
  const names: [Step, string][] = [
    ["plan", "Plan"],
    ["research", "Research"],
    ["report", "Report"],
  ];
  return (
    <nav className="steps" aria-label="Case steps">
      {names.map(([key, name]) =>
        open[key] || key === step ? (
          <Link key={key} href={`/cases/${current.id}/${key}`} aria-current={key === step ? "step" : undefined}>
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
