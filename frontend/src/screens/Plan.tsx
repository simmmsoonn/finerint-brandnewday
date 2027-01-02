"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useApprovePlan, useCase, useEditPlan, useNeeds, usePlan } from "@/api/hooks";
import type { Case, Plan } from "@/api/types";
import { ErrorNote, Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { isListedStartup, mustChoose, nameAndCode } from "@/lib/company";
import { withoutRules } from "@/lib/progress";
import { plain } from "@/lib/report";
import "@/styles/plan.css";
import "@/styles/state.css";
import { CompanyCheck } from "./PlanCompany";
import { PlanFiles } from "./PlanFiles";
import { PlanNeeds, PricePanel } from "./PlanNeeds";
import { Questions } from "./PlanQuestions";
import { MakingPlan } from "./MakingPlan";
import { NotHongKong } from "./NotHongKong";
import { PlanWaiting } from "./skeletons/waiting";
import { usePlanUploads } from "./usePlanUploads";

/** One address, three screens: the stage of the case decides. */
export function PlanScreen({ id }: { id: string }) {
  const found = useCase(id);
  const stage = found.data?.stage;
  const ready = stage !== undefined && stage !== "intake" && stage !== "out_of_scope";
  const plan = usePlan(id, ready);

  if (found.data && stage === "intake") return <MakingPlan current={found.data} />;
  if (found.data && stage === "out_of_scope") return <NotHongKong current={found.data} />;
  if (found.data && plan.data && ready) return <PlanView current={found.data} plan={plan.data} />;
  const error = found.error ?? plan.error;
  if (!error) return <PlanWaiting />;
  return (
    <Shell page="plan" current={found.data} step={found.data && "plan"}>
      <Problem error={error} retry={() => void (found.error ? found.refetch() : plan.refetch())} />
    </Shell>
  );
}

function PlanView({ current, plan }: { current: Case; plan: Plan }) {
  const router = useRouter();
  const edit = useEditPlan(current.id);
  const approve = useApprovePlan(current.id);
  const open = current.stage === "awaiting_approval";
  const needs = useNeeds(current.id);
  const lacking = open && (needs.data?.length ?? 0) > 0;
  const busy = edit.isPending || approve.isPending;
  const { sending } = usePlanUploads(current.id); // A file that isn't there yet would be left out of the research

  const choose = mustChoose(plan.company, plan.company_matches);
  const notStartup = isListedStartup(current.goal, plan.company);

  const start = async () => {
    try {
      if (!plan.company.confirmed_by_user) await edit.mutateAsync({ company: plan.company });
      const next = await approve.mutateAsync();
      if (next.stage !== "out_of_scope") router.push(`/cases/${current.id}/research`);
    } catch {} // The error stands under the title
  };

  return (
    <Shell page="plan" current={current} step="plan">
      <main className="home stack">
        <div className="row">
          <div className="grow">
            <h1>{open ? "Approve the plan" : "The plan"}</h1>
            <p className="hint" style={{ marginTop: 8, fontSize: 16 }}>
              For <b>{nameAndCode(plan.company)}</b>. {open ? "After you approve, the agents work through to the final report." : plan.questions.length ? "It can't be changed after the research has started." : "The run ended before the plan was ready."}
            </p>
          </div>
          {open ? (
            <button className="btn main" type="button" disabled={busy || sending || choose || notStartup || !plan.questions.length} title={choose ? "Choose the company first" : notStartup ? "A listed company is not a start-up" : undefined} onClick={() => void start()}>
              {approve.isPending ? "Starting…" : sending ? "Uploading your files…" : lacking ? (needs.data!.length > 1 ? "Continue without them" : "Continue without it") : "Approve and start"}
            </button>
          ) : current.stage === "finished" ? (
            <Link className="btn main" href={`/cases/${current.id}/report`}>
              See the report
            </Link>
          ) : (
            <Link className="btn main" href={`/cases/${current.id}/research`}>
              See the research
            </Link>
          )}
        </div>
        <ErrorNote error={approve.error ?? edit.error} />
        {open && <CompanyCheck plan={plan} notStartup={notStartup} busy={busy} onConfirm={(company) => edit.mutate({ company })} />}
        {open && !choose && !notStartup && <PlanNeeds current={current} plan={plan} />}
        {open && !choose && !notStartup && !(needs.data ?? []).some((need) => need.key === "share_price" || need.key === "old_price") && <PricePanel current={current} plan={plan} />}
        <div className="split">
          <div className="stack" style={{ gap: 12 }}>
            <section className="panel stack">
              <h2>What we assumed</h2>
              {plan.assumptions.length ? (
                <ul className="bul">
                  {plan.assumptions.map((text) => (
                    <li key={text}>{plain(withoutRules(text), [])}</li>
                  ))}
                </ul>
              ) : (
                <p className="hint">Nothing. You answered everything.</p>
              )}
            </section>
            <PlanFiles current={current} open={open} busy={approve.isPending} />
          </div>
          <Questions questions={plan.questions} open={open} busy={busy} onChange={(questions) => edit.mutateAsync({ questions })} />
        </div>
      </main>
    </Shell>
  );
}
