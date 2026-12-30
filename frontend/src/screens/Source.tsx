"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef } from "react";
import { usePage, useReport } from "@/api/hooks";
import type { Claim, Fact, PageView, Ratio } from "@/api/types";
import { ErrorNote, Loading, Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { itemName, MEANINGS } from "@/lib/figures";
import { isNumber, paperBlocks, type Piece } from "@/lib/paper";
import { amount, day, endStop, inputs, levelRows, levelTag, limitText, period, ratioText, safeLink, sourceHref, usedIn } from "@/lib/report";
import { documentType } from "@/lib/words";
import { Cite, ReportData, Tag, useData } from "./report/parts";
import { reportPath } from "./report/returning";
import "@/styles/source.css";

/** One stored page beside what it proves: a ratio with its working, one fact, or a claim. */
export function SourceScreen({ id, pageId }: { id: string; pageId: string }) {
  const query = useSearchParams();
  const [factId, ratioId, claimId] = [query.get("fact"), query.get("ratio"), query.get("claim")];
  const page = usePage(id, pageId, factId);
  const report = useReport(id);
  const view = report.data;
  const data = useMemo(() => view && { view, facts: new Map(view.facts.map((fact) => [fact.id, fact])) }, [view]);
  const failed = page.error ?? (data ? null : report.error);

  if (!data || !page.data)
    return (
      <Shell page="source" current={view?.case} step="report">
        {failed ? <Problem error={failed} retry={() => (void page.refetch(), void report.refetch())} /> : <Loading words="Opening the source…" />}
      </Shell>
    );
  const fact = factId ? data.facts.get(factId) : undefined;
  const ratio = ratioId ? data.view.ratios.find((item) => item.id === ratioId) : undefined;
  const claim = claimId ? data.view.claims.find((item) => item.id === claimId) : undefined;
  return (
    <Shell page="source" current={data.view.case} step="report">
      <ReportData value={data}>
        <main className="work reading">
          <Paper shown={page.data} caseId={id} claim={claim} quoted={factId ?? claimId ?? ""} />
          <section className="panel stack" aria-label="What this page shows">
            {ratio ? <RatioSide ratio={ratio} /> : fact ? <FactSide fact={fact} /> : claim ? <ClaimSide claim={claim} /> : <PageSide shown={page.data} />}
            <ErrorNote error={report.error} />
          </section>
          <Uses pageId={pageId} factId={fact?.id} ratioId={ratio?.id} />
        </main>
      </ReportData>
    </Shell>
  );
}

// ------------------------------------------------------------------ the page itself
function Paper({ shown, caseId, claim, quoted }: { shown: PageView; caseId: string; claim?: Claim; quoted: string }) {
  const { page, document: source } = shown;
  const paper = useRef<HTMLDivElement>(null);
  const scan = Boolean(shown.image);
  const claimed = claim?.page_id === page.id ? page.text.indexOf(claim.quote) : -1;
  const [start, end] = claim && claimed >= 0 ? [lettersIn(page.text.slice(0, claimed)), lettersIn(page.text.slice(0, claimed + claim.quote.length))] : [shown.quote_start, shown.quote_end];
  const blocks = useMemo(() => paperBlocks(page.text, start, end), [page.text, start, end]);
  useEffect(() => {
    const box = paper.current;
    if (!box) return;
    const mark = scan ? null : box.querySelector("mark"); // A scan starts at the top, with its picture
    box.scrollTop = mark ? box.scrollTop + mark.getBoundingClientRect().top - box.getBoundingClientRect().top - box.clientHeight / 3 : 0;
  }, [page.id, quoted, scan]);
  const lost = (shown.quote || claim?.page_id === page.id) && start == null;
  const turn = (target: string | null | undefined, words: string) =>
    target ? (
      <Link className="btn" href={sourceHref(caseId, target)} replace scroll={false}>
        {words}
      </Link>
    ) : (
      <button className="btn" type="button" disabled>
        {words}
      </button>
    );
  return (
    <section className="panel stack" aria-label="Source page">
      <div className="row head">
        <div className="grow">
          <h2>{source.title}</h2>
          <small>
            {documentType(source.document_type)} · tier {source.tier} · page {page.number}
          </small>
        </div>
        <Link className="btn" href={reportPath(caseId)} scroll={false} suppressHydrationWarning>
          Close
        </Link>
      </div>
      {lost && <p className="note">The quote couldn&apos;t be marked on this page.</p>}
      <div className="paper" ref={paper} tabIndex={0} role="region" aria-label={`Text of page ${page.number}`}>
        {/* A data address from our own backend, so there is nothing for next/image to load */}
        {shown.image && <img src={shown.image} alt={`Scan of page ${page.number}`} />}
        {shown.image && <p className="hint">The words that were read from this scan:</p>}
        {blocks.map((block, index) =>
          block.kind === "text" ? (
            <p key={index}>
              <Marked pieces={block.pieces} />
            </p>
          ) : (
            <div className="scroll" key={index}>
              <table>
                <tbody>
                  {block.rows.map((cells, row) => (
                    <tr key={row}>
                      {cells.map((pieces, cell) => (
                        <td key={cell} className={isNumber(pieces) ? "num" : undefined}>
                          <Marked pieces={pieces} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ),
        )}
        {!blocks.length && <p className="hint">No text could be read from this page.</p>}
      </div>
      <div className="row" style={{ justifyContent: "space-between" }}>
        {turn(shown.previous_page_id, "Previous page")}
        <span className="hint">
          Page {page.number}
          {shown.page_count ? ` of ${shown.page_count}` : ""}
        </span>
        {turn(shown.next_page_id, "Next page")}
      </div>
    </section>
  );
}

/** Whole characters, as the backend counts them. */
const lettersIn = (text: string) => Array.from(text).length;
const Marked = ({ pieces }: { pieces: Piece[] }) => pieces.map((piece, index) => (piece.marked ? <mark key={index}>{piece.text}</mark> : piece.text));

// ------------------------------------------------------------------ what it proves
function RatioSide({ ratio }: { ratio: Ratio }) {
  const { view, facts } = useData();
  const used = inputs(ratio, facts);
  const level = levelTag(ratio.level);
  const rule = view.levels[ratio.code];
  const meaning = MEANINGS[ratio.code];
  const covenant = ratio.level_source === "covenant";
  const rows = covenant ? [] : levelRows(rule, ratio.code);
  const core = view.case.goal === "lender" && ["L16", "L17", "K2", "K3", "N1"].includes(ratio.code) && rule?.high;
  const versions = [ratio.case_name && ratio.case_name !== "base" ? `${ratio.case_name} case` : "", ratio.variant && ratio.variant !== "main" ? ratio.variant : ""].filter(Boolean).join(", ");
  return (
    <>
      <div>
        <h2>{ratio.name}</h2>
        {versions && <small>{versions.charAt(0).toUpperCase() + versions.slice(1)}</small>}
        <p className="big" style={{ marginTop: 8 }}>
          {ratioText(ratio, facts)} {level && <Tag {...level} />} {ratio.estimate && <Tag word="Estimate" tone="" />}
        </p>
      </div>
      {meaning && <p style={{ fontSize: 17 }}>{meaning}</p>}
      <div>
        <h3 style={{ marginBottom: 8 }}>How we got it</h3>
        {ratio.formula && <p className="formula">{ratio.formula}</p>}
        {used.length > 0 ? (
          <dl className="facts">
            {used.map((fact) => (
              <div key={fact.id}>
                <dt>
                  {itemName(fact.item)} <small>{period(fact)}</small> <Cite fact={fact} ratio={ratio} />
                </dt>
                <dd>{amount(fact)}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="hint">This doesn&apos;t use a figure from a stored page.</p>
        )}
      </div>
      {(ratio.notes?.length ?? 0) > 0 && (
        <div className="note">
          {ratio.notes!.map((note) => (
            <p key={note}>{endStop(note)}</p>
          ))}
        </div>
      )}
      {rows.length > 0 && (
        <div>
          <h3 style={{ marginBottom: 8 }}>Levels</h3>
          <dl className="facts">
            {rows.map((row) => (
              <div key={row.word}>
                <dt>{row.word}</dt>
                <dd>{row.text}</dd>
              </div>
            ))}
            {core && (
              <div>
                <dt>Passes the core test</dt>
                <dd>{limitText(core, rule!.unit)} or more</dd>
              </div>
            )}
          </dl>
          {rule?.note && <p className="hint">{rule.note}</p>}
          {ratio.sector_level && rule?.sector_healthy != null && (
            <p className="hint">
              {rule.sector_name}: the limit for Healthy is {limitText(rule.sector_healthy, rule.unit)}
              {rule.sector_high != null && `, and for High ${limitText(rule.sector_high, rule.unit)}`}. By these levels it would be: {levelTag(ratio.sector_level)?.word}.
            </p>
          )}
          <p className="hint">
            {view.case.review_status}
            {ratio.capped && ". There is no professional benchmark for this ratio, so it can't be worse than a Warning"}
          </p>
        </div>
      )}
      {covenant && <p className="hint">This level comes from a condition in the company&apos;s own loan, not from our draft levels.</p>}
    </>
  );
}

function FactSide({ fact }: { fact: Fact }) {
  const { view } = useData();
  const original = safeLink(fact.citation.pages[0]?.href);
  const document = view.sources.find((item) => item.id === fact.document_id);
  const other = fact.company !== view.case.company.legal_name;
  return (
    <>
      <div>
        <h2>{itemName(fact.item)}</h2>
        {fact.value != null ? <p className="big" style={{ marginTop: 8 }}>{amount(fact)}</p> : <p style={{ marginTop: 8, fontSize: 17 }}>{fact.text_value}</p>}
      </div>
      <Details
        rows={[
          ["Period", period(fact)],
          ["Company", other ? fact.company : ""],
          ["Covers", fact.scope === "company" ? "The company alone" : fact.scope === "segment" ? "One part of the business" : ""],
          ["Note", fact.value != null ? (fact.text_value ?? "") : ""],
          ["Restated", fact.restated ? "Yes, by a later report" : ""],
          ["Publisher", document?.publisher ?? ""],
          ["Published", fact.published_on ? day(fact.published_on) : "Date unknown"],
          ["Kind of source", document ? `${documentType(document.document_type)}, tier ${fact.tier}` : `Tier ${fact.tier}`],
        ]}
      />
      <Quote text={fact.quote} />
      <Original href={original} />
    </>
  );
}

function ClaimSide({ claim }: { claim: Claim }) {
  const word = { proven: "Proven", unproven: "Unproven", contradicted: "Contradicted", untested: "Untested" }[claim.label ?? "untested"];
  return (
    <>
      <div>
        <h2>{claim.text}</h2>
        <p style={{ marginTop: 8 }}>
          <Tag word={word} tone={claim.label === "proven" ? "ok" : claim.label === "contradicted" ? "high" : claim.label === "unproven" ? "medium" : ""} />
        </p>
      </div>
      {claim.reason && <p style={{ fontSize: 17 }}>{claim.reason}</p>}
      <Quote text={claim.quote} />
    </>
  );
}

/** A page that was opened without a fact: what the source is, and which facts came from this page. */
function PageSide({ shown }: { shown: PageView }) {
  const { view } = useData();
  const { document: source, page } = shown;
  const facts = view.facts.filter((fact) => fact.page_id === page.id);
  return (
    <>
      <h2>About this source</h2>
      <Details
        rows={[
          ["Kind of source", `${documentType(source.document_type)}, tier ${source.tier}`],
          ["Publisher", source.publisher ?? ""],
          ["Published", source.published_on ? day(source.published_on) : "Date unknown"],
          [source.kind === "upload" ? "Uploaded" : "Read", day(source.retrieved_at)],
        ]}
      />
      {source.problem && <p className="note">{endStop(source.problem)}</p>}
      <div>
        <h3 style={{ marginBottom: 8 }}>Facts from this page</h3>
        {facts.length ? (
          <ul className="bul">
            {facts.map((fact) => (
              <li key={fact.id}>
                <Link href={sourceHref(view.case.id, page.id, fact.id)} replace scroll={false}>
                  {itemName(fact.item)}
                </Link>
                {fact.value != null && `: ${amount(fact)}`}
              </li>
            ))}
          </ul>
        ) : (
          <p className="hint">The report uses no fact from this page.</p>
        )}
      </div>
      <Original href={safeLink(source.url)} />
    </>
  );
}

const Details = ({ rows }: { rows: [string, string][] }) => (
  <dl className="facts">
    {rows
      .filter(([, value]) => value)
      .map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
  </dl>
);

const Quote = ({ text }: { text: string }) => (
  <div>
    <h3 style={{ marginBottom: 8 }}>The exact words</h3>
    <blockquote>{text}</blockquote>
  </div>
);

const Original = ({ href }: { href: string | null }) =>
  href && (
    <p>
      <a href={href} target="_blank" rel="noopener noreferrer">
        Open the original document<span className="sr"> in a new tab</span>
      </a>
    </p>
  );

function Uses({ pageId, factId, ratioId }: { pageId: string; factId?: string; ratioId?: string }) {
  const { view } = useData();
  const uses = usedIn(view, { pageId, factId, ratioId });
  return (
    <aside className="panel stack" aria-label="Used in">
      {(factId || ratioId) && (
        <>
          <h2>Used in</h2>
          {uses.length ? (
            <ul className="bul">
              {uses.map((use) => (
                <li key={use.label}>
                  <Link href={use.href} replace={use.href.includes("/source/")}>
                    {use.label}
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="hint">The report doesn&apos;t use this directly.</p>
          )}
        </>
      )}
      <Link className="btn wide" href={reportPath(view.case.id)} scroll={false} suppressHydrationWarning>
        Back to report
      </Link>
    </aside>
  );
}
