"use client";
/** What each screen of a case shows from the click until its data is there. The addresses of these screens have no loading.tsx on purpose: React holds such a screen for 300 ms, also when the data is there already. Links with "prefetch" have the next screen's code ready instead. */
import { useParams, useSearchParams } from "next/navigation";
import { Shell } from "@/components/Shell";
import { designOf } from "@/lib/designs";
import { screenOf } from "@/lib/words";
import { CardSkeleton } from "./CardSkeleton";
import { EditorSkeleton } from "./EditorSkeleton";
import { useKnownCase } from "./known";
import { PlanSkeleton } from "./PlanSkeleton";
import { ReportSkeleton } from "./ReportSkeleton";
import { ResearchSkeleton } from "./ResearchSkeleton";
import { SourceSkeleton } from "./SourceSkeleton";
import { StageSkeleton } from "./StageSkeleton";

const useCase = () => useKnownCase(useParams<{ id: string }>().id);

export function OpenCaseWaiting() {
  const known = useCase();
  if (known) return <StageSkeleton current={known} />;
  return (
    <Shell page="state" waiting>
      <CardSkeleton />
    </Shell>
  );
}

export function PlanWaiting() {
  const known = useCase();
  if (known && screenOf(known.stage) === "making") return <StageSkeleton current={known} />;
  return (
    <Shell page="plan" current={known} step="plan" waiting>
      <PlanSkeleton current={known} />
    </Shell>
  );
}

export function ResearchWaiting() {
  const known = useCase();
  if (known && screenOf(known.stage) === "ended") return <StageSkeleton current={known} />;
  return (
    <Shell page="progress" current={known} step="research" waiting>
      <ResearchSkeleton />
    </Shell>
  );
}

export function ReportWaiting() {
  const known = useCase();
  const query = useSearchParams();
  return (
    <Shell page="report" current={known} step="report" waiting>
      <ReportSkeleton goal={known?.goal} chat={query.get("tab") === "chat" && !query.get("version")} />
    </Shell>
  );
}

export function SourceWaiting() {
  const known = useCase();
  const query = useSearchParams();
  return (
    <Shell page="source" current={known} step="report" waiting>
      <SourceSkeleton uses={Boolean(query.get("fact") || query.get("ratio"))} />
    </Shell>
  );
}

export function EditorWaiting() {
  const known = useCase();
  const query = useSearchParams();
  return (
    <Shell page="editor" current={known} step="report" className="edapp" bare>
      <EditorSkeleton current={known} design={designOf(query.get("design"))} older={Boolean(query.get("version"))} />
    </Shell>
  );
}
