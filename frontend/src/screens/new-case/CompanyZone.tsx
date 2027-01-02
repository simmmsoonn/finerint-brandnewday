"use client";
import { useId, useRef } from "react";
import { Tick } from "@/components/icons";
import type { CompanyMatch } from "@/api/types";
import { listedAs, shownCode } from "@/lib/company";
import { shortName } from "@/lib/words";
import { BORROWERS, type Borrower } from "./form";
import type { CompanySearch } from "./useCompany";

type Props = {
  company: CompanySearch;
  /** Start-ups have no stock code to ask for. */
  coded: boolean;
  /** It is listed, and the decision is about a start-up. */
  notStartup: boolean;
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

export function CompanyZone({ company, coded, notStartup, lending, borrower, setBorrower, asOf, setAsOf, asOfProblem, today, worry, setWorry }: Props) {
  const id = useId();
  const found = company.status === "found" && !notStartup;
  const listed = Boolean(company.foundCode);
  return (
    <section className="zone" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>The company</h2>
      <div className={coded ? "nm" : "nm alone"}>
        <label>
          Company name
          <span className="box">
            <input className={found ? "field ok" : "field"} value={company.name} onChange={(event) => company.typeName(event.target.value)} placeholder="Start typing a name" autoComplete="off" maxLength={300} />
            {found && <Tick />}
            {company.status === "looking" && <span className="spin" aria-hidden />}
          </span>
        </label>
        {coded && (
          <label>
            Stock code
            <span className="box">
              <input className={found && listed ? "field ok" : "field"} value={company.code} onChange={(event) => company.typeCode(event.target.value)} onBlur={company.leaveCode} placeholder={company.status === "checking" ? "Getting it…" : !found ? "Filled in for you" : company.match?.company.listed_on_hkex === false ? "Not listed in Hong Kong" : "No code found"} autoComplete="off" maxLength={20} />
              {found && listed && <Tick />}
              {company.status === "checking" && <span className="spin" aria-hidden />}
            </span>
          </label>
        )}
      </div>
      <Answer company={company} coded={coded} notStartup={notStartup} />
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
function Answer({ company, coded, notStartup }: { company: CompanySearch; coded: boolean; notStartup: boolean }) {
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
      {company.fromList ? shortName(item.company.legal_name) : item.company.stock_code ? `${shortName(item.company.legal_name)}, ${shownCode(item.company.stock_code)}` : item.company.legal_name}
    </button>
  );
  return (
    <div className="look" aria-live="polite" ref={place} tabIndex={-1}>
      {status === "checking" && <p className="msg">Confirming {company.name} and its stock code…</p>}
      {status === "looking" && <p className="msg">Looking for the company{coded && " and its stock code"}…</p>}
      {status === "found" && match && notStartup && (
        <div className="msg warnmsg">
          <div className="grow">
            <p>
              <b>{match.company.legal_name} is not a start-up</b>
            </p>
            <p>{listedAs(match.company)} To research it, choose “Lend to it” or “Buy its shares” above.</p>
          </div>
          <button className="btn" type="button" onClick={then(() => company.refuse([match]))}>
            Not this one?
          </button>
        </div>
      )}
      {status === "found" && match && !company.outside && !notStartup && (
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
      {status === "found" && match && company.outside && !notStartup && (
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
        <div className="msg pick" role="group" aria-label={matches.length > 1 ? "Companies that match" : undefined}>
          {matches.length === 1 && (
            <p>
              <b>Is it this one?</b>
            </p>
          )}
          {/* The records give the best match first */}
          <div className="opts">{pick(first)}</div>
          {others.length > 0 && <div className="opts rest">{others.map(pick)}</div>}
          {company.fromList && (
            <button className="linkish" type="button" onClick={then(company.searchWider)}>
              Not here? Search companies that aren&apos;t listed
            </button>
          )}
          {!company.fromList && company.typedName.length > 1 && (
            <button className="linkish" type="button" onClick={then(company.useAsTyped)}>
              Not here? Use “{company.typedName}” as typed
            </button>
          )}
        </div>
      )}
      {status === "none" && (
        <div className="msg warnmsg">
          <p className="grow">
            <b>No company confirmed yet.</b> {company.problem ?? (coded ? "Check the spelling, or type its stock code." : "Check the spelling.")}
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
