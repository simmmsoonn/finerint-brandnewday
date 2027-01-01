import { useMemo } from "react";
import type { Ratio } from "@/api/types";
import { findRatio, levelTag, ratioRows, periodWords, ratioText, webOnly } from "@/lib/report";
import { plural } from "@/lib/words";
import { RatioCite, Tag, useData } from "./parts";

export function Ratios() {
  const { view, facts } = useData();
  const { shown, missing } = useMemo(() => ratioRows(view.ratios), [view.ratios]);
  if (!shown.length && !missing.length) return null;
  const untrusted = webOnly(view);
  const starred = shown.some((ratio) => ratio.capped);
  return (
    <section id="ratios">
      <h2 style={{ marginBottom: 8 }}>Ratios</h2>
      {untrusted >= 5 && missing.length > shown.length && (
        <p className="note" style={{ marginBottom: 12 }}>
          <b>{plural(untrusted, "figure")} stood only on web pages.</b> We quote them, but don&apos;t trust them enough to calculate with. To get these ratios, start a new case and add the company&apos;s annual report to the plan.
        </p>
      )}
      {shown.length > 0 && (
        <div className="scroll">
          <table className="t">
            <thead>
              <tr>
                <th scope="col" style={{ width: "44%" }}>Ratio</th>
                <th scope="col" style={{ width: "19%" }}>Result</th>
                <th scope="col" style={{ width: "22%" }}>Level</th>
                <th scope="col" style={{ width: "15%" }}>Source</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((ratio) => (
                <Row key={ratio.id} ratio={ratio} result={ratioText(ratio, facts)} newer={view.ratios.find((other) => other.code === ratio.code && other.variant?.startsWith("at 20"))} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {starred && <p className="hint">* There is no professional benchmark for this ratio, so it can&apos;t be worse than a Warning.</p>}
      <Stress />
      {missing.length > 0 && (
        <details className="quiet" id="ratios-missing">
          <summary>{plural(missing.length, "ratio")} not calculated, because a figure wasn&apos;t found</summary>
          <ul className="bul">
            {missing.map((ratio) => (
              <li key={ratio.id}>
                {ratio.name}
                {ratio.notes?.length ? <span className="hint">. {ratio.notes.join(". ")}</span> : null}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

/** newer: the same ratio from a newer balance sheet, which the result doesn't include. */
function Row({ ratio, result, newer }: { ratio: Ratio; result: string; newer?: Ratio }) {
  const level = levelTag(ratio.level);
  return (
    <tr>
      <th scope="row">
        {ratio.name}
        {ratio.capped && "*"}
        {ratio.estimate && ", estimate"}
        {ratio.period && <small className="when">{periodWords(ratio.period)}</small>}
      </th>
      <td>
        <span className="n">{result}</span>
        {newer && (
          <small className="when">
            {newer.display} {periodWords(newer.variant!).replace("At", "at")}
          </small>
        )}
      </td>
      <td>{level ? <Tag {...level} /> : "No level"}</td>
      <td>
        <RatioCite ratio={ratio} />
      </td>
    </tr>
  );
}

/** The three cover ratios again, if things get worse. Only a lender's report has these cases. */
function Stress() {
  const { view, facts } = useData();
  const rows = ["L1", "L16", "L17"].flatMap((code) => {
    const cases = ["base", "downside", "severe"].map((name) => findRatio(view.ratios, code, name));
    return cases[1]?.value != null ? [cases] : [];
  });
  if (!rows.length) return null;
  return (
    <details className="quiet" id="stress">
      <summary>If things get worse</summary>
      <div className="scroll">
        <table className="t">
          <thead>
            <tr>
              <th scope="col" style={{ width: "44%" }}>Ratio</th>
              <th scope="col">Now</th>
              <th scope="col">Downside case</th>
              <th scope="col">Severe case</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((cases) => (
              <tr key={cases[1]!.code}>
                <th scope="row">{cases[1]!.name}</th>
                {cases.map((ratio, index) => (
                  <td key={index}>
                    <span className="n">{ratio ? ratioText(ratio, facts) : "Not found"}</span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
