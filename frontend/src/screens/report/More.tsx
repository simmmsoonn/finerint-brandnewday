import type { Section } from "@/api/types";
import { gapName, itemName } from "@/lib/figures";

import { amount, answered, byHand, endStop, finalDecision, period, plain, section, SECTIONS } from "@/lib/report";
import { plural, type Tone } from "@/lib/words";
import { Cite, Fold, Said, Tag, useData } from "./parts";

const STATUS: Record<string, { word: string; tone: Tone }> = { verified: { word: "Verified", tone: "ok" }, single_source: { word: "One source", tone: "ok" }, conflicting: { word: "Sources disagree", tone: "medium" }, not_found: { word: "Not found", tone: "medium" }, no_access: { word: "No access", tone: "medium" }, open: { word: "Open", tone: "" } };

/** The rest of the written report, folded away: nothing in it is lost, and nothing competes with the result. */
export function More() {
  const { view } = useData();
  const { verdict } = view;
  const changes = finalDecision(view)?.would_change_verdict ?? [];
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
      <Written name="decision_summary">
        {verdict && (
          <p>
            <b>Rule used:</b> {endStop(verdict.rule_used)} {verdict.rule_reasons.map((reason) => endStop(plain(reason, view.ratios))).join(" ")}
          </p>
        )}
      </Written>
      <Written name="risks_and_changes">
        {changes.length > 0 && (
          <>
            <h4>What would change the result</h4>
            <ul className="bul">
              {changes.map((change) => (
                <li key={change}>{change}</li>
              ))}
            </ul>
          </>
        )}
      </Written>
      <Written name="contradictions" />
      <Written name="analysis" />
      <Written name="company_snapshot">
        {(view.case.assumptions ?? []).length > 0 && (
          <>
            <h4>What we assumed</h4>
            <ul className="bul">
              {view.case.assumptions!.map((assumption) => (
                <li key={assumption}>{assumption}</li>
              ))}
            </ul>
          </>
        )}
      </Written>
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
                  <Tag {...(STATUS[question.status ?? "open"] ?? STATUS.open!)} />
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

/** One written section, with a source beside each fact. */
function Written({ name, children }: { name: Section["key"]; children?: React.ReactNode }) {
  const { view } = useData();
  const sentences = (section(view, name)?.sentences ?? []).filter((sentence) => !view.verdict || name !== "decision_summary" || byHand(view, sentence) || sentence.text.startsWith("The numbers behind it:"));
  if (!sentences.length && !children) return null;
  return (
    <Fold id={name} title={SECTIONS[name]}>
      {sentences.length > 0 && (
        <ul className="bul">
          {sentences.map((sentence) => (
            <li key={sentence.id}>
              <Said sentence={sentence} />
            </li>
          ))}
        </ul>
      )}
      {children}
    </Fold>
  );
}
