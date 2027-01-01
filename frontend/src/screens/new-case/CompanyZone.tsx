"use client";
import { useId, useRef } from "react";
import { Tick } from "@/components/icons";
import type { CompanyMatch } from "@/api/types";
import { shownCode } from "@/lib/company";
import { shortName } from "@/lib/words";
import { BORROWERS, type Borrower } from "./form";
import type { CompanySearch } from "./useCompany";

type Props = {
  company: CompanySearch;
  lending: boolean;
  borrower: Borrower;
  setBorrower: (value: Borrower) => void;
  asOf: string;
  setAsOf: (value: string) => void;
  asOfProblem: string | null;
  today: string;
  worry: string;
  setWorry: (value: string) => void;
};

export function CompanyZone({ company, lending, borrower, setBorrower, asOf, setAsOf, asOfProblem, today, worry, setWorry }: Props) {
  const id = useId();
  const found = company.status === "found";
  const listed = Boolean(company.foundCode);
  return (
    <section className="zone" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>The company</h2>
      <div className="nm">
        <label>
          Company name
          <span className="box">
            <input className={found ? "field ok" : "field"} value={company.name} onChange={(event) => company.typeName(event.target.value)} placeholder="Start typing a name" autoComplete="off" maxLength={300} />
            {found && <Tick />}
            {company.status === "looking" && <span className="spin" aria-hidden />}
          </span>
        </label>
        <label>
          Stock code
          <span className="box">
            <input className={found && listed ? "field ok" : "field"} value={company.code} onChange={(event) => company.typeCode(event.target.value)} onBlur={company.leaveCode} placeholder={!found ? "Filled in for you" : company.match?.company.listed_on_hkex === false ? "Not listed in Hong Kong" : "No code found"} autoComplete="off" maxLength={20} />
            {found && listed && <Tick />}
          </span>
        </label>
      </div>
      <Answer company={company} />
      <div className="fields">
        {lending && (
          <label>
            Size of borrower
            <select className="field" value={listed ? "large" : borrower} disabled={listed} aria-describedby={listed ? `${id}-size` : undefined} onChange={(event) => setBorrower(event.target.value as Borrower)}>
              {BORROWERS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
            {listed && (
              <small className="under" id={`${id}-size`}>
                Listed companies always count as large.
              </small>
            )}
          </label>
        )}
        <label>
          Use information up to
          <input className="field" type="date" value={asOf} max={today} onChange={(event) => setAsOf(event.target.value)} aria-invalid={Boolean(asOfProblem)} aria-describedby={asOfProblem ? `${id}-date` : undefined} />
          {asOfProblem && (
            <small className="under wrong" id={`${id}-date`} role="alert">
              {asOfProblem}
            </small>
          )}
        </label>
      </div>
      <label className="wide">
        Anything you already worry about?
        <input className="field" placeholder="Optional, for example a late filing" maxLength={2000} value={worry} onChange={(event) => setWorry(event.target.value)} />
      </label>
    </section>
  );
}

/** What the public records said, and what the person can do about it. */
function Answer({ company }: { company: CompanySearch }) {
  const place = useRef<HTMLDivElement>(null);
  // The pressed button disappears, so the keyboard's place moves to the answer instead of the top of the page
  const then = (act: () => void) => () => {
    act();
    place.current?.focus();
  };
  const { status, match, matches } = company;
  const [first, ...others] = matches;
  const pick = (item: CompanyMatch) => (
    <button key={`${item.company.legal_name}|${item.company.stock_code}`} className="btn" type="button" title={`${item.company.legal_name}. ${item.proof}`} onClick={then(() => company.choose(item))}>
      {item.company.stock_code ? `${shortName(item.company.legal_name)}, ${shownCode(item.company.stock_code)}` : item.company.legal_name}
    </button>
  );
  return (
    <div className="look" aria-live="polite" ref={place} tabIndex={-1}>
      {status === "looking" && <p className="msg">Looking for the company and its stock code…</p>}
      {status === "found" && match && !company.outside && (
        <div className="msg good">
          <div className="grow">
            <p>
              <b>We&apos;ll research {match.company.legal_name}</b>
            </p>
            <p>{match.proof}</p>
          </div>
          <button className="btn" type="button" onClick={then(() => company.refuse([match]))}>
            Not this one?
          </button>
        </div>
      )}
      {status === "found" && match && company.outside && (
        <div className="msg warnmsg">
          <div className="grow">
            <p>
              <b>We can only check Hong Kong companies</b>
            </p>
            <p>
              {match.company.legal_name} isn&apos;t listed on HKEX and isn&apos;t registered in Hong Kong. {match.proof}
            </p>
          </div>
          <button className="btn" type="button" onClick={then(() => company.refuse([match]))}>
            Not this one?
          </button>
        </div>
      )}
      {status === "choose" && first && (
        <div className="msg pick">
          <p>
            <b>{matches.length > 1 ? "Several companies match. Which one?" : "Is it this one?"}</b>
          </p>
          {/* The records give the best match first */}
          <div className="opts">{pick(first)}</div>
          {others.length > 0 && <div className="opts rest">{others.map(pick)}</div>}
          <button className="more" type="button" onClick={then(() => company.refuse(matches))}>
            None of these
          </button>
        </div>
      )}
      {status === "none" && (
        <div className="msg warnmsg">
          <p className="grow">
            <b>No company confirmed yet.</b> {company.problem ?? "Check the spelling, or type its stock code."}
          </p>
          {company.problem && (
            <button className="btn" type="button" onClick={then(company.again)}>
              Try again
            </button>
          )}
          {company.typedName.length > 1 && (
            <button className="btn" type="button" onClick={then(company.useAsTyped)}>
              Use this name anyway
            </button>
          )}
        </div>
      )}
      {status === "manual" && (
        <div className="msg">
          <div className="grow">
            <p>
              <b>We&apos;ll research “{company.typedName}” as typed</b>
            </p>
            <p>{company.nothing ? "It wasn't found in public records." : "It isn't matched to a public record."}</p>
          </div>
          <button className="btn" type="button" onClick={then(company.change)}>
            Change
          </button>
        </div>
      )}
    </div>
  );
}
