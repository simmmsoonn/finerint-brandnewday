import { Changes } from "./Changes";
import { Findings } from "./Findings";
import { More } from "./More";
import { useData } from "./parts";
import { Ratios } from "./Ratios";
import { ShareValue } from "./SharesAnalysis";
import { Claims } from "./StartupAnalysis";
import { KeyTests, Verdict } from "./Verdict";

/** The report for any goal. A part without data for this company leaves itself out. */
export function Analysis() {
  const { view } = useData();
  return (
    <div className="stack tight">
      <Verdict />
      <KeyTests />
      <ShareValue />
      <Claims />
      <Changes />
      <Ratios />
      <Findings />
      <More />
      <p className="hint">AI-generated report. Not reviewed by a person. {view.case.review_status}.</p>
    </div>
  );
}
