"use client";
import Link from "next/link";
import { useState } from "react";
import type { Company, Plan } from "@/api/types";
import { choices, fromHongKong, listedAs, mustChoose, nameAndCode, proofOf } from "@/lib/company";

/** Asks which company is meant, or whether it is the right one. Approving the plan confirms the company that is shown. */
export function CompanyCheck({ plan, notStartup, busy, onConfirm }: { plan: Plan; notStartup: boolean; busy: boolean; onConfirm: (company: Company) => void }) {
  const { company } = plan;
  const [asked] = useState(!company.confirmed_by_user); // It stays after the answer, so the answer can be changed
  const [known] = useState(() => choices(company, plan.company_matches));
  const [typed] = useState(() => (mustChoose(company) ? company : null)); // Only a name, without any record
  if (!asked && !notStartup) return null;
  const local = typed && (
    <button className="btn" type="button" disabled={busy} aria-pressed={company.confirmed_by_user && nameAndCode(company) === nameAndCode(typed)} onClick={() => onConfirm(fromHongKong(typed))}>
      {typed.legal_name}, registered in Hong Kong
    </button>
  );
  const refused = (
    <>
      <p>
        <b>{company.legal_name} is not a start-up</b>
      </p>
      <p>{listedAs(company)} To research it, start a new case and choose “Lend to it” or “Buy its shares”.</p>
    </>
  );

  if (known.length > 1) {
    return (
      <div className="msg" aria-live="polite">
        <div className="grow">
          {notStartup ? (
            refused
          ) : (
            <>
              {company.confirmed_by_user && (
                <p>
                  <b>We&apos;ll research {nameAndCode(company)}</b>
                </p>
              )}
              <p>{proofOf(company)}</p>
            </>
          )}
        </div>
        <div className="row" role="group" aria-label="Companies that match">
          {known.map((match, index) => (
            <button key={index} className="btn" type="button" disabled={busy} aria-pressed={company.confirmed_by_user && nameAndCode(match) === nameAndCode(company) && proofOf(match) === proofOf(company)} onClick={() => onConfirm(match)}>
              {nameAndCode(match)}
            </button>
          ))}
          {local}
        </div>
      </div>
    );
  }
  if (notStartup)
    return (
      <div className="msg" role="status">
        <div className="grow">{refused}</div>
        <Link className="btn" href="/cases/new">
          Start a new case
        </Link>
      </div>
    );
  const shown = company.confirmed_by_user ? company : known[0]!;
  const unknown = !shown.confirmed_by_user && mustChoose(shown);
  return (
    <div className={shown.confirmed_by_user ? "msg good" : "msg"} aria-live="polite">
      <div className="grow">
        <p>
          <b>{shown.confirmed_by_user ? `We'll research ${nameAndCode(shown)}` : unknown ? `Is ${shown.legal_name} registered in Hong Kong?` : `Is ${nameAndCode(shown)} the right company?`}</b>
        </p>
        <p>{proofOf(shown)}</p>
      </div>
      {!shown.confirmed_by_user && !unknown && (
        <button className="btn" type="button" disabled={busy} onClick={() => onConfirm(shown)}>
          Yes, this one
        </button>
      )}
      {!shown.confirmed_by_user && local}
      <Link className="btn" href="/cases/new">
        Not this one?
      </Link>
    </div>
  );
}
