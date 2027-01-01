/** The share price. The server looks it up, and a person can check it at the link or type their own. */
import { shownCode } from "./company";

export type Price = { amount: string; currency: string; day: string; source: string };
export const NO_PRICE: Price = { amount: "", currency: "HKD", day: "", source: "Yahoo Finance" };
/** The sources of a price that the app fetched itself, and how to name them. The backend writes the same words: app/rules/prices.py. */
const AUTOMATIC: Record<string, string> = { "Yahoo Finance, found automatically": "Yahoo Finance", "Marketstack closing price": "the market data service Marketstack" };
export const foundAt = (source: string | null | undefined): string | undefined => AUTOMATIC[source ?? ""];
export const PRICE_CURRENCIES = ["HKD", "RMB", "USD"];

/** "0700" is https://finance.yahoo.com/quote/0700.HK/. Null if there is no Hong Kong stock code, so a wrong page is never offered. */
export function yahooLink(code: string | null | undefined): string | null {
  const shown = shownCode(code);
  return /^\d{4,5}$/.test(shown) && Number(shown) > 0 ? `https://finance.yahoo.com/quote/${shown}.HK/` : null;
}

/** A counter from 80000 to 89999 is traded in renminbi beside the Hong Kong dollar one. */
export const listingCurrency = (code: string | null | undefined): string => (/^8\d{4}$/.test(shownCode(code)) ? "RMB" : "HKD");

/** What the boxes should hold now that the price service has answered. Null: leave them as they are. typed: the person wrote or emptied a price, which is never replaced. */
export function filledPrice(price: Price, found: { available: boolean; price?: string | null; currency?: string | null; day?: string | null; source?: string | null } | undefined, typed: boolean): Price | null {
  const own = Boolean(foundAt(price.source));
  if (!own && (typed || price.amount)) return null;
  if (found?.available && found.price && found.day && found.source) {
    const next = { amount: found.price, currency: found.currency ?? price.currency, day: found.day, source: found.source };
    return own && price.amount === next.amount && price.day === next.day && price.currency === next.currency && price.source === next.source ? null : next;
  }
  return own ? { ...NO_PRICE, currency: price.currency } : null; // It was of another company or day
}

/** Digits and one point only, such as 348.20. */
export const cleanPrice = (text: string) => text.replace(/[^\d.]/g, "").replace(/(\..*)\./g, "$1").slice(0, 14);

export function priceProblem({ amount, day }: Price, asOf: string): { amount?: string; day?: string } {
  if (!amount) return {};
  return {
    ...(Number(amount) > 0 ? {} : { amount: "Enter a price above zero." }),
    ...(!day ? { day: "Add the date of this price." } : day > asOf ? { day: "This is after the date in “Use information up to”. Enter the closing price on or before that date." } : {}),
  };
}

/** A weekday before the date. Public holidays are checked by the server, so this only catches the clear cases. */
export function looksOld({ amount, day }: Price, asOf: string): boolean {
  if (!amount || !day || !asOf || day > asOf) return false;
  let last = Date.parse(asOf);
  const weekend = (time: number) => [0, 6].includes(new Date(time).getUTCDay());
  for (let steps = 0; steps < 5; steps += 1) {
    do last -= 86_400_000;
    while (weekend(last));
  }
  return Date.parse(day) < last;
}

/** Price x number of shares, such as "HKD 3,187.7 billion", so a typing mistake is easy to see. Null without both. Only shown, never calculated with. */
export function wholeValue(amount: string, currency: string, count: string | null | undefined): string | null {
  const value = Number(amount) * Number(count ?? "");
  if (!Number.isFinite(value) || value <= 0) return null;
  const [size, word] = value >= 1e9 ? [1e9, "billion"] : [1e6, "million"];
  return `${currency} ${(value / size).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} ${word}`;
}
