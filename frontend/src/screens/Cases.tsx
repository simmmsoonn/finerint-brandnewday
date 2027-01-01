"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { useCases } from "@/api/hooks";
import type { Case } from "@/api/types";
import { Cross, DetectiveDuck, GoalIcon } from "@/components/icons";
import { Loading, Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { casePath, caseTitle, shortName } from "@/lib/words";
import { DeleteCase } from "./cases/DeleteCase";
import { MarketBar } from "./cases/MarketBar";
import { caseLine, caseStatus, pickCases, readyWords, type Order } from "./cases/status";
import "@/styles/cases.css";

export function Cases() {
  const cases = useCases();
  return (
    <Shell page="cases">
      <MarketBar />
      {cases.data ? <List cases={cases.data} /> : cases.isError ? <Problem error={cases.error} retry={() => void cases.refetch()} /> : <Loading words="Opening your cases…" />}
    </Shell>
  );
}

function List({ cases }: { cases: Case[] }) {
  const [search, setSearch] = useState("");
  const [order, setOrder] = useState<Order>("recent");
  const [leaving, setLeaving] = useState<Case | null>(null);
  const shown = useMemo(() => pickCases(cases, search, order), [cases, search, order]);
  return (
    <main className="home">
      <div className="row">
        <div className="grow">
          <h1>My cases</h1>
          {cases.length > 0 && <p className="hint">{readyWords(cases)}</p>}
        </div>
        {cases.length > 0 && (
          <>
            <input className="field" style={{ width: 220 }} type="search" aria-label="Search cases" placeholder="Search" value={search} onChange={(event) => setSearch(event.target.value)} />
            <select className="field" style={{ width: 160 }} aria-label="Sort cases" value={order} onChange={(event) => setOrder(event.target.value as Order)}>
              <option value="recent">Most recent</option>
              <option value="name">Company name</option>
            </select>
          </>
        )}
        <Link className="btn main" href="/cases/new">
          New case
        </Link>
      </div>
      {cases.length === 0 ? (
        <section className="empty">
          <DetectiveDuck />
          <h2>No cases yet</h2>
          <p>Pick a Hong Kong company and what you&apos;re deciding. We&apos;ll check it, with a source for every fact.</p>
          <Link className="btn main" href="/cases/new">
            Start your first case
          </Link>
        </section>
      ) : (
        <>
          <p className="sr" role="status">
            {search.trim() && `${shown.length} of ${cases.length} cases shown`}
          </p>
          {shown.length > 0 ? (
            <ul className="cards">
              {shown.map((item) => (
                <Card key={item.id} item={item} onDelete={() => setLeaving(item)} />
              ))}
              <li className="another">
                <Link href="/cases/new">
                  <b aria-hidden>+</b>
                  <span>Check another company</span>
                  <small>Lending, a start-up or listed shares</small>
                </Link>
              </li>
            </ul>
          ) : (
            <p className="nomatch">
              No case matches “{search.trim()}”.{" "}
              <button className="linkish" type="button" onClick={() => setSearch("")}>
                Show all cases
              </button>
            </p>
          )}
        </>
      )}
      {leaving && <DeleteCase key={leaving.id} item={leaving} onClose={() => setLeaving(null)} />}
    </main>
  );
}

function Card({ item, onDelete }: { item: Case; onDelete: () => void }) {
  const status = caseStatus(item);
  return (
    <li className="card">
      <div className="chead">
        <span className="gicon">
          <GoalIcon goal={item.goal} size={24} />
        </span>
        <span className={`tag ${status.tone}`}>{status.words}</span>
      </div>
      <h2>
        <Link href={casePath(item)}>{shortName(item.company.legal_name)}</Link>
      </h2>
      <p className="hint">{caseLine(item)}</p>
      <button className="del" type="button" aria-label={`Delete ${caseTitle(item)}`} title="Delete this case" onClick={onDelete}>
        <Cross />
      </button>
    </li>
  );
}
