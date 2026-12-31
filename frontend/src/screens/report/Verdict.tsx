import { useMemo } from "react";
import { endStop, keyTests, onlyPart, plain, shortSummary } from "@/lib/report";
import { plural } from "@/lib/words";
import { RatioCite, Said, Tag, useData } from "./parts";

/** The decision in a few words, with its notice always beside it. */
export function Verdict() {
  const { view } = useData();
  const { verdict } = view;
  const only = onlyPart(view);
  const summary = shortSummary(view);
  if (!verdict)
    return (
      <section className="verdict">
        <div className="row">
          <Tag word={view.case.verdict_notice} tone="" />
        </div>
        <h1>No decision yet</h1>
        <p>
          {view.case.stage_reason ? `${endStop(view.case.stage_reason)} ` : ""}
          {view.facts.length ? `This is what is known so far: ${plural(view.facts.length, "fact")} from ${plural(new Set(view.facts.map((fact) => fact.document_id)).size, "source")}.` : "No fact was saved yet."}
        </p>
        {view.report && <p className="hint">The text below is from version {view.report.version} of the report, which this run hasn&apos;t replaced.</p>}
      </section>
    );
  // These reasons only name what is missing, such as "Share price at the cut-off date"
  const lacking = verdict.rule_used.startsWith("Too little information") ? "These figures are missing or not from a trusted source: " : "";
  const said = lacking + verdict.rule_reasons.filter((reason) => reason !== "No row above applies").map((reason) => endStop(plain(reason, view.ratios))).join(" ");
  const namesQuestions = verdict.rule_reasons.some((reason) => /\b(?:COM|LEN|EQ|STA|USER)-\d+/.test(reason));
  const openQuestions = () => document.getElementById("coverage")?.setAttribute("open", "");
  const reasons = said !== lacking && (
    <>
      {said}
      {namesQuestions && (
        <>
          {" "}
          <a href="#coverage" onClick={openQuestions}>
            See the questions
          </a>
          .
        </>
      )}
    </>
  );
  return (
    <section className="verdict">
      <div className="row">
        <Tag word={verdict.notice} tone="" />
      </div>
      <h1>Model result: {verdict.label}</h1>
      <p>
        {only && <b>{only} </b>}
        {summary.length ? summary.map((sentence) => <span key={sentence.id}><Said sentence={sentence} /> </span>) : reasons}
      </p>
      {(summary.length > 0 || verdict.missing_information) && (
        <p>
          {summary.length > 0 && reasons && (
            <>
              <b>Why:</b> {reasons}{" "}
            </>
          )}
          {verdict.missing_information && "Information is missing, so this can change once it arrives."}
        </p>
      )}
      <p className="hint">{verdict.disclosure}</p>
    </section>
  );
}

/** The tests that decide the result. */
export function KeyTests() {
  const { view, facts } = useData();
  const tests = useMemo(() => keyTests(view, facts), [view, facts]);
  if (!tests.length) return null;
  return (
    <div className="tests">
      {tests.map((test) => (
        <section className="test" key={test.question}>
          <h3>{test.question}</h3>
          <p className="big">
            {test.big} {test.tag && <Tag {...test.tag} />}
          </p>
          <p className="hint">
            {test.hint} {test.ratio && <RatioCite ratio={test.ratio} />}
          </p>
        </section>
      ))}
    </div>
  );
}
