import type { Case } from "@/api/types";
import { Shell } from "@/components/Shell";
import { screenOf } from "@/lib/words";
import { CardSkeleton } from "./CardSkeleton";
import { PlanSkeleton } from "./PlanSkeleton";
import { ReportSkeleton } from "./ReportSkeleton";
import { ResearchSkeleton } from "./ResearchSkeleton";

/** The screen that a case is about to open on, by its stage. So nothing else flashes by on the way there. */
export function StageSkeleton({ current }: { current: Case }) {
  const screen = screenOf(current.stage);
  if (screen === "report")
    return (
      <Shell page="report" current={current} step="report">
        <ReportSkeleton goal={current.goal} />
      </Shell>
    );
  if (screen === "research")
    return (
      <Shell page="progress" current={current} step="research">
        <ResearchSkeleton />
      </Shell>
    );
  if (screen === "plan")
    return (
      <Shell page="plan" current={current} step="plan">
        <PlanSkeleton current={current} />
      </Shell>
    );
  return (
    <Shell page="state" current={current} step={screen === "ended" ? "research" : "plan"}>
      <CardSkeleton kept={screen === "ended"} />
    </Shell>
  );
}
