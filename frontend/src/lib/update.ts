/** The form that adds missing data to a finished report: what it asks, and what it sends. Pure functions. */
import type { Goal, UpdateForm, UpdateRequest } from "@/api/types";
import { securityOf } from "@/screens/new-case/form";
import type { Price } from "./price";
import { gapShort } from "./report";

export const FIELD_NAMES = {
  amount: "Amount",
  tenor_months: "Term in months",
  interest_rate: "Interest rate, % a year",
  purpose: "Purpose",
  facility_type: "Type of loan",
  repayment_source: "Source of repayment",
  security: "Security or guarantor",
};
export type FieldName = keyof typeof FIELD_NAMES;
export type Answers = { fields: Record<FieldName, string>; currency: string; price: Price; texts: Record<string, string> };
const LOAN: FieldName[] = ["amount", "tenor_months", "purpose", "interest_rate", "facility_type", "repayment_source", "security"];

/** 0.065 is 6.5, without a float's 6.500000000000001. */
const percentOf = (fraction: string | null | undefined) => (fraction ? String(Number((Number(fraction) * 100).toFixed(4))) : "");
export const rateProblem = (rate: string) => (rate.trim() === "" || (/^\d{1,2}(\.\d{1,4})?$/.test(rate.trim()) && Number(rate) > 0) ? null : "Use a number above 0 and below 100, such as 6.5.");

/** What the case already says. */
export function startOf({ details }: UpdateForm): Answers {
  return {
    fields: {
      amount: (details.amount ?? "").split(".")[0]!,
      tenor_months: details.tenor_months ? String(details.tenor_months) : "",
      interest_rate: percentOf(details.interest_rate),
      purpose: details.purpose ?? "",
      facility_type: details.facility_type ?? "",
      repayment_source: details.repayment_source ?? "",
      security: [...new Set([details.collateral, details.guarantor].filter(Boolean))].join(", "),
    },
    currency: details.currency ?? "HKD",
    price: { amount: details.share_price ?? "", currency: details.share_price_currency ?? "HKD", day: details.share_price_date ?? "", source: details.share_price_source ?? "Yahoo Finance" },
    texts: {},
  };
}

export const answersOf = (old: Answers, name: FieldName, value: string, currency?: string): Answers => ({ ...old, fields: { ...old.fields, [name]: value }, ...(currency && name === "amount" && { currency }) });

/** The fields that fill a gap come first. The other loan details are one click away, and points without a field get a line to type in. */
export function groupsOf(form: UpdateForm, goal: Goal): { needed: FieldName[]; others: FieldName[]; questions: { gap_id: string; name: string }[] } {
  const start = startOf(form).fields;
  const asked = new Set(form.items.flatMap((item) => item.fields));
  const all: FieldName[] = goal === "lender" ? LOAN : [];
  const needed = all.filter((name) => asked.has(name) && !start[name]);
  const seen = new Set<string>();
  const questions = form.items.filter((item) => !item.fields.length).map((item) => ({ gap_id: item.gap_id, name: gapShort(item.item) })).filter(({ name }) => !seen.has(name.toLowerCase()) && seen.add(name.toLowerCase()));
  return { needed, others: goal === "lender" ? all.filter((name) => !needed.includes(name)) : [], questions };
}

/** Only what is new, so an untouched field never counts as an answer. */
export function toUpdate(form: UpdateForm, answers: Answers): UpdateRequest {
  const start = startOf(form);
  const changed = (name: FieldName) => answers.fields[name].trim() !== start.fields[name] && answers.fields[name].trim() !== "";
  const text = (name: FieldName) => (changed(name) ? answers.fields[name].trim() : undefined);
  const details: NonNullable<UpdateRequest["details"]> = { no_security: false };
  if (changed("amount") || (answers.fields.amount && answers.currency !== start.currency)) Object.assign(details, { amount: answers.fields.amount, currency: answers.currency });
  if (changed("tenor_months")) details.tenor_months = Number(answers.fields.tenor_months);
  if (changed("interest_rate")) details.interest_rate = String(Number((Number(answers.fields.interest_rate) / 100).toFixed(6)));
  if (changed("facility_type")) details.facility_type = answers.fields.facility_type as typeof details.facility_type;
  details.purpose = text("purpose");
  details.repayment_source = text("repayment_source");
  if (changed("security")) {
    const security = securityOf(answers.fields.security);
    Object.assign(details, security, { no_security: !security.collateral && !security.guarantor });
  }
  const { price } = answers;
  if (price.amount && Object.entries(price).some(([name, value]) => value !== start.price[name as keyof Price])) Object.assign(details, { share_price: price.amount, share_price_currency: price.currency, share_price_date: price.day, share_price_source: price.source.trim() || undefined });
  return { details, answers: Object.entries(answers.texts).flatMap(([gap_id, words]) => (words.trim() ? [{ gap_id, text: words.trim() }] : [])) };
}

export const filled = ({ details, answers }: UpdateRequest): boolean => Boolean(answers?.length) || Object.values(details ?? {}).some((value) => value !== undefined && value !== false);
