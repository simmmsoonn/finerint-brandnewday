import { useRouter } from "next/navigation";
import { useStartRun } from "@/api/hooks";
import { Confirm } from "@/components/Confirm";
import { ErrorNote } from "@/components/Page";
import { answered, finalDecision, missing, notPublished, olderVersion, plain } from "@/lib/report";
import { AddMissing } from "./AddMissing";
import { DesignPicker } from "./DesignPicker";
import { useData } from "./parts";
import { VersionPicker } from "./VersionPicker";

/** The right side: the decision's limits, what is still open, and what a person can do next. */
export function Decision() {
  const { view } = useData();
  const { verdict, report, coverage } = view;
  const { id, goal, stage } = view.case;
  const router = useRouter();
  const again = useStartRun(id);
  const gaps = missing(view);
  const unpublished = notPublished(view);
  const changes = finalDecision(view)?.would_change_verdict ?? [];
  const older = olderVersion(view);
  const ready = stage === "finished" && verdict && report;
  return (
    <aside className="panel stack" aria-label="Decision">
      <section className="stack" style={{ gap: 12 }}>
        <h2>Decision</h2>
        <dl className="facts dec">
          <div className="best">
            <dt>{verdict ? "Best result allowed" : "Result"}</dt>
            <dd>{verdict?.best_verdict_label ?? "No decision yet"}</dd>
          </div>
          {verdict && (
            <div>
              <dt>Confidence</dt>
              <dd>
                <span className={`conf ${verdict.confidence}`}>{verdict.confidence.charAt(0).toUpperCase() + verdict.confidence.slice(1)}</span>
              </dd>
            </div>
          )}
          {coverage.length > 0 && (
            <div>
              <dt>Questions answered</dt>
              <dd>
                {answered(view)} of {coverage.length}
              </dd>
            </div>
          )}
          {report && (
            <div>
              <dt>Report</dt>
              <dd>
                <VersionPicker view={view} />
              </dd>
            </div>
          )}
        </dl>
        {verdict?.settled_because && <p className="note">{plain(verdict.settled_because, view.ratios)}</p>}
      </section>
      {verdict && verdict.conditions.length > 0 && <Bullets title="Conditions" items={verdict.conditions.map((condition) => plain(condition, view.ratios))} />}
      {changes.length > 0 && (goal === "equity" || !verdict?.conditions.length) && <Bullets title="What would change it" items={changes} most={3} />}
      {gaps.length > 0 && <Bullets title="Still missing" items={gaps} most={6} />}
      {unpublished.length > 0 && <Bullets title="Not published by the company" items={unpublished} most={2} />}
      {ready && (
        <div className="stack" style={{ gap: 8 }}>
          <DesignPicker id={id} version={older} />
          {view.edited && <p className="hint">You have an edited copy. It opens in any design.</p>}
        </div>
      )}
      {verdict && !older && <AddMissing current={view.case} some={gaps.length > 0} />}
      {!older && <Confirm
        className="btn wide again"
        label={again.isPending ? "Starting…" : "Run again"}
        title="Run the research again?"
        words="This repeats the whole research. It takes 10 to 20 minutes and uses the same files and facts. The decision, ratios and findings on this screen are worked out again."
        action="Run again"
        disabled={again.isPending}
        onConfirm={() => again.mutate(undefined, { onSuccess: () => router.push(`/cases/${id}/research`) })}
      />}
      <ErrorNote error={again.error} />
    </aside>
  );
}

function Bullets({ title, items, most = items.length }: { title: string; items: string[]; most?: number }) {
  const list = (some: string[]) => (
    <ul className="bul">
      {some.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
  return (
    <section>
      <h3>{title}</h3>
      {list(items.slice(0, most))}
      {items.length > most && (
        <details id={`more-${title.toLowerCase().replaceAll(" ", "-")}`}>
          <summary className="hint">{items.length - most} more</summary>
          {list(items.slice(most))}
        </details>
      )}
    </section>
  );
}
