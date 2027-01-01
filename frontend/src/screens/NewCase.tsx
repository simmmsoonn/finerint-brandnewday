"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import type { Goal } from "@/api/types";
import { GoalIcon } from "@/components/icons";
import { ErrorNote } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { isListedStartup } from "@/lib/company";
import { NO_PRICE, priceProblem, type Price } from "@/lib/price";
import { plural, today as hongKongToday } from "@/lib/words";
import { CompanyZone } from "./new-case/CompanyZone";
import { FilesZone, typeOf } from "./new-case/FilesZone";
import { dateProblem, EMPTY_LOAN, GOAL_CARDS, monthsProblem, publishedProblem, toNewCase, withCommas, type Borrower, type Loan } from "./new-case/form";
import { LoanZone } from "./new-case/LoanZone";
import { PriceZone } from "./new-case/PriceZone";
import { useCompany } from "./new-case/useCompany";
import { useMakePlan } from "./new-case/useMakePlan";
import "@/styles/new-case.css";

export function NewCase() {
  const router = useRouter();
  const [today] = useState(hongKongToday);
  const [goal, setGoal] = useState<Goal>("lender");
  const [borrower, setBorrower] = useState<Borrower>("large");
  const [asOf, setAsOf] = useState(today);
  const [worry, setWorry] = useState("");
  const [loan, setLoan] = useState<Loan>(EMPTY_LOAN);
  const [price, setPrice] = useState<Price>(NO_PRICE);
  const [checked, setChecked] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const company = useCompany(goal !== "startup");
  const plan = useMakePlan();
  const form = useRef<HTMLElement>(null);

  const lending = goal === "lender";
  const { files } = plan;
  const busy = plan.step !== null || leaving;
  const notStartup = isListedStartup(goal, company.match?.company);
  const canPlan = company.value !== null && !company.outside && !notStartup;

  const choose = (next: Goal) => {
    setGoal(next);
    if (next === "startup" && company.code && !company.match) company.typeName(company.name); // Its box disappears, so a code that led nowhere goes too
  };

  const makePlan = async () => {
    if (!company.value || !canPlan || busy) return;
    const wrong = dateProblem(asOf, today) || (lending && monthsProblem(loan.months)) || (goal === "equity" && Object.keys(priceProblem(price, asOf)).length > 0) || files.some((item) => !typeOf(item, goal) || publishedProblem(item.publishedOn, asOf, today));
    setChecked(true);
    if (wrong) {
      requestAnimationFrame(() => form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus());
      return;
    }
    const body = toNewCase({ goal, company: company.value, borrower: company.foundCode ? "large" : borrower, asOf, worry, loan, price }, today);
    const id = await plan.make(body, files);
    if (id) {
      setLeaving(true);
      router.push(`/cases/${id}/plan`);
    }
  };

  const typed = company.value && "typedName" in company.value;
  const summary: [string, string][] = [
    ["Decision", GOAL_CARDS.find((card) => card.goal === goal)!.title],
    ["Company", !canPlan ? "Not confirmed yet" : typed ? `${company.typedName} (not checked)` : [company.match?.company.legal_name, company.foundCode].filter(Boolean).join(", ")],
  ];
  if (goal === "equity") summary.push(["Share price", price.amount ? `${price.currency} ${price.amount}` : "Not given yet"]);
  if (lending) summary.push(["Loan", loan.amount ? `${loan.currency} ${withCommas(loan.amount)}` : "No amount yet"]);
  summary.push(["Files", files.length ? plural(files.length, "file") : "None"]);

  return (
    <Shell page="new-case">
      <main className="home newc" ref={form}>
        <div>
          <h1>What are you deciding?</h1>
          <p className="hint" style={{ marginTop: 6, fontSize: 16 }}>
            Hong Kong companies only.
          </p>
        </div>
        <fieldset className="gcards" aria-label="Your decision" disabled={busy}>
          {GOAL_CARDS.map((card) => (
            <label className="gcard" key={card.goal}>
              <input type="radio" name="goal" checked={goal === card.goal} onChange={() => choose(card.goal)} />
              <GoalIcon goal={card.goal} size={28} />
              <span>
                <b>{card.title}</b>
                <small>{card.question}</small>
              </span>
            </label>
          ))}
        </fieldset>
        <div className="ncols">
          <fieldset className="nleft" aria-label="Details" disabled={busy}>
            <CompanyZone company={company} coded={goal !== "startup"} notStartup={notStartup} lending={lending} borrower={borrower} setBorrower={setBorrower} asOf={asOf} setAsOf={setAsOf} asOfProblem={dateProblem(asOf, today)} today={today} worry={worry} setWorry={setWorry} />
            {lending && <LoanZone loan={loan} setLoan={setLoan} />}
            {goal === "equity" && <PriceZone price={price} setPrice={setPrice} code={company.foundCode} asOf={asOf} today={today} checked={checked} />}
            <FilesZone goal={goal} files={files} setFiles={plan.setFiles} remove={(item) => void plan.remove(item)} asOf={asOf} today={today} busy={busy} sending={plan.step !== null} checked={checked} />
          </fieldset>
          <aside className="sum" aria-label="Your case">
            <h2>Your case</h2>
            <dl>
              {summary.map(([name, value]) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
            <button className="btn main wide" type="button" disabled={!canPlan || busy} onClick={() => void makePlan()}>
              {plan.step ?? (leaving ? "Opening the plan…" : "Make a plan")}
            </button>
            {!canPlan && <p className="hint">{notStartup ? "Choose a start-up, or another decision." : "Confirm the company first."}</p>}
            <ErrorNote error={plan.error} />
            {plan.error !== null && plan.kept.current && <p className="hint">Your case is saved in My cases.</p>}
            <Link className="btn wide" href="/">
              Cancel
            </Link>
            <div className="nexts">
              <h3>What happens next</h3>
              <ol>
                <li>We draft the research questions</li>
                <li>You check and approve them</li>
                <li>The agents write the report, in about 10 to 20 minutes</li>
              </ol>
            </div>
          </aside>
        </div>
      </main>
    </Shell>
  );
}
