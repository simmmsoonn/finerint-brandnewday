"use client";
import { useRouter } from "next/navigation";
import { useId, useRef, useState } from "react";
import { ApiError } from "@/api/client";
import { useUpdateForm, useUpdateReport } from "@/api/hooks";
import type { Case, UpdateForm } from "@/api/types";
import { ErrorNote } from "@/components/Page";
import { PriceFields } from "@/components/PriceFields";
import { Dialog } from "@/screens/Dialog";
import { FilesZone, typeOf } from "@/screens/new-case/FilesZone";
import { digitsOf, FACILITIES, monthsProblem, publishedProblem, withCommas } from "@/screens/new-case/form";
import { useFiles } from "@/screens/new-case/useMakePlan";
import { AddMissingSkeleton } from "@/screens/skeletons/AddMissingSkeleton";
import { answersOf, type Answers, FIELD_NAMES, filled, groupsOf, rateProblem, startOf, toUpdate } from "@/lib/update";
import { priceProblem } from "@/lib/price";
import { today as hongKongToday } from "@/lib/words";
import "@/styles/add-missing.css";

/** "Run again", but only with what was missing: the facts stay, nothing is searched again, and it takes a few minutes. */
export function AddMissing({ current, some }: { current: Case; some: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="btn wide" type="button" onClick={() => setOpen(true)}>
        {some ? "Add missing data and update" : "Add data and update"}
      </button>
      {open && (
        <Dialog title={some ? "Add what was missing" : "Add to this report"} onClose={() => setOpen(false)}>
          <Body current={current} close={() => setOpen(false)} />
        </Dialog>
      )}
    </>
  );
}

function Body({ current, close }: { current: Case; close: () => void }) {
  const form = useUpdateForm(current.id);
  if (!form.data) return form.error ? <ErrorNote error={form.error} /> : <AddMissingSkeleton />;
  if (!form.data.possible) return <p>This case has no decision yet, so only “Run again” helps.</p>;
  return <Fields current={current} form={form.data} close={close} />;
}

function Fields({ current, form, close }: { current: Case; form: UpdateForm; close: () => void }) {
  const router = useRouter();
  const box = useRef<HTMLFormElement>(null);
  const id = useId();
  const [today] = useState(hongKongToday);
  const [answers, setAnswers] = useState<Answers>(() => startOf(form));
  const [checked, setChecked] = useState(false);
  const [nothing, setNothing] = useState(false);
  const files = useFiles("Update the report");
  const update = useUpdateReport(current.id);
  const { needed, others, questions } = groupsOf(form, current.goal);
  const asOf = current.as_of_date ?? today;
  const busy = files.step !== null || update.isPending || update.isSuccess;

  const send = async () => {
    if (busy) return;
    const wrong = monthsProblem(answers.fields.tenor_months) || rateProblem(answers.fields.interest_rate) || Object.keys(priceProblem(answers.price, asOf)).length > 0 || files.files.some((item) => !typeOf(item, current.goal) || publishedProblem(item.publishedOn, asOf, today));
    setChecked(true);
    if (wrong) {
      requestAnimationFrame(() => box.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus());
      return;
    }
    const body = toUpdate(form, answers);
    const empty = !filled(body) && !files.files.length && !form.unfinished;
    setNothing(empty);
    if (empty) return;
    if (!(await files.send(current.id))) return;
    update.mutate(body, { onSuccess: () => router.push(`/cases/${current.id}/research`) });
  };
  const field = (name: keyof Answers["fields"]) => <Field key={name} name={name} answers={answers} set={(value, currency) => setAnswers(answersOf(answers, name, value, currency))} />;
  return (
    <form
      ref={box}
      className="addm"
      onSubmit={(event) => {
        event.preventDefault();
        void send();
      }}
    >
      <p className="hint">Takes about 3 to 5 minutes. We keep the facts we have and don&apos;t search the web again. Fill in only what you know.</p>
      {form.unfinished && <p className="note">Your last update didn&apos;t finish. Press “Update the report” to go on with it. What you added is kept.</p>}
      <fieldset disabled={busy}>
        {needed.length > 0 && (
          <section>
            <h3>The loan</h3>
            <div className="fields">{needed.map(field)}</div>
          </section>
        )}
        {others.length > 0 && (
          <details>
            <summary>{needed.length ? "Change other loan details" : current.intake?.amount ? "Change the loan" : "Ask about a loan"}</summary>
            <div className="fields">{others.map(field)}</div>
          </details>
        )}
        {current.goal === "equity" && (
          <section>
            <h3>The share price</h3>
            <PriceFields price={answers.price} setPrice={(price) => setAnswers({ ...answers, price })} code={current.company.stock_code} asOf={asOf} checked={checked} past={asOf < today} shares={form.share_count} />
          </section>
        )}
        {questions.length > 0 && (
          <section>
            <h3>Other missing points</h3>
            {questions.map((item) => (
              <label className="ask" key={item.gap_id}>
                {item.name}
                <input className="field" maxLength={500} aria-describedby={`${id}-proof`} value={answers.texts[item.gap_id] ?? ""} onChange={(event) => setAnswers({ ...answers, texts: { ...answers.texts, [item.gap_id]: event.target.value } })} />
              </label>
            ))}
            <p className="hint" id={`${id}-proof`}>
              What you type is shown as “not checked”. Add a file below if you have one that proves it.
            </p>
          </section>
        )}
        <FilesZone goal={current.goal} files={files.files} setFiles={files.setFiles} remove={(item) => void files.remove(item)} asOf={asOf} today={today} busy={busy} sending={files.step !== null} checked={checked} />
      </fieldset>
      {nothing && (
        <p className="note" role="alert">
          Fill in at least one point, or add a file.
        </p>
      )}
      <ErrorNote error={files.error ?? (update.error instanceof ApiError && update.error.code === "nothing_new" ? new Error("This is already in the report. Change something, or add a file.") : update.error)} />
      <div className="ends">
        <button className="btn" type="button" disabled={busy} onClick={close}>
          Cancel
        </button>
        <button className="btn main" type="submit" disabled={busy}>
          {files.step ?? (busy ? "Starting…" : "Update the report")}
        </button>
      </div>
    </form>
  );
}

const PLACEHOLDERS: Partial<Record<keyof Answers["fields"], string>> = { amount: "50,000,000", tenor_months: "36", interest_rate: "6.5", purpose: "What the money is for", repayment_source: "Operating cash", security: "Property, or none" };

function Field({ name, answers, set }: { name: keyof Answers["fields"]; answers: Answers; set: (value: string, currency?: string) => void }) {
  const id = useId();
  const value = answers.fields[name];
  const problem = name === "tenor_months" ? monthsProblem(value) : name === "interest_rate" ? rateProblem(value) : null;
  if (name === "facility_type")
    return (
      <label>
        {FIELD_NAMES[name]}
        <select className="field" value={value} onChange={(event) => set(event.target.value)}>
          <option value="">Not set</option>
          {FACILITIES.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </select>
      </label>
    );
  const money = name === "amount";
  const { currency } = answers;
  const input = (
    <input
      className="field"
      aria-label={money ? FIELD_NAMES[name] : undefined}
      inputMode={money || name === "interest_rate" ? "decimal" : name === "tenor_months" ? "numeric" : undefined}
      placeholder={PLACEHOLDERS[name]}
      maxLength={name === "tenor_months" ? 4 : 500}
      value={name === "amount" ? withCommas(value) : value}
      onChange={(event) => set(name === "amount" ? digitsOf(event.target.value) : event.target.value)}
      aria-invalid={Boolean(problem)}
      aria-describedby={problem ? `${id}-wrong` : undefined}
    />
  );
  return (
    <label>
      {FIELD_NAMES[name]}
      {money ? (
        <span className="amt">
          <select className="field" aria-label="Currency" value={currency} onChange={(event) => set(value, event.target.value)}>
            {[...new Set(["HKD", "USD", "RMB", currency])].map((one) => (
              <option key={one}>{one}</option>
            ))}
          </select>
          {input}
        </span>
      ) : (
        input
      )}
      {problem && (
        <small className="wrong" id={`${id}-wrong`} role="alert">
          {problem}
        </small>
      )}
    </label>
  );
}
