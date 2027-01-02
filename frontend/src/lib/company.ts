/** Plain words for what public records say about a company. */
import type { Case, Company } from "@/api/types";

const STATES: Record<string, string> = { CA: "California", DE: "Delaware", FL: "Florida", IL: "Illinois", MA: "Massachusetts", MD: "Maryland", NJ: "New Jersey", NV: "Nevada", NY: "New York", OH: "Ohio", PA: "Pennsylvania", TX: "Texas", VA: "Virginia", WA: "Washington" };

/** "KY" is "Cayman Islands" and "US-CA" is "California, United States". A name in words stays as it is. */
export function placeName(place?: string | null): string | null {
  const code = /^([A-Z]{2})(?:-([A-Z0-9]{1,3}))?$/.exec(place?.trim() ?? "");
  if (!code) return place?.trim() || null;
  const country = new Intl.DisplayNames(["en"], { type: "region" }).of(code[1]!) ?? code[1]!;
  const state = code[1] === "US" && code[2] ? STATES[code[2]] : undefined;
  return state ? `${state}, ${country}` : country;
}

/** The exchanges in its SEC record. The backend keeps them only inside its proof. */
export function exchangesOf(company: Company): string | null {
  const named = /SEC as CIK \d+ \(([^)]+)\)/.exec(company.scope_evidence ?? "")?.[1];
  return named && named !== "no exchange listed" ? named : null;
}

/** "9698.HK" is "9698" on the screen, and "700.HK" is "0700": a Hong Kong code is always shown with at least four digits. */
export const shownCode = (code?: string | null): string => code?.trim().replace(/\.HK$/i, "").replace(/^0+(?=\d)/, "").replace(/^\d+$/, (digits) => digits.padStart(4, "0")) ?? "";
export const nameAndCode = (company: Company): string => [company.legal_name, shownCode(company.stock_code)].filter(Boolean).join(", ");

/** "https://www.icbc-ltd.com/en" is "www.icbc-ltd.com". */
const hostOf = (site: string): string => site.replace(/^https?:\/\//i, "").split("/")[0]!;

/** What the records say, without the codes that only a database needs. */
export function proofOf(company: Company): string {
  const place = placeName(company.place_of_registration);
  const said = [company.listed_on_hkex && "Listed on HKEX", place && `Registered in ${place}`, exchangesOf(company) && `Files with the SEC (${exchangesOf(company)})`, company.website && `Its own website: ${hostOf(company.website)}`].filter(Boolean).join(". ");
  return said ? `${said}.` : (company.scope_evidence ?? "");
}

const IDS = ["lei", "cik", "registration_number", "stock_code"] as const;
/** One shared number is enough. A shared name counts only if no number says otherwise. */
const same = (a: Company, b: Company) =>
  IDS.some((key) => a[key] && a[key] === b[key]) || (a.legal_name.trim().toLowerCase() === b.legal_name.trim().toLowerCase() && !IDS.some((key) => a[key] && b[key] && a[key] !== b[key]));

/** Only the name that the person typed, without any record behind it. */
const typedOnly = (company: Company) => !IDS.some((key) => company[key]) && !company.place_of_registration && !company.listed_on_hkex && !company.hong_kong_incorporated;

/** The company of the case first, then every other match once. A typed name isn't a choice when records were found. */
export const choices = (company: Company, matches: Company[]): Company[] =>
  matches.reduce((found, match) => (found.some((other) => same(other, match)) ? found : [...found, match]), typedOnly(company) && matches.length ? [] : [company]);

/** No record shows where it is registered, so the person has to say it, or choose another company, before the plan can start. */
export const mustChoose = (company: Company): boolean => !company.confirmed_by_user && typedOnly(company);

/** The typed company, after the person said that it is registered in Hong Kong. */
export const fromHongKong = (company: Company): Company => ({ ...company, place_of_registration: "Hong Kong", hong_kong_incorporated: true, scope_evidence: "You confirmed that it is registered in Hong Kong" });

/** A company on the stock exchange can't be researched as a start-up. */
export const isListedStartup = (goal: Case["goal"], company?: Company | null): boolean => goal === "startup" && Boolean(company && (company.listed_on_hkex ?? company.stock_code));
export const listedAs = (company: Company): string => `It's listed on the Hong Kong stock exchange${company.stock_code ? ` as ${shownCode(company.stock_code)}` : ""}.`;
