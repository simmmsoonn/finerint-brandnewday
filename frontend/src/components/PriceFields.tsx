"use client";
import { useId } from "react";
import type { ShareCount } from "@/api/types";
import { cleanPrice, looksOld, PRICE_CURRENCIES, priceProblem, wholeValue, yahooLink, type Price } from "@/lib/price";
import "@/styles/price.css";

/** Boxes for the share price, with the link to look it up and the reason why the app doesn't do that itself. */
export function PriceFields({ price, setPrice, code, asOf, checked, past, shares }: { price: Price; setPrice: (price: Price) => void; code: string | null | undefined; asOf: string; checked: boolean; past: boolean; shares?: ShareCount | null }) {
  const id = useId();
  const link = yahooLink(code);
  const problem = priceProblem(price, asOf);
  const wrong = { amount: problem.amount, day: checked || price.day ? problem.day : undefined };
  return (
    <div className="price">
      <div className="fields">
        <label>
          {past ? "Closing price" : "Current share price"}
          <span className="amt">
            <select className="field" aria-label="Currency of the price" value={price.currency} onChange={(event) => setPrice({ ...price, currency: event.target.value })}>
              {PRICE_CURRENCIES.map((one) => (
                <option key={one}>{one}</option>
              ))}
            </select>
            <input className="field" aria-label={past ? "Closing price" : "Current share price"} inputMode="decimal" placeholder="12.50" value={price.amount} onChange={(event) => setPrice({ ...price, amount: cleanPrice(event.target.value), day: price.day || asOf })} aria-invalid={Boolean(wrong.amount)} aria-describedby={wrong.amount ? `${id}-amount` : undefined} />
          </span>
          {wrong.amount && (
            <small className="wrong" id={`${id}-amount`} role="alert">
              {wrong.amount}
            </small>
          )}
        </label>
        <label>
          Price date
          <input className="field" type="date" max={asOf} value={price.day} onChange={(event) => setPrice({ ...price, day: event.target.value })} aria-invalid={Boolean(wrong.day)} aria-describedby={wrong.day ? `${id}-day` : undefined} />
          {wrong.day && (
            <small className="wrong" id={`${id}-day`} role="alert">
              {wrong.day}
            </small>
          )}
        </label>
        <label>
          Where is it from?
          <input className="field" maxLength={200} value={price.source} onChange={(event) => setPrice({ ...price, source: event.target.value })} />
        </label>
      </div>
      <WholeCompany amount={price.amount} currency={price.currency} shares={shares} />
      {looksOld(price, asOf) && <p className="note">This price looks old. Check if there is a newer one.</p>}
      <p className="whyprice">
        <b>Why do I need to enter this?</b> Our AI agent can&apos;t collect live share prices, because many price websites don&apos;t allow it. Please open the link, check the {past ? "closing price on or before that date" : "latest price"}, and enter it here with its date.{" "}
        {link ? (
          <a href={link} target="_blank" rel="noopener noreferrer">
            Open this stock on Yahoo Finance
          </a>
        ) : (
          <span>Add the stock code first, and the link appears here.</span>
        )}
      </p>
    </div>
  );
}

/** Price x number of shares, beside the price. */
export function WholeCompany({ amount, currency, shares }: { amount: string; currency: string; shares?: ShareCount | null }) {
  const whole = wholeValue(amount, currency, shares?.count);
  if (!whole || !shares) return null;
  return (
    <p className="whole" aria-live="polite">
      {currency} {amount} × {Number(shares.count).toLocaleString("en-US")} shares = <b>{whole}</b> for the whole company. If that looks wrong, check the price. <small>Number of shares: {shares.source}.</small>
    </p>
  );
}
