import { gapName, itemName } from "@/lib/figures";

import { amount, answered, endStop, period, plain, section, SECTIONS } from "@/lib/report";
import { plural, type Tone } from "@/lib/words";
import { Cite, Fold, Tag, useData } from "./parts";

const STATUS: Record<string, { word: string; tone: Tone }> = { partly: { word: "Partly confirmed", tone: "medium" }, verified: { word: "Verified", tone: "ok" }, single_source: { word: "One source", tone: "ok" }, conflicting: { word: "Sources disagree", tone: "medium" }, not_found: { word: "Not found", tone: "medium" }, no_access: { word: "No access", tone: "medium" }, open: { word: "Open", tone: "" } };

/** The next steps and the questions we asked, folded away. The rest of the written report opens from the list of designs. */
export function More() {
  const { view } = useData();
  const { verdict } = view;
  const actions = section(view, "actions")?.actions ?? [];
  return (
    <div className="folds">
      {!verdict && view.facts.length > 0 && <FactsSoFar />}
      {actions.length > 0 && (
        <Fold id="actions" title={SECTIONS.actions} note={plural(actions.length, "step")}>
          <div className="scroll">
            <table className="t">
              <thead>
                <tr>
                  <th scope="col" style={{ width: "40%" }}>What</th>
                  <th scope="col" style={{ width: "28%" }}>Why</th>
                  <th scope="col">Who</th>
                  <th scope="col">When</th>
                </tr>
              </thead>
              <tbody>
                {actions.map((action, index) => (
                  <tr key={index}>
                    <th scope="row">{action.what}</th>
                    <td>{action.why}</td>
                    <td>{action.owner}</td>
                    <td>{action.when}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Fold>
      )}
      {view.coverage.length > 0 && (
        <Fold id="coverage" title={SECTIONS.coverage} note={`${answered(view)} of ${view.coverage.length} answered`}>
          {verdict && (
            <p>
              <b>Confidence is {verdict.confidence}.</b> {endStop(verdict.confidence_reason)}
            </p>
          )}
          <ul className="asked">
            {view.coverage.map((question) => {
              const gaps = view.gaps.filter((gap) => gap.question_id === question.id);
              return (
                <li key={question.id}>
                  <Tag {...(STATUS[view.partly_open?.includes(question.id) ? "partly" : (question.status ?? "open")] ?? STATUS.open!)} />
                  <div>
                    <b>{plain(question.text, [])}</b>{" "}
                    <small>
                      {question.id}
                      {question.critical && ", decides the confidence"}
                    </small>
                    {gaps.map((gap) => (
                      <p key={gap.id}>
                        <b>Missing:</b> {endStop(gapName(gap.item))} <b>Next step:</b> {endStop(gap.request)}
                      </p>
                    ))}
                  </div>
                </li>
              );
            })}
          </ul>
        </Fold>
      )}
    </div>
  );
}

/** Without a decision, the facts themselves are the result. */
function FactsSoFar() {
  const { view } = useData();
  return (
    <Fold id="facts" title="Facts found so far" note={plural(view.facts.length, "fact")}>
      <div className="scroll">
        <table className="t">
          <tbody>
            {view.facts.map((fact) => (
              <tr key={fact.id}>
                <th scope="row" style={{ width: "34%" }}>
                  {itemName(fact.item)}
                </th>
                <td>{amount(fact)}</td>
                <td>{period(fact)}</td>
                <td>
                  <Cite fact={fact} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Fold>
  );
}
