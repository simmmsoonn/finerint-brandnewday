import Link from "next/link";
import type { Claim } from "@/api/types";
import { claimCounts, sourceHref } from "@/lib/report";
import type { Tone } from "@/lib/words";
import { Cite, Tag, useData } from "./parts";

const LABELS: Record<NonNullable<Claim["label"]>, { word: string; tone: Tone; order: number }> = { contradicted: { word: "Contradicted", tone: "high", order: 0 }, proven: { word: "Proven", tone: "ok", order: 1 }, unproven: { word: "Unproven", tone: "medium", order: 2 }, untested: { word: "Untested", tone: "", order: 3 } };

/** Every claim of the pitch or of management, with the result of its test. */
export function Claims() {
  const { view, facts } = useData();
  if (!view.claims.length) return null;
  const count = claimCounts(view.claims);
  const sorted = view.claims.toSorted((one, two) => LABELS[one.label ?? "untested"].order - LABELS[two.label ?? "untested"].order);
  return (
    <section id="claims">
      <div className="row" style={{ marginBottom: 10 }}>
        <h2 className="grow">{view.case.goal === "startup" ? "What the pitch says" : "What the company says"}</h2>
        <Tag word={`${count.proven} proven`} tone="ok" />
        <Tag word={`${count.unproven} unproven`} tone="medium" />
        <Tag word={`${count.contradicted} contradicted`} tone={count.contradicted ? "high" : ""} />
        {count.untested > 0 && <Tag word={`${count.untested} untested`} tone="" />}
      </div>
      <ul className="claims">
        {sorted.map((claim) => {
          const { word, tone } = LABELS[claim.label ?? "untested"];
          const evidence = (claim.evidence_fact_ids ?? []).map((id) => facts.get(id)).find(Boolean);
          return (
            <li key={claim.id}>
              <Tag word={word} tone={tone} />
              <b>{claim.text}</b>
              {evidence ? (
                <Cite fact={evidence} />
              ) : (
                <Link className="cite" href={`${sourceHref(view.case.id, claim.page_id)}?claim=${claim.id}`} title={claim.quote}>
                  The claim
                </Link>
              )}
              {claim.reason && <p>{claim.reason}</p>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
