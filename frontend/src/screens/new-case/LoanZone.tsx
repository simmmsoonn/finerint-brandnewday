"use client";
import { useId, useState } from "react";
import { digitsOf, FACILITIES, monthsProblem, withCommas, type Facility, type Loan } from "./form";

export function LoanZone({ loan, setLoan }: { loan: Loan; setLoan: (loan: Loan) => void }) {
  const [more, setMore] = useState(false);
  const id = useId();
  const set = (changes: Partial<Loan>) => setLoan({ ...loan, ...changes });
  const problem = monthsProblem(loan.months);
  return (
    <section className="zone" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>The loan</h2>
      <div className="fields">
        <label>
          Amount
          <span className="amt">
            <select className="field" aria-label="Currency" value={loan.currency} onChange={(event) => set({ currency: event.target.value })}>
              <option>HKD</option>
              <option>USD</option>
              <option>RMB</option>
            </select>
            <input className="field" aria-label="Amount" inputMode="numeric" placeholder="50,000,000" value={withCommas(loan.amount)} onChange={(event) => set({ amount: digitsOf(event.target.value) })} />
          </span>
        </label>
        <label>
          Term in months
          <input className="field" inputMode="numeric" placeholder="36" maxLength={4} value={loan.months} onChange={(event) => set({ months: event.target.value.trim() })} aria-invalid={Boolean(problem)} aria-describedby={problem ? `${id}-months` : undefined} />
          {problem && (
            <small className="under wrong" id={`${id}-months`} role="alert">
              {problem}
            </small>
          )}
        </label>
        <label>
          Purpose
          <input className="field" placeholder="What the money is for" maxLength={500} value={loan.purpose} onChange={(event) => set({ purpose: event.target.value })} />
        </label>
      </div>
      {more && (
        <div className="fields" id={`${id}-more`}>
          <label>
            Type of loan
            <select className="field" value={loan.facility} onChange={(event) => set({ facility: event.target.value as Facility | "" })}>
              <option value="">Not set</option>
              {FACILITIES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Source of repayment
            <input className="field" placeholder="Operating cash" maxLength={500} value={loan.repayment} onChange={(event) => set({ repayment: event.target.value })} />
          </label>
          <label>
            Security or guarantor
            <input className="field" placeholder="Property, or none" maxLength={500} value={loan.security} onChange={(event) => set({ security: event.target.value })} />
          </label>
        </div>
      )}
      <div className="row">
        <p className="hint grow">No details yet? Leave these blank and we&apos;ll check the company alone.</p>
        <button className="more" type="button" aria-expanded={more} aria-controls={more ? `${id}-more` : undefined} onClick={() => setMore(!more)}>
          {more ? "Fewer details" : "More loan details"}
        </button>
      </div>
    </section>
  );
}
