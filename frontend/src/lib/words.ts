/** Plain words for the backend's values. */
import type { Case, Finding, Goal, Ratio, SourceDocument, Stage } from "@/api/types";

export const GOAL_NAMES: Record<Goal, string> = { lender: "Lender", equity: "Listed shares", startup: "Start-up" };

/** "GDS Holdings Limited" is "GDS Holdings" in a title. */
export const shortName = (name: string) => name.replace(/[,\s]+(holdings?\s+)?(co\.?,?\s*)?(limited|ltd\.?|inc\.?|corp\.?|corporation|plc)\.?$/i, (whole) => (/holdings?/i.test(whole) ? " Holdings" : "")).trim() || name;

export const caseTitle = (item: Case) => `${shortName(item.company.legal_name)} · ${GOAL_NAMES[item.goal]}`;

/** Where a case opens from the list: the screen that its stage belongs to. */
export function casePath(item: Pick<Case, "id" | "stage">): string {
  const stage: Stage = item.stage ?? "intake";
  if (stage === "intake" || stage === "awaiting_approval" || stage === "out_of_scope") return `/cases/${item.id}/plan`;
  return stage === "finished" ? `/cases/${item.id}/report` : `/cases/${item.id}/research`;
}

/** The screen that a stage opens: the plan, the live research, the report, or one of the cards with a duck. */
export function screenOf(stage: Stage | undefined): "making" | "plan" | "research" | "ended" | "report" {
  if (stage === "awaiting_approval") return "plan";
  if (stage === "stopped" || stage === "failed") return "ended";
  if (stage === "finished") return "report";
  return stage === undefined || stage === "intake" || stage === "out_of_scope" ? "making" : "research";
}

export type Tone = "high" | "medium" | "ok" | "act" | "";
export const LEVELS: Record<NonNullable<Ratio["level"]>, { word: string; tone: Tone }> = { healthy: { word: "Healthy", tone: "ok" }, warning: { word: "Warning", tone: "medium" }, high: { word: "High", tone: "high" } };
export const SEVERITIES: Record<Finding["severity"], { word: string; tone: Tone }> = { critical: { word: "Critical", tone: "high" }, high: { word: "High", tone: "high" }, medium: { word: "Medium", tone: "medium" }, low: { word: "Low", tone: "" } };

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "Asia/Hong_Kong" });
const LONG = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Hong_Kong" });
const TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Hong_Kong" });
export const shortDate = (text: string) => DATE.format(new Date(text));
export const longDate = (text: string) => LONG.format(new Date(text));
export const clock = (text: string) => TIME.format(new Date(text));
/** Today in Hong Kong, as YYYY-MM-DD. */
export const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Hong_Kong" }).format(new Date());

export const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

/** What stands on a file's icon. */
export function fileKind(item: Pick<SourceDocument, "title" | "kind"> & { url?: string | null }): string {
  const end = /\.(pdf|docx?|xlsx?|pptx?)$/i.exec(item.title)?.[1]?.toLowerCase() ?? /\.(pdf)(\?|#|$)/i.exec(item.url ?? "")?.[1]?.toLowerCase();
  if (end) return { p: end.startsWith("pdf") ? "PDF" : "PPT", d: "DOC", x: "XLS" }[end[0]!] ?? "FILE";
  return { figures: "DATA", web_extract: "WEB", filing: "PDF", upload: "FILE" }[item.kind];
}

const TYPES: Record<string, string> = {
  audited_accounts: "Audited accounts", annual_report: "Annual report", prospectus: "Prospectus", registry_record: "Official register", court_record: "Court record", regulator_record: "Regulator record", loan_agreement: "Loan agreement", facility_letter: "Facility letter", credit_report: "Credit report",
  bank_statements: "Bank statements", tax_demand_note: "Tax demand note", results_announcement: "Company results", interim_results: "Interim results", company_announcement: "Company announcement", official_statistics: "Official statistics", management_accounts: "Management accounts", credit_rating: "Credit rating", news: "News",
  broker_research: "Broker research", market_data: "Market data", loan_application: "Loan application", forecast: "Forecast", business_plan: "Business plan", wealth_statement: "Wealth statement", pitch_deck: "Pitch deck", short_seller_report: "Short-seller report", marketing: "Marketing", social_post: "Social post", web_page: "Web page", other: "Other document",
};
export const documentType = (type: string) => TYPES[type] ?? type.replaceAll("_", " ");
