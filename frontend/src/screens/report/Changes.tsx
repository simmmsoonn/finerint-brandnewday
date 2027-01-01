import { leftOut, periodWords } from "@/lib/report";
import { Cite, Tag, useData } from "./parts";

/** The newest results beside the same months a year before. Code works them out, so a bad quarter is never left out. */
export function Changes() {
  const { view, facts } = useData();
  const { changes } = view;
  if (!changes?.length) return null;
  const notes = leftOut(view);
  return (
    <section id="changes">
      <h2 style={{ marginBottom: 8 }}>What changed since the last annual accounts</h2>
      <div className="scroll">
        <table className="t">
          <thead>
            <tr>
              <th scope="col" style={{ width: "38%" }}>Figure</th>
              <th scope="col" style={{ width: "22%" }}>Now</th>
              <th scope="col" style={{ width: "22%" }}>A year earlier</th>
              <th scope="col" style={{ width: "18%" }}>Source</th>
            </tr>
          </thead>
          <tbody>
            {changes.map((change) => {
              const fact = facts.get(change.fact_ids[0] ?? "");
              return (
                <tr key={change.name}>
                  <th scope="row">
                    {change.name}
                    <small className="when">{periodWords(change.period)}</small>
                  </th>
                  <td>
                    <span className="n">{change.now}</span> {change.worse && <Tag word={change.turned_negative ? "Turned negative" : "Worse"} tone="medium" />}
                  </td>
                  <td>{change.before ?? "Not found"}</td>
                  <td>{fact && <Cite fact={fact} />}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="hint">These figures stand beside the ratios below. {notes.length ? "The newest ones aren't included in them:" : ""}</p>
      {notes.map((note) => (
        <p className="hint" key={note}>
          {note}.
        </p>
      ))}
    </section>
  );
}
