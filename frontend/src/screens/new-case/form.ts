/** What the New case form holds, and how it becomes the request that makes a case. */
import type { CompanyMatch, Goal, NewCase } from "@/api/types";
import type { Price } from "@/lib/price";
import { shortName } from "@/lib/words";

export type Borrower = NonNullable<NewCase["borrower_type"]>;
export type Facility = NonNullable<NonNullable<NewCase["intake"]>["facility_type"]>;
export type Loan = { currency: string; amount: string; months: string; purpose: string; facility: Facility | ""; repayment: string; security: string };
export const EMPTY_LOAN: Loan = { currency: "HKD", amount: "", months: "", purpose: "", facility: "", repayment: "", security: "" };

export const GOAL_CARDS: { goal: Goal; title: string; question: string }[] = [
  { goal: "lender", title: "Lend to it", question: "Can it repay?" },
  { goal: "equity", title: "Buy its shares", question: "Worth the price?" },
  { goal: "startup", title: "Back a start-up", question: "Are claims proven?" },
];
export const BORROWERS: { value: Borrower; label: string }[] = [
  { value: "large", label: "Large company" },
  { value: "sme", label: "SME" },
  { value: "startup", label: "Start-up" },
  { value: "new_business", label: "New business" },
];
export const FACILITIES: { value: Facility; label: string }[] = [
  { value: "working_capital", label: "Working capital" },
  { value: "general", label: "General" },
  { value: "equipment", label: "Equipment" },
  { value: "property", label: "Property" },
];

/** Whole units only: "50,000,000.00" is 50000000, never a hundred times more. */
export const digitsOf = (text: string) => text.split(".")[0]!.replace(/\D/g, "").replace(/^0+/, "").slice(0, 15);
export const withCommas = (digits: string) => digits.replace(/\B(?=(\d{3})+$)/g, ",");
/** "09698.HK" is looked up as "9698". On the screen it is shownCode. */
export const plainCode = (code: string | null | undefined) => (code ?? "").trim().replace(/\.HK$/i, "").replace(/^0+(?=\d)/, "");

export const monthsProblem = (months: string) => (months === "" || (/^\d+$/.test(months) && Number(months) >= 1 && Number(months) <= 600) ? null : "Use a whole number from 1 to 600.");

export function dateProblem(date: string, today: string): string | null {
  if (!date) return "Choose a date.";
  return date > today ? "This date can't be in the future." : null;
}

/** A case with a past date can only use files that are known to be from before it. */
export function publishedProblem(published: string, asOf: string, today: string): string | null {
  if (published && published > asOf) return "It was published after the date in “Use information up to”, so this case can't use it.";
  if (published && published > today) return "This date can't be in the future.";
  return !published && asOf < today ? "Add its date, because this case only uses information up to a past date." : null;
}

const plainName = (name: string) => name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
/** "Tencent Holdings Limited" and "Tencent Limited" are both "tencent" to a person who types a name. */
const core = (name: string) => plainName(name).replace(/\b(?:the|limited|ltd|plc|inc|corp|corporation|company|co|holdings?|group|incorporated)\b/g, " ").replace(/\s+/g, " ").trim();

/**
 * The match that is most likely meant. The one company listed in Hong Kong under the typed name comes first, because an unknown "Tencent Limited"
 * is never what somebody means by "Tencent". Without one, an exact name counts only if its Hong Kong link is proven and no other match is listed: "Lippo" can
 * be Lippo Limited or the listed Lippo China Resources. Otherwise the person chooses from all of them.
 */
export function clearMatch(matches: CompanyMatch[], typed: string): CompanyMatch | null {
  if (matches.length === 1) return matches[0]!;
  const same = matches.filter((match) => core(match.company.legal_name) === core(typed));
  const listed = same.filter((match) => match.company.listed_on_hkex);
  if (listed.length === 1) return listed[0]!;
  const exact = same.filter((match) => plainName(shortName(match.company.legal_name)) === plainName(shortName(typed)) && match.in_scope);
  return exact.length === 1 && !matches.some((match) => match.company.listed_on_hkex) ? exact[0]! : null;
}

export type Chosen = { match: CompanyMatch } | { typedName: string; typedCode: string };
export type Form = { goal: Goal; company: Chosen; borrower: Borrower; asOf: string; worry: string; loan: Loan; price?: Price };

const words = (text: string) => text.trim() || undefined;
const NO_SECURITY = /^(none|no|nil|n\/?a|unsecured|no security|not secured|-+)\.?$/i;

/** One box holds both, but a promise by a person or a parent company isn't security, and the backend counts any "collateral" as a secured loan. */
export function securityOf(text: string): { collateral?: string; guarantor?: string } {
  const typed = words(text);
  if (!typed || NO_SECURITY.test(typed)) return {};
  const parts = typed.split(/\s*(?:[,;+&]|\band\b)\s*/i).filter((part) => part && !NO_SECURITY.test(part));
  const promises = parts.filter((part) => /guarant/i.test(part));
  if (!promises.length) return { collateral: typed };
  const assets = parts.filter((part) => !/guarant/i.test(part));
  // "Guaranteed by A and B Limited" is one promise. Only words that name an asset count as security beside it
  const secured = assets.filter((part) => /propert|mortgage|building|flat|office|land|machine|equipment|vehicle|ship|stock|inventor|receivable|invoice|deposit|cash|share|gold|charge|pledge|asset/i.test(part));
  return { guarantor: secured.length ? promises.join(", ") : typed, collateral: secured.length ? secured.join(", ") : undefined };
}

export function toNewCase(form: Form, today: string): NewCase {
  const { goal, company, loan } = form;
  const match = "match" in company ? company.match.company : null;
  const intake: NonNullable<NewCase["intake"]> = { known_concerns: words(form.worry) };
  if (goal === "lender") {
    Object.assign(intake, {
      amount: loan.amount || undefined,
      currency: loan.amount ? loan.currency : undefined,
      tenor_months: loan.months ? Number(loan.months) : undefined,
      purpose: words(loan.purpose),
      facility_type: loan.facility || undefined,
      repayment_source: words(loan.repayment),
      ...securityOf(loan.security),
    } satisfies typeof intake);
  }
  if (goal === "equity" && form.price?.amount) {
    const { amount, currency, day, source } = form.price;
    Object.assign(intake, { share_price: amount, share_price_currency: currency, share_price_date: day, share_price_source: words(source) } satisfies typeof intake);
  }
  return {
    goal,
    company_type: "ordinary",
    company_name: match?.legal_name ?? ("typedName" in company ? company.typedName.trim() : ""),
    stock_code: match ? match.stock_code : ("typedCode" in company && plainCode(company.typedCode)) || undefined,
    company: match ?? undefined,
    borrower_type: goal === "lender" ? form.borrower : undefined,
    as_of_date: form.asOf === today ? undefined : form.asOf, // The server knows its own today, which can differ around midnight
    intake,
  };
}
