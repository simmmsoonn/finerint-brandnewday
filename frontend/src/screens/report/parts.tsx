/** Small pieces that the report's parts share. */
import Link from "next/link";
import { createContext, use, type ReactNode } from "react";
import type { Fact, Ratio, ReportView, Sentence } from "@/api/types";
import { chipText, sourceHref } from "@/lib/report";
import type { Tone } from "@/lib/words";

export type Data = { view: ReportView; facts: Map<string, Fact> };
const Report = createContext<Data | null>(null);
export const ReportData = Report.Provider;
export function useData(): Data {
  const data = use(Report);
  if (!data) throw new Error("This part needs the report's data around it");
  return data;
}

export const Tag = ({ word, tone }: { word: string; tone: Tone }) => <span className={tone ? `tag ${tone}` : "tag"}>{word}</span>;

/** A small link to the page that shows a fact. */
export function Cite({ fact, ratio }: { fact: Fact; ratio?: Ratio }) {
  const { view } = useData();
  const page = fact.citation.pages[0];
  return (
    <Link className="cite" href={sourceHref(view.case.id, fact.page_id, fact.id, ratio?.id)} aria-label={`Open source: ${fact.citation.label}${page?.text ? `, page ${fact.page_number}` : ""}`} title={page?.detail}>
      {chipText(fact.citation)}
    </Link>
  );
}

/** The page of a ratio's first figure. Some ratios use only what the person typed in. */
export function RatioCite({ ratio }: { ratio: Ratio }) {
  const { facts } = useData();
  const first = (ratio.input_fact_ids ?? []).map((id) => facts.get(id)).find(Boolean);
  return first ? <Cite fact={first} ratio={ratio} /> : null;
}

const PROBLEMS = { unsupported: "Not supported by its source", partly_supported: "Only partly supported", supported: null };

export function Cites({ sentence }: { sentence: Sentence }) {
  const { view, facts } = useData();
  const several = (view.citations[sentence.id] ?? []).length > 1;
  const pages = (view.citations[sentence.id] ?? []).flatMap((citation) => citation.pages.map((page) => ({ page, citation }))).slice(0, 4);
  const ratio = pages.length ? undefined : view.ratios.find((item) => sentence.ratio_ids?.includes(item.id) && item.input_fact_ids?.some((id) => facts.has(id)));
  return (
    <>
      {pages.map(({ page, citation }) => (
        <span key={page.page_id}>
          {" "}
          <Link className="cite" href={sourceHref(view.case.id, page.page_id, page.fact_id)} aria-label={`Open source: ${citation.label}${page.text ? `, ${page.text}` : ""}`} title={page.detail}>
            {several && page.text ? `${citation.label}, ${page.text}` : page.text || citation.label}
          </Link>
        </span>
      ))}
      {ratio && (
        <>
          {" "}
          <RatioCite ratio={ratio} />
        </>
      )}
    </>
  );
}

/** One sentence of the report with its sources, and a mark if its source doesn't support it. */
export function Said({ sentence }: { sentence: Sentence }) {
  const problem = sentence.citation_result ? PROBLEMS[sentence.citation_result] : null;
  return (
    <>
      {sentence.text}
      <Cites sentence={sentence} />
      {problem && (
        <>
          {" "}
          <span className="tag medium" title={sentence.citation_reason ?? undefined}>
            {problem}
          </span>
        </>
      )}
    </>
  );
}

/** A quiet part of the report that opens on a click. */
export const Fold = ({ id, title, note, children }: { id: string; title: string; note?: string; children: ReactNode }) => (
  <details className="fold" id={id}>
    <summary>
      <h2>{title}</h2>
      {note && <span className="hint">{note}</span>}
    </summary>
    <div className="inside">{children}</div>
  </details>
);
