"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { api } from "@/api/client";
import { keys, useEditPlan, useNeeds } from "@/api/hooks";
import type { Case, Need, Plan, ShareCount, SourceDocument } from "@/api/types";
import { ErrorNote } from "@/components/Page";
import { PriceFields, WholeCompany } from "@/components/PriceFields";
import { FILE_ENDINGS } from "@/lib/files";
import { foundAt, cleanPrice, listingCurrency, NO_PRICE, PRICE_CURRENCIES, priceProblem, type Price } from "@/lib/price";
import { day } from "@/lib/report";
import { documentType, plural, today } from "@/lib/words";
import { digitsOf, withCommas } from "./new-case/form";
import { AddFiles } from "./PlanFiles";
import { usePlanUploads } from "./usePlanUploads";

const FILES: Partial<Record<Need["key"], string>> = { annual_report: "annual_report", interim_report: "interim_results", accounts: "", existing_debts: "", cash_and_spending: "", signed_revenue: "", round_terms: "", capital_figures: "" }; // The type of the file, if only one fits
const isFile = (need: Need) => need.key in FILES;
const isPrice = (need: Need) => need.key === "share_price" || need.key === "old_price";

/** What only the person can bring, all asked at once and before the research. Each point can also be left out. */
export function PlanNeeds({ current, plan }: { current: Case; plan: Plan }) {
  const needs = useNeeds(current.id);
  const list = needs.data ?? [];
  if (!list.length) return <ErrorNote error={needs.error} />;
  const files = list.filter(isFile).length;
  const title = files && files === list.length ? `We need ${plural(files, "document")} from you` : `We need ${plural(list.length, "thing")} from you`;
  return (
    <section className="panel stack needs" aria-labelledby="needs-title">
      <div>
        <h2 id="needs-title">{title}</h2>
        <p className="hint">Add {list.length > 1 ? "them" : "it"} for a full result, or go on without {list.length > 1 ? "them" : "it"}. We won&apos;t stop to ask again.</p>
      </div>
      <ul>
        {list.map((need) => (
          <li key={`${need.key} ${need.document_id ?? ""}`}>
            <h3>{need.title}</h3>
            <p>
              {need.key !== "share_price" && `${need.reason} `}
              {need.why}
            </p>
            <p className="hint">
              <b>{need.key.startsWith("wrong") ? "If you leave it:" : "Without it:"}</b> {need.without}
            </p>
            {isFile(need) && <BringFile current={current} need={need} />}
            {isPrice(need) && <BringPrice current={current} shares={plan.share_count} />}
            {need.key === "exchange_rate" && <BringRate current={current} />}
            {need.key === "loan_details" && <BringLoan current={current} />}
            {need.key === "wrong_type" && <FixType current={current} need={need} />}
          </li>
        ))}
      </ul>
    </section>
  );
}

function BringFile({ current, need }: { current: Case; need: Need }) {
  const chooser = useRef<HTMLInputElement>(null);
  const [chosen, setChosen] = useState<File[]>([]);
  const uploads = usePlanUploads(current.id);
  return (
    <div className="row">
      {need.link && (
        <a className="btn" href={need.link} target="_blank" rel="noopener noreferrer">
          {/\.pdf(\?|$)/i.test(need.link) ? "Open the report" : "Open the company's website"}
        </a>
      )}
      <button className="btn" type="button" onClick={() => chooser.current?.click()}>
        Upload the file
      </button>
      {need.none_is_an_answer && <SayNone current={current} need={need} />}
      <input
        ref={chooser}
        type="file"
        hidden
        accept={FILE_ENDINGS}
        aria-label={`Upload the ${need.title}`}
        onChange={(event) => {
          setChosen([...(event.target.files ?? [])]);
          event.target.value = "";
        }}
      />
      {chosen.length > 0 && <AddFiles current={current} files={chosen} type={FILES[need.key] || undefined} onSend={uploads.send} onClose={() => setChosen([])} />}
    </div>
  );
}

/** "None" is an answer too. It is kept as the company's own claim. */
function SayNone({ current, need }: { current: Case; need: Need }) {
  const edit = useEditPlan(current.id);
  return (
    <>
      <button className="btn" type="button" disabled={edit.isPending} onClick={() => edit.mutate({ nothing: need.key as "existing_debts" | "signed_revenue" })}>
        {edit.isPending ? "Saving…" : need.key === "existing_debts" ? "It has no other debts" : "It has no signed revenue yet"}
      </button>
      <ErrorNote error={edit.error} />
    </>
  );
}

function BringLoan({ current }: { current: Case }) {
  const edit = useEditPlan(current.id);
  const { intake } = current;
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("HKD");
  const [purpose, setPurpose] = useState("");
  const save = () => edit.mutate({ loan: { ...(amount && { amount, currency }), ...(purpose.trim().length > 1 && { purpose: purpose.trim() }) } });
  return (
    <>
      <div className="fields price">
        {!intake?.amount && (
          <label>
            Amount
            <span className="amt">
              <select className="field" aria-label="Currency" value={currency} onChange={(event) => setCurrency(event.target.value)}>
                {PRICE_CURRENCIES.map((one) => (
                  <option key={one}>{one}</option>
                ))}
              </select>
              <input className="field" aria-label="Amount" inputMode="numeric" placeholder="50,000,000" value={withCommas(amount)} onChange={(event) => setAmount(digitsOf(event.target.value))} />
            </span>
          </label>
        )}
        {!intake?.purpose && (
          <label>
            Purpose
            <input className="field" maxLength={500} placeholder="What the money is for" value={purpose} onChange={(event) => setPurpose(event.target.value)} />
          </label>
        )}
      </div>
      <div className="row">
        <button className="btn" type="button" disabled={edit.isPending || (!amount && purpose.trim().length < 2)} onClick={save}>
          {edit.isPending ? "Saving…" : "Save"}
        </button>
      </div>
      <ErrorNote error={edit.error} />
    </>
  );
}

/** The price that is used, with its currency, date and source. It can be changed until the plan is approved. */
export function PricePanel({ current, plan }: { current: Case; plan: Plan }) {
  const [changing, setChanging] = useState(false);
  const { intake } = current;
  if (current.goal !== "equity" || !intake?.share_price) return null;
  const currency = intake.share_price_currency ?? "";
  const found = foundAt(intake.share_price_source);
  return (
    <section className="panel stack" aria-labelledby="price-title">
      <div className="row">
        <h2 className="grow" id="price-title">
          Share price
        </h2>
        <button className="btn" type="button" aria-expanded={changing} onClick={() => setChanging(!changing)}>
          {changing ? "Keep it" : "Change"}
        </button>
      </div>
      <p>
        <b>
          {currency} {intake.share_price}
        </b>
        {intake.share_price_date && ` at ${day(intake.share_price_date)}`}
        {found ? `, found automatically on ${found}.` : `${intake.share_price_source ? `, from ${intake.share_price_source}` : ""}. Entered by you.`}
      </p>
      {plan.price_warning && <p className="note">{plan.price_warning}.</p>}
      <WholeCompany amount={intake.share_price} currency={currency} shares={plan.share_count} />
      {changing && <BringPrice current={current} shares={plan.share_count} done={() => setChanging(false)} />}
    </section>
  );
}

/** Only for a currency that the official service doesn't have. */
function BringRate({ current }: { current: Case }) {
  const edit = useEditPlan(current.id);
  const [rate, setRate] = useState("");
  return (
    <>
      <div className="fields">
        <label>
          One unit of the price&apos;s currency is worth
          <input className="field" inputMode="decimal" placeholder="0.85" value={rate} onChange={(event) => setRate(cleanPrice(event.target.value))} />
        </label>
      </div>
      <div className="row">
        <button className="btn" type="button" disabled={edit.isPending || !(Number(rate) > 0)} onClick={() => edit.mutate({ fx_rate: rate })}>
          {edit.isPending ? "Saving…" : "Save the rate"}
        </button>
      </div>
      <ErrorNote error={edit.error} />
    </>
  );
}

function BringPrice({ current, shares, done }: { current: Case; shares?: ShareCount | null; done?: () => void }) {
  const edit = useEditPlan(current.id);
  const asOf = current.as_of_date;
  const [price, setPrice] = useState<Price>({ ...NO_PRICE, currency: listingCurrency(current.company.stock_code) });
  const [checked, setChecked] = useState(false);
  const save = () => {
    setChecked(true);
    if (!price.amount || Object.keys(priceProblem(price, asOf)).length) return;
    edit.mutate({ price: { price: price.amount, currency: price.currency, day: price.day, source: price.source.trim() || null } }, { onSuccess: done });
  };
  return (
    <>
      <PriceFields price={price} setPrice={setPrice} code={current.company.stock_code} asOf={asOf} checked={checked} past={asOf < today()} shares={shares} />
      <div className="row">
        <button className="btn" type="button" disabled={edit.isPending || !price.amount} onClick={save}>
          {edit.isPending ? "Saving…" : "Save the price"}
        </button>
      </div>
      <ErrorNote error={edit.error} />
    </>
  );
}

function FixType({ current, need }: { current: Case; need: Need }) {
  const client = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const change = async () => {
    setBusy(true);
    setError(null);
    try {
      await api<SourceDocument>(`/api/cases/${current.id}/documents/${need.document_id}`, { method: "PATCH", body: { document_type: need.suggested_type } });
      await Promise.all([client.invalidateQueries({ queryKey: keys.needs(current.id) }), client.invalidateQueries({ queryKey: keys.documents(current.id) })]);
    } catch (problem) {
      setError(problem);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <div className="row">
        <button className="btn" type="button" disabled={busy} onClick={() => void change()}>
          {busy ? "Changing…" : `Change it to ${documentType(need.suggested_type ?? "other").toLowerCase()}`}
        </button>
      </div>
      <ErrorNote error={error} />
    </>
  );
}
