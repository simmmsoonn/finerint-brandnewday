/** Picks and formats what the report and source screens show. Nothing here is made up: every figure and sentence comes from the backend. */
import type { Case, Citation, Claim, Conflict, Fact, Finding, LevelRule, Ratio, ReportView, Section, Sentence, SourceDocument } from "@/api/types";
import { gapName, itemName, readCodes } from "./figures";
import { documentType, fileKind, LEVELS, SEVERITIES, type Tone } from "./words";

// ------------------------------------------------------------------ numbers. Exact decimal text, never a float
/** "-33218.10" is "-33,218.10". */
export function group(text: string): string {
  const [, sign = "", whole = "0", part = ""] = /^(-?)(\d+)(\.\d+)?$/.exec(text) ?? [];
  return /^-?\d/.test(text) ? sign + whole.replace(/\B(?=(\d{3})+$)/g, ",") + part : text;
}

/** Moves the decimal point: 0.653 by 2 places is 65.3, and 3365300000 by -6 is 3365.3. */
export function shift(text: string, places: number): string {
  const [, sign = "", whole = "0", part = ""] = /^(-?)(\d+)(?:\.(\d+))?$/.exec(text) ?? [];
  const digits = whole + part;
  const point = whole.length + places;
  const padded = point <= 0 ? "0".repeat(1 - point) + digits : digits.padEnd(point, "0");
  const at = Math.max(point, 1);
  const front = padded.slice(0, at).replace(/^0+(?=\d)/, "");
  const back = padded.slice(at).replace(/0+$/, "");
  const zero = !/[1-9]/.test(front + back);
  return (zero ? "" : sign) + front + (back ? `.${back}` : "");
}

/** Rounds half up to at most this many decimals. */
export function round(text: string, decimals: number): string {
  const [, sign = "", whole = "0", part = ""] = /^(-?)(\d+)(?:\.(\d+))?$/.exec(text) ?? [];
  if (part.length <= decimals) return text;
  const up = part.charCodeAt(decimals) >= 53 ? 1n : 0n;
  const kept = String(BigInt(whole + part.slice(0, decimals)) + up).padStart(decimals + 1, "0");
  const result = decimals ? `${kept.slice(0, -decimals)}.${kept.slice(-decimals)}` : kept;
  return (/[1-9]/.test(result) ? sign : "") + result;
}

/** Adds two decimals exactly. */
export function sum(one: string, two: string): string {
  const places = Math.max(one.split(".")[1]?.length ?? 0, two.split(".")[1]?.length ?? 0);
  const whole = (text: string) => BigInt(shift(text, places));
  return shift(String(whole(one) + whole(two)), -places);
}

/** At least this many decimals: 288.9 is 288.90. */
export function pad(text: string, decimals: number): string {
  const [whole = "", part = ""] = text.split(".");
  return decimals ? `${whole}.${part.padEnd(decimals, "0")}` : text;
}

const SIGNS: Record<string, string> = { HKD: "HK$", USD: "US$", RMB: "RMB ", CNY: "RMB ", EUR: "€", GBP: "£" };
/** "-55.8" in RMB is "-RMB 55.8". */
export function money(text: string, currency?: string | null, scale = ""): string {
  const minus = text.startsWith("-");
  return `${minus ? "-" : ""}${currency ? (SIGNS[currency] ?? `${currency} `) : ""}${group(minus ? text.slice(1) : text)}${scale ? ` ${scale}` : ""}`;
}

/** "HKD 1,779.46" is 1779.46. Newer reports write the currency in the value itself. */
export const bareValue = (text: string) => text.replace(/^[A-Z]{3}\s*/, "").replaceAll(",", "");

/** A whole amount such as 3365300000 in the size that people read: RMB 3,365.3 million. */
export function largeMoney(text: string, currency?: string | null): string {
  const digits = text.replace("-", "").split(".")[0]!.length;
  return digits > 6 ? money(round(shift(text, -6), 1), currency, "million") : money(round(text, 2), currency);
}

/** A stored fact as people read it: RMB 33,218.1 million, 24.01%, 9 months, or its words. */
export function amount(fact: Pick<Fact, "value" | "text_value" | "unit" | "currency" | "scale">): string {
  if (fact.value == null) return fact.text_value ?? "";
  const scale = fact.scale && fact.scale !== "one" ? ` ${fact.scale}` : "";
  if (fact.unit === "percent") return `${group(fact.value)}%`;
  if (fact.unit === "currency") return money(fact.value, fact.currency) + scale;
  if (fact.unit === "per_share") return `${money(fact.value, fact.currency)}${scale} a share`;
  if (fact.unit === "months") return `${group(fact.value)} months`;
  if (fact.unit === "shares") return `${group(fact.value)}${scale} shares`;
  return (fact.currency ? money(fact.value, fact.currency) : group(fact.value)) + scale;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** A date without a clock, so no time zone can move it. */
export function day(text: string): string {
  const [year, month, date] = text.slice(0, 10).split("-");
  return `${Number(date)} ${MONTHS[Number(month) - 1]} ${year}`;
}

export function period(fact: Pick<Fact, "period_start" | "period_end">): string {
  const { period_start: start, period_end: end } = fact;
  if (!end) return start ? `from ${day(start)}` : "";
  if (!start) return `at ${day(end)}`;
  return start.slice(0, 4) === end.slice(0, 4) && start.endsWith("-01-01") && end.endsWith("-12-31") ? end.slice(0, 4) : `${day(start)} to ${day(end)}`;
}

// ------------------------------------------------------------------ levels
/** A limit in the ratio's own unit: 5.00x, 60%, 12 months. */
export function limitText(value: string, unit: string): string {
  if (unit === "percent") return `${shift(value, 2)}%`;
  if (unit === "points") return `${shift(value, 2)} points`;
  if (unit === "months") return `${shift(value, 0)} months`;
  if (unit === "currency") return shift(value, 0);
  return `${pad(value, 2)}x`;
}

/** A bank's CET1 limits are points above its own requirement. With that requirement they become plain limits. */
export const ownLimits = (rule: LevelRule | undefined): LevelRule | undefined => (rule?.requirement && rule.healthy != null ? { ...rule, healthy: sum(rule.requirement, rule.healthy), high: rule.high == null ? null : sum(rule.requirement, rule.high) } : rule);

export type LevelRow = { word: string; text: string };
/** The limits as rows: Healthy, Warning, High. A value on a limit takes the better level. */
export function levelRows(stated: LevelRule | undefined, code = ""): LevelRow[] {
  const rule = ownLimits(stated);
  if (!rule || rule.healthy == null) return [];
  const higher = rule.better === "higher";
  const above = code === "K1" && !rule.requirement;
  const words = (value: string) => (above ? `${shift(value, 2)} points above its own requirement` : limitText(value, rule.unit));
  const healthy = words(rule.healthy);
  if (rule.high == null) return [{ word: "Healthy", text: `${healthy} or ${higher ? "more" : "less"}` }, { word: "Warning", text: `${higher ? "Below" : "Above"} ${healthy}` }];
  const high = above && Number(rule.high) === 0 ? "its own requirement" : words(rule.high);
  const rows = [{ word: "Healthy", text: `${healthy} or ${higher ? "more" : "less"}` }];
  if (Number(rule.high) !== Number(rule.healthy)) rows.push({ word: "Warning", text: higher ? `${high} to ${healthy}` : `${healthy} to ${high}` });
  return [...rows, { word: "High", text: `${higher ? "Below" : "Above"} ${high}` }];
}

type Level = NonNullable<Ratio["level"]>;
function gradeOf(value: number, rule: LevelRule): Level | null {
  if (rule.healthy == null) return null;
  const better = (limit: string) => (rule.better === "higher" ? value >= Number(limit) : value <= Number(limit));
  if (better(rule.healthy)) return "healthy";
  return rule.high == null || better(rule.high) ? "warning" : "high";
}

/** True if the ratio's level comes from these limits alone. Some levels also read another year, a loan's own condition or a second figure. */
export const byItsLimits = (ratio: Ratio, rule: LevelRule | undefined): rule is LevelRule => !!rule && ratio.value != null && (ratio.code !== "K1" || !!rule.requirement) && ratio.level_source !== "covenant" && ratio.raw_level != null && gradeOf(Number(ratio.value), ownLimits(rule)!) === ratio.raw_level;

const NARROWEST = 18;
export type Zone = { level: Level; share: number; tick: string };
export type Scale = { zones: Zone[]; marker: number; value: string; label: string };
/** The coloured scale with a marker. Only positions are worked out as floats. The value shown is the backend's own text. */
export function scaleOf(ratio: Ratio, stated: LevelRule | undefined): Scale | null {
  const rule = ownLimits(stated);
  if (!byItsLimits(ratio, stated) || !rule) return null;
  const value = Number(ratio.value);
  const limits = [...new Set([rule.healthy, rule.high].filter((limit) => limit != null))].sort((a, b) => Number(a) - Number(b));
  const numbers = limits.map(Number);
  const [first, last] = [numbers[0]!, numbers.at(-1)!];
  const span = last - first;
  const pad = first > 0 ? first : span > 0 ? span * 1.5 : Math.max(Math.abs(value) * 1.5, 1);
  const from = first > 0 ? 0 : first - pad;
  const to = last + pad;
  const levels: Level[] = limits.length === 1 ? (rule.high == null ? ["healthy", "warning"] : ["healthy", "high"]) : ["healthy", "warning", "high"];
  if (rule.better === "higher") levels.reverse();
  const edges = [from, ...numbers, to];
  // A narrow zone is widened, so that its limits can be read. The marker keeps its place inside its own zone.
  const wide = levels.map((_, index) => Math.max(NARROWEST, ((edges[index + 1]! - edges[index]!) / (to - from)) * 100));
  const all = wide.reduce((sum, share) => sum + share, 0);
  const zones = levels.map((level, index) => ({ level, share: (wide[index]! / all) * 100, tick: index ? limitText(limits[index - 1]!, rule.unit) : "" }));
  const at = Math.max(0, levels.indexOf(gradeOf(value, rule)!));
  const inside = Math.min(1, Math.max(0, (value - edges[at]!) / (edges[at + 1]! - edges[at]! || 1)));
  const marker = Math.min(98, Math.max(1, zones.slice(0, at).reduce((sum, zone) => sum + zone.share, 0) + inside * zones[at]!.share));
  return { zones, marker, value: ratio.display, label: `${ratio.name}: ${ratio.display}. ${levelRows(stated).map((row) => `${row.word}: ${row.text}`).join(". ")}` };
}

export const levelTag = (level: Ratio["level"]): { word: string; tone: Tone } | null => (level ? LEVELS[level] : null);

// ------------------------------------------------------------------ ratios
/** Shown in their own section, or only useful inside the valuation. */
const VALUATION = new Set(["DCF", "VALUE", "RETURN", "REQUIRED_RETURN", "BEAR_RETURN", "REVERSE_DCF"]);

export const findRatio = (ratios: Ratio[], code: string, caseName = "base", variant = "main") => ratios.find((ratio) => ratio.code === code && (ratio.case_name ?? "base") === caseName && (ratio.variant ?? "main") === variant);

/** How many figures stand only on tier D web pages. The calculator never uses those, so a report can quote a price that no ratio uses. */
export function webOnly(view: Pick<ReportView, "facts" | "sources">): number {
  const web = new Set(view.sources.filter((source) => source.kind === "web_extract" && source.tier === "D").map((source) => source.id));
  const figures = view.facts.filter((fact) => fact.value != null);
  const trusted = new Set(figures.filter((fact) => fact.tier !== "D").map((fact) => fact.item));
  return new Set(figures.filter((fact) => web.has(fact.document_id) && !trusted.has(fact.item)).map((fact) => fact.item)).size;
}

/** The table's rows, and the ratios whose figures weren't found. */
export function ratioRows(ratios: Ratio[]): { shown: Ratio[]; missing: Ratio[] } {
  const main = ratios.filter((ratio) => (ratio.case_name ?? "base") === "base" && !VALUATION.has(ratio.code) && ((ratio.variant ?? "main") === "main" || ratio.sets_level));
  return { shown: main.filter((ratio) => ratio.result !== "not_found"), missing: main.filter((ratio) => ratio.result === "not_found") };
}

const lowerFirst = (text: string) => (/^[A-Z][A-Z]/.test(text) ? text : text.charAt(0).toLowerCase() + text.slice(1));
export const endStop = (text: string) => (/[.!?]$/.test(text.trim()) ? text.trim() : `${text.trim()}.`);

export function ratioText(ratio: Ratio, facts: Map<string, Fact>): string {
  if (ratio.result === "not_meaningful" && ratio.level === "healthy") {
    if (ratio.code === "S1") return "Not burning";
    if (["L2", "L13", "L16"].includes(ratio.code)) return "No interest";
    if (ratio.code === "L5") return "No debt due";
  }
  // Whole amounts of money have no unit in the backend's text.
  if (ratio.value != null && ["L18", "FCF", "POST_MONEY", "M4"].includes(ratio.code)) return largeMoney(ratio.value, inputs(ratio, facts).find((fact) => fact.currency)?.currency);
  // Any other large amount of money, such as EBITDA: "17,610,237,000.00" is RMB 17,610.2 million.
  if (ratio.value != null && /^[-−]?[\d,]+\.\d{2}$/.test(ratio.display) && Math.abs(Number(ratio.value)) >= 1e6) return largeMoney(ratio.value, inputs(ratio, facts).find((fact) => fact.currency)?.currency);
  return ratio.display;
}

export const inputs = (ratio: Ratio, facts: Map<string, Fact>): Fact[] => (ratio.input_fact_ids ?? []).flatMap((id) => facts.get(id) ?? []);

const ID = String.raw`(?:COM|LEN|EQ|STA|USER)-\d+`;
const IDS = String.raw`${ID}(?:(?:, ?| and |, and |/)${ID})*`;
/** Checklist and record IDs mean nothing to a reader: "the plan (STA-3)" is "the plan", "the five EQ-8 conflicts" is "the five conflicts". */
export function withoutQuestionIds(text: string): string {
  return text
    .replace(new RegExp(String.raw`\s*[([](?:(?:questions?|gaps?) )?${IDS}[)\]]`, "g"), "")
    .replace(/\s*\((?:(?:facts?|conf|conflicts?|find|findings?|gaps?|claims?|ratios?|pages?|doc)[_ ])?[0-9a-f]{6,}(?:(?:, ?| and |, and )(?:(?:facts?|conf|conflicts?|find|findings?|gaps?|claims?|ratios?|pages?|doc)[_ ])?[0-9a-f]{6,})*\)/g, (found) => (/_|[a-f]\d|\d[a-f]/.test(found.replace(/facts?|conf|conflicts?|find|findings?|gaps?|claims?|ratios?|pages?|doc/g, "")) ? "" : found))
    .replace(new RegExp(String.raw`^${ID}(?: \(critical\))?: `), "")
    .replace(new RegExp(String.raw`:\s*${IDS}(?=[.;]|$)`, "g"), "")
    .replace(new RegExp(String.raw`[;,]? gaps? ${IDS}(?=[)\]])`, "g"), "")
    .replace(new RegExp(String.raw`\b(close|answer|settle|for|on|under|to)\s+(?:question )?${IDS}(?=[\s]*[.,;)]|$)`, "g"), "$1 this question")
    .replace(new RegExp(String.raw`\b${IDS} `, "g"), "")
    .replace(new RegExp(String.raw`\b${IDS}`, "g"), "this question");
}

/** Rule texts without codes: "L16 is below 1.00x" is "Interest-only cover is below 1.00x", and "(A3.6, A11)" is left out. */
export function plain(text: string, ratios: Ratio[]): string {
  const names = new Map(ratios.map((ratio) => [ratio.code, ratio.name]));
  const said = readCodes(withoutQuestionIds(text))
    .replace(/\s*\((?:[A-Z]{1,2}\d+(?:\.\d+)?(?:-\d+)?(?:,\s*|\s+and\s+)?)+\)/g, "")
    .replace(/\b([A-Z]\d{1,2})\b( ?)/g, (whole, code: string, space: string, at: number, all: string) => {
      const name = names.get(code); // "L1 debt service cover" already has its name
      if (!name) return whole;
      return space && all.slice(at + whole.length).toLowerCase().startsWith(name.toLowerCase()) ? "" : name + space;
    });
  const once = said.replace(/\b(\w+) \1\b/gi, "$1"); // "L2 cover" would be "Interest cover cover"
  return once.charAt(0).toUpperCase() + once.slice(1);
}

/** The agents' own words, without the codes they sometimes use. The verdict and the coverage list keep theirs, because the screen reads them. */
export function tidy(view: ReportView): ReportView {
  const clean = (text: string) => plain(text, view.ratios);
  return {
    ...view,
    case: { ...view.case, assumptions: view.case.assumptions?.map(clean) },
    decisions: view.decisions.map((decision) => ({
      ...decision,
      reasons_for: decision.reasons_for.map(clean),
      reasons_against: decision.reasons_against.map(clean),
      would_change_verdict: decision.would_change_verdict.map(clean),
      judgements: decision.judgements.map((judgement) => ({ ...judgement, reason: clean(judgement.reason) })),
    })),
    conflicts: view.conflicts.map((conflict) => ({ ...conflict, likely_explanation: clean(conflict.likely_explanation), settling_action: clean(conflict.settling_action) })),
    gaps: view.gaps.map((gap) => ({ ...gap, request: clean(gap.request) })),
    claims: view.claims.map((claim) => ({ ...claim, reason: claim.reason ? clean(claim.reason) : claim.reason })),
    report: view.report && {
      ...view.report,
      sections: view.report.sections?.map((part) =>
        part.key === "coverage" || part.key === "sources"
          ? part
          : { ...part, sentences: part.sentences?.map((sentence) => ({ ...sentence, text: clean(sentence.text) })), actions: part.actions?.map((action) => ({ ...action, what: clean(action.what), why: clean(action.why) })) },
      ),
    },
  };
}

// ------------------------------------------------------------------ links and citations
/** The version on the screen, if it isn't the newest one. */
export const olderVersion = (view: ReportView): number | undefined => (view.versions?.some(({ version }) => version > (view.report?.version ?? Infinity)) ? view.report?.version : undefined);

export const reportHref = (caseId: string, version?: number) => `/cases/${caseId}/report${version ? `?version=${version}` : ""}`;

export function sourceHref(view: ReportView, pageId: string, factId?: string | null, ratioId?: string | null, claimId?: string): string {
  const caseId = view.case.id;
  const version = olderVersion(view);
  const query = new URLSearchParams({ ...(factId ? { fact: factId } : {}), ...(ratioId ? { ratio: ratioId } : {}), ...(claimId ? { claim: claimId } : {}), ...(version ? { version: String(version) } : {}) }).toString();
  return `/cases/${caseId}/source/${pageId}${query ? `?${query}` : ""}`;
}

/** "p. 96", or the source's short name if it has no pages. */
export const chipText = (citation: Citation) => citation.pages[0]?.text || citation.label;

const BLOCKED = /(^|\.)(hkex|hkexnews|hkexgroup)\.|hkexnews|hkex-news|hkexgroup/i;
/** Only ordinary web addresses, and never the exchange's own sites. */
export function safeLink(address: string | null | undefined): string | null {
  if (!address) return null;
  try {
    const url = new URL(address);
    return (url.protocol === "https:" || url.protocol === "http:") && !BLOCKED.test(url.hostname) ? url.href : null;
  } catch {
    return null;
  }
}

// ------------------------------------------------------------------ sources
export type SourceRow = { document: SourceDocument; name: string; about: string; kind: string; fact?: Fact };
export type SourceGroup = { title: string; rows: SourceRow[] };
const PITCH = new Set(["pitch_deck", "business_plan", "forecast", "marketing"]);
const OFFICIAL = new Set(["registry_record", "court_record", "regulator_record", "official_statistics", "annual_report", "audited_accounts", "prospectus", "results_announcement", "interim_results", "company_announcement", "credit_rating"]);

/** The sources that gave a fact, in groups, and the ones that were read but not used. */
export function sourceGroups(view: ReportView): { groups: SourceGroup[]; unused: SourceRow[] } {
  const first = new Map<string, Fact>();
  for (const fact of view.facts) {
    const known = first.get(fact.document_id);
    if (!known || fact.page_number < known.page_number) first.set(fact.document_id, fact);
  }
  const claimed = new Set(view.claims.map((claim) => claim.page_id));
  const rows = view.sources.map((document): SourceRow => {
    const official = document.kind === "filing" || document.kind === "figures";
    return { document, name: (official && view.source_labels[document.id]) || document.title, about: documentType(document.document_type), kind: fileKind(document), fact: first.get(document.id) };
  });
  const place = ({ document }: SourceRow) => (document.kind === "upload" ? (view.case.goal === "startup" && PITCH.has(document.document_type) ? "Pitch documents" : "Your files") : document.kind !== "web_extract" || OFFICIAL.has(document.document_type) ? "Filings and registers" : "News and web");
  const used = rows.filter((row) => row.fact || row.document.kind === "upload" || claimed.size === 0 && view.facts.length === 0);
  const groups = ["Your files", "Pitch documents", "Filings and registers", "News and web"].map((title) => ({ title, rows: used.filter((row) => place(row) === title) })).filter((found) => found.rows.length);
  return { groups, unused: rows.filter((row) => !used.includes(row)) };
}

// ------------------------------------------------------------------ the verdict
const BY_CODE = /^(Analysis result:|Model result:|This result was made without:|Verdict:|Conditions:|12-month target|The numbers behind it:|Rule used:|Confidence:)/;
export const finalDecision = (view: ReportView) => view.decisions.findLast((decision) => decision.final_draft_verdict);
export const section = (view: ReportView, key: Section["key"]) => view.report?.sections?.find((item) => item.key === key);

/** What the headline says in brackets after the label: "Covers the borrower only, not a specific loan." */
export function onlyPart(view: ReportView): string | null {
  const rest = view.verdict?.headline.match(/\((.+)\)$/)?.[1];
  return rest ? endStop(rest.charAt(0).toUpperCase() + rest.slice(1)) : null;
}

/** False for the lines that code adds to the summary. They are shown elsewhere on the screen. */
export const byHand = (view: ReportView, sentence: Sentence) => !BY_CODE.test(sentence.text) && sentence.text !== view.verdict?.settled_because && sentence.text !== endStop(view.case.review_status);
/** The first sentences that the writer wrote. */
export function shortSummary(view: ReportView): Sentence[] {
  const written = (section(view, "decision_summary")?.sentences ?? []).filter((sentence) => byHand(view, sentence) && sentence.citation_result !== "unsupported");
  const kept: Sentence[] = [];
  let length = 0;
  for (const sentence of written.slice(0, 3)) {
    if (kept.length && length + sentence.text.length > 340) break;
    kept.push(sentence);
    length += sentence.text.length;
  }
  return kept;
}

export const answered = (view: ReportView) => view.coverage.filter((question) => question.status === "verified" || question.status === "single_source").length;
/** The start of a gap's name, such as "Purpose of the requested loan". */
export function gapShort(item: string): string {
  const [start = ""] = gapName(item).split(/: |; /);
  return start.length <= 110 ? start : `${start.slice(0, 110).replace(/\s+\S*$/, "")}…`;
}
/** What is still missing, in a few plain words and without repeats. The coverage list has the whole text. */
export function missing(view: ReportView): string[] {
  return named(view, false);
}
/** What the company doesn't publish. Nobody can bring it, so it isn't "missing". */
export const notPublished = (view: ReportView): string[] => named(view, true);
function named(view: ReportView, unpublished: boolean): string[] {
  const names = view.gaps.filter((gap) => (gap.reason === "not_disclosed") === unpublished).map((gap) => gapShort(gap.item));
  return [...new Map(names.map((name) => [name.toLowerCase(), name])).values()];
}

/** "0.4579520756" is 45.8%. A return is an estimate, so one decimal is enough. */
export const percentText = (fraction: string) => `${(Number(fraction) * 100).toFixed(1)}%`;

/** Newer figures that the ratios leave out, because a part of them is missing. Code says it among its notes: "Interim figures to 2026-09-30 are incomplete (capital_spending is missing), so the last 12 months to 2026-06-30 are used". */
export const leftOut = (view: ReportView): string[] =>
  (view.left_out ?? []).map((text) => text.replaceAll("_", " ").replace(/\d{4}-\d{2}-\d{2}/g, (iso) => day(iso)));

/** "last 12 months to 2026-06-30" is "Last 12 months to 30 June 2026". */
export function periodWords(period: string): string {
  const text = period.replace(/\d{4}-\d{2}-\d{2}/g, (iso) => day(iso));
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// ------------------------------------------------------------------ the tests at the top
export type KeyTest = { question: string; big: string; tag?: { word: string; tone: Tone }; hint: string; ratio?: Ratio };
const QUESTIONS: Record<string, string> = {
  L16: "Can earnings pay the interest?", L17: "Is there enough cash for 12 months?", T3: "Can cash repay this loan every year?", K1: "Does the bank hold enough capital?", K2: "Can it pay out in a crisis?", K3: "Is its lending funded safely?", K7: "Are deposits and profit stable?", K4: "Do its borrowers pay back?",
  N1: "Does the insurer hold enough capital?", N2: "Does its insurance make money?", N3: "Does it earn enough for the risk?", S1: "How long will the cash last?",
};
/** The core tests that a ratio passes from its High limit (settings.yaml, core_tests). */
const PASSES = new Set(["L16", "L17", "K2", "K3", "N1"]);

function ratioTest(view: ReportView, code: string, facts: Map<string, Fact>): KeyTest | null {
  const ratio = findRatio(view.ratios, code);
  if (!ratio) return null;
  const question = QUESTIONS[code] ?? ratio.name;
  if (ratio.result === "not_found") return { question, big: "Not found", hint: [`${ratio.name}.`, ...(ratio.notes?.length ? ratio.notes.map(endStop) : [ratio.formula.length <= 70 ? `It needs ${lowerFirst(ratio.formula)}, and one of these figures wasn't found.` : "One of the figures it needs wasn't found."])].join(" "), ratio };
  const rule = view.levels[code];
  const parts = [`${ratio.name}${ratio.estimate ? ", an estimate" : ""}.`];
  if (ratio.result === "not_meaningful") parts.push(...(ratio.notes ?? []).map(endStop));
  else if (code === "T3") parts.push("Needs 1.00x in every year.");
  else if (PASSES.has(code) && rule?.high) parts.push(`Needs ${limitText(rule.high, rule.unit)} to pass.`);
  else if (code === "K1" || code === "K7") parts.push(...(ratio.notes ?? []).slice(0, 2).map(endStop));
  else if (rule) parts.push(...levelRows(rule).filter((row) => row.word !== "Warning").map((row) => `${row.word}: ${lowerFirst(row.text)}.`));
  const down = findRatio(view.ratios, code, "downside");
  if (down?.value != null) parts.push(`In the downside case: ${down.display}`);
  return { question, big: ratioText(ratio, facts), tag: levelTag(ratio.level) ?? undefined, hint: parts.join(" "), ratio };
}

const found = (view: ReportView, codes: string[]) => codes.find((code) => ["ok", "not_meaningful"].includes(findRatio(view.ratios, code)?.result ?? ""));

export function keyTests(view: ReportView, facts: Map<string, Fact>): KeyTest[] {
  if (!view.ratios.length && !view.claims.length) return [];
  if (view.case.goal === "equity") return shareTests(view);
  if (view.case.goal === "startup") return [ratioTest(view, "S1", facts), claimTest(view.claims)].filter((test) => test !== null);
  const kind = view.case.company_type;
  const codes = kind === "bank" ? ["K1", found(view, ["K2", "K3", "K7", "K4"]) ?? "K2"] : kind === "insurer" ? ["N1", found(view, ["N2", "N3"]) ?? "N3"] : ["L16", "L17", "T3"];
  return codes.flatMap((code) => ratioTest(view, code, facts) ?? []);
}

export const claimCounts = (claims: Claim[]) => ({ proven: 0, unproven: 0, contradicted: 0, untested: 0, ...Object.fromEntries(["proven", "unproven", "contradicted", "untested"].map((label) => [label, claims.filter((claim) => (claim.label ?? "untested") === label).length])) });

function claimTest(claims: Claim[]): KeyTest {
  const question = "Are the pitch claims proven?";
  if (!claims.length) return { question, big: "No claims", hint: "No claim from a pitch was found to test." };
  const count = claimCounts(claims);
  const tag = count.contradicted ? { word: `${count.contradicted} contradicted`, tone: "high" as const } : count.unproven ? { word: `${count.unproven} unproven`, tone: "medium" as const } : count.untested ? { word: `${count.untested} untested`, tone: "" as const } : { word: "All proven", tone: "ok" as const };
  return { question, big: `${count.proven} of ${claims.length}`, tag, hint: `A claim needs a signed document or one independent source.${count.contradicted ? "" : " None is contradicted."}` };
}

// ------------------------------------------------------------------ the value of a share
export type Valuation = {
  currency: string;
  price: string | null;
  priceFact?: Fact;
  value?: Ratio;
  above: number | null; // Percent that our value is above today's price
  points: { label: string; value: string }[];
  methods: string[];
  notes: string[];
  tiles: { label: string; value: string; note: string }[];
};

const percentOf = (part: string) => `${pad(round(shift(part, 2), 1), 1)}%`;

/** The backend's own valuation. Reports from before it was saved are read from their ratios. */
export function valuationOf(view: ReportView): Valuation | null {
  const saved = view.valuation;
  if (!saved) return fromRatios(view);
  if (!saved.price && !saved.methods.length) return null;
  const currency = saved.currency ?? "";
  const cents = (value: string) => pad(round(value, 2), 2);
  const lead = saved.methods.find((method) => method.name === saved.leading_method) ?? saved.methods[0];
  const cases = lead ? (["bear", "base", "bull"] as const).flatMap((name) => (lead[name] == null ? [] : [{ label: name.charAt(0).toUpperCase() + name.slice(1), value: cents(lead[name]) }])) : [];
  const compared = (value: string) => (saved.price == null ? "" : Number(value) >= Number(saved.price) ? "Above today's price" : "Below today's price");
  const { dcf } = saved;
  const tiles = dcf
    ? [
        ...(dcf.growth_the_price_needs ? [{ label: "Growth the price needs", value: percentOf(dcf.growth_the_price_needs), note: `Sales changed by ${percentOf(dcf.last_growth)} last year` }] : []),
        ...(dcf.value_at_lower_rate && dcf.lower_rate ? [{ label: `If we expect ${percentOf(dcf.lower_rate)} a year`, value: money(cents(dcf.value_at_lower_rate), currency), note: `Instead of ${percentOf(dcf.discount_rate)}` }] : []),
        { label: `If we expect ${percentOf(dcf.higher_rate)} a year`, value: money(cents(dcf.value_at_higher_rate), currency), note: compared(dcf.value_at_higher_rate) },
        { label: "If sales don't grow at first", value: money(cents(dcf.value_without_growth), currency), note: compared(dcf.value_without_growth) },
      ]
    : [];
  const { target, unchecked } = saved;
  if (unchecked) tiles.push({ label: `At an unchecked cost of equity of ${percentOf(unchecked.cost_of_equity)}`, value: money(cents(unchecked.value), currency), note: "From web pages that nobody has checked. It never counts" });
  const change = (part: string) => `${Number(part) > 0 ? "+" : ""}${percentOf(part)} against today's price`;
  if (target?.kind === "single" && target.price) tiles.unshift({ label: "12-month target price", value: money(target.price, currency), note: `${change(target.difference![0]!)}. An estimate` });
  if (target?.kind === "range" && target.low && target.high) tiles.unshift({ label: "12-month target range", value: `${money(target.low, currency)} to ${money(target.high, currency)}`, note: "The methods disagree, so there is no single target" });
  if (target?.kind === "none") tiles.unshift({ label: "12-month target price", value: "None", note: target.reason ?? "" });
  return {
    currency, tiles, price: saved.price == null ? null : cents(saved.price), priceFact: view.facts.find((fact) => saved.price_fact_ids.includes(fact.id)), value: view.ratios.find((ratio) => ratio.code === "VALUE" && ratio.variant === lead?.name),
    points: cases.length ? cases : saved.methods.map((method) => ({ label: method.name, value: cents(method.value) })), methods: saved.methods.map((method) => method.name),
    notes: [...new Set([...saved.methods.flatMap((method) => method.notes), ...saved.notes, ...saved.limits_confidence])], above: saved.above_price == null ? null : Number(round(shift(saved.above_price, 2), 0)),
  };
}

function fromRatios(view: ReportView): Valuation | null {
  if (!view.ratios.some((ratio) => VALUATION.has(ratio.code))) return null;
  const { intake } = view.case;
  const priceFact = intake?.share_price ? undefined : view.facts.filter((fact) => fact.item === "share_price" && fact.value != null && fact.company === view.case.company.legal_name).sort((a, b) => (a.period_end ?? "").localeCompare(b.period_end ?? "")).at(-1) ?? view.facts.findLast((fact) => fact.item === "share_price" && fact.value != null);
  const stated = intake?.share_price ?? priceFact?.value;
  const price = stated == null ? null : pad(stated, 2);
  const currency = (intake?.share_price ? intake.share_price_currency : priceFact?.currency) ?? "";
  const values = view.ratios.filter((ratio) => ratio.code === "VALUE" && ratio.value != null);
  const lead = values.find((ratio) => ["User target prices", "Discounted cash flow", "Fair price-to-book"].includes(ratio.variant ?? "")) ?? values[0];
  const dcf = (variant: string) => view.ratios.find((ratio) => ratio.code === "DCF" && ratio.variant === variant && ratio.value != null);
  const own = lead?.variant === "User target prices" ? intake?.targets : null;
  const points = (["bear", "base", "bull"] as const).flatMap((name) => {
    const value = own ? own[name].price : dcf(`${name} case`)?.value;
    return value == null ? [] : [{ label: name.charAt(0).toUpperCase() + name.slice(1), value: pad(round(value, 2), 2) }];
  });
  if (!points.length) points.push(...values.map((ratio) => ({ label: ratio.variant ?? "Value", value: pad(round(ratio.value!, 2), 2) })));
  const compared = (value: string) => (price == null ? "" : Number(value) >= Number(price) ? "Above today's price" : "Below today's price");
  const implied = findRatio(view.ratios, "REVERSE_DCF");
  const rate = values.flatMap((ratio) => ratio.notes ?? []).map((note) => /^Discount rate (.+)$/.exec(note)?.[1]).find(Boolean);
  const tiles = implied ? [{ label: "Growth the price needs", value: implied.display, note: implied.notes?.[0] ?? "In the first year" }] : [];
  for (const [variant, label] of [["discount rate 1 point lower", "If we expect 1 point less a year"], ["discount rate 1 point higher", "If we expect 1 point more a year"], ["first-year growth of 0%", "If sales don't grow at first"]] as const) {
    const ratio = dcf(variant);
    if (ratio) tiles.push({ label, value: money(ratio.display.replaceAll(",", ""), currency), note: variant.startsWith("discount rate 1 point lower") && rate ? `Instead of ${rate}` : compared(ratio.value!) });
  }
  return {
    currency, price, priceFact, value: lead, points, tiles, methods: values.map((ratio) => ratio.variant ?? ratio.name), notes: [...new Set(values.flatMap((ratio) => ratio.notes ?? []))],
    above: lead?.value != null && price != null && Number(price) > 0 ? Math.round((Number(lead.value) / Number(price) - 1) * 100) : null,
  };
}

/** Where each value stands on the bar, in percent. Labels that would touch are moved apart, and their marks stay. */
export function rangeOf(values: string[], price: string | null): { marks: number[]; labels: number[]; price: number | null } | null {
  const numbers = [...values, ...(price == null ? [] : [price])].map(Number);
  if (!numbers.length) return null;
  const [low, high] = [Math.min(...numbers), Math.max(...numbers)];
  const pad = (high - low || Math.abs(high) || 1) * 0.1;
  const place = (value: string) => Math.round(((Number(value) - low + pad) / (high - low + 2 * pad)) * 1000) / 10;
  const marks = values.map(place);
  const labels = [...marks];
  for (let index = 1; index < labels.length; index++) labels[index] = Math.max(labels[index]!, labels[index - 1]! + 27);
  for (let index = labels.length - 1, most = 100; index >= 0; index--, most -= 27) labels[index] = Math.min(labels[index]!, most);
  return { marks, labels, price: price == null ? null : place(price) };
}

function shareTests(view: ReportView): KeyTest[] {
  const yearly = findRatio(view.ratios, "RETURN");
  const needed = findRatio(view.ratios, "REQUIRED_RETURN");
  const bear = findRatio(view.ratios, "BEAR_RETURN");
  const value = valuationOf(view);
  const lost = view.valuation?.missing[0];
  const why = lost ? `Not found: ${endStop(lowerFirst(lost))}` : view.verdict?.missing_information && view.verdict.rule_reasons[0] ? `Not found: ${endStop(lowerFirst(view.verdict.rule_reasons[0]))}` : "The figures for a valuation weren't found.";
  const tests: KeyTest[] = [];
  const first = "What could it return each year?";
  if (yearly?.value != null) {
    const passes = needed?.value != null && Number(yearly.value) >= Number(needed.value);
    const tag = needed?.value == null ? undefined : passes ? { word: "Passes", tone: "ok" as const } : Number(yearly.value) < 0 ? { word: "Below 0%", tone: "high" as const } : { word: "Below the target", tone: "medium" as const };
    tests.push({ question: first, big: yearly.display, tag, ratio: yearly, hint: ["Expected yearly return after costs.", needed && `Needs ${needed.display}${needed.estimate ? " (an estimate)" : ""} to pass.`, bear && `In the bear case: ${bear.display}`].filter(Boolean).join(" ") });
  } else tests.push({ question: first, big: "Not found", hint: why });
  const second = "Is it worth more than today's price?";
  if (value?.value && value.price != null && value.above != null) {
    const { above } = value;
    const tag = above === 0 ? { word: "The same", tone: "" as const } : above > 0 ? { word: `${above}% above`, tone: "ok" as const } : { word: `${-above}% below`, tone: "high" as const };
    tests.push({ question: second, big: money(bareValue(value.value.display), value.currency), tag, ratio: value.value, hint: `Our estimate per share. The price is ${money(value.price, value.currency)}${value.priceFact?.period_end ? ` on ${day(value.priceFact.period_end)}` : ""}` });
  } else tests.push({ question: second, big: "Not found", hint: value?.price ? `The price is ${money(value.price, value.currency)}. ${why}` : why });
  return tests;
}

// ------------------------------------------------------------------ what we found
export type Bar = { label: string; value: string; share: number; tone: "good" | "bad" | "plain" };
export type Figure = { kind: "scale"; caption: string; scale: Scale } | { kind: "bars"; caption: string; bars: Bar[] } | { kind: "versus"; caption: string; boxes: { top: string; value: string; bottom: string }[] };
export type Card = { id: string; tone: Tone; word: string; title: string; text: string; figure: Figure | null; evidence: Fact[]; ratio?: Ratio; notes: { lead: string; text: string }[] };

/** Roughly how tall a card is, in lines of text. Only good enough to compare two columns. */
function heightOf({ title, text, figure, evidence, notes }: Card): number {
  const lines = (words: string, wide: number) => Math.ceil(words.length / wide);
  const rows = evidence.slice(0, 4).reduce((sum, fact) => sum + (fact.value == null ? 1.5 + lines(fact.text_value ?? "", 55) : 1.5), 0);
  return 3 + lines(title, 38) + lines(text, 60) + (figure ? 6 : 0) + (rows ? rows + 2 : 0) + notes.reduce((sum, note) => sum + lines(`${note.lead} ${note.text}`, 60) + 0.3, 0);
}
const TRIED = 12; // 2,048 ways at most. Further cards go to the shorter column
/** Shares the cards between two columns so that both end at about the same place, and no card waits for a taller neighbour. heights: as measured on the screen, if known. */
export function twoColumns(cards: Card[], heights: number[] = []): { card: Card; order: number }[][] {
  const tall = heights.length === cards.length ? heights : cards.map((card) => heightOf(card) * 21);
  const first = Math.min(cards.length, TRIED);
  let best: { sides: number[]; sums: [number, number]; cost: number } | null = null;
  for (let way = 0; way < 2 ** Math.max(0, first - 1); way += 1) {
    const sides = Array.from({ length: first }, (_, index) => (index === 0 ? 0 : (way >> (index - 1)) & 1)); // The most serious one stays at the top left
    const sums: [number, number] = [0, 0];
    sides.forEach((side, index) => (sums[side]! += tall[index]!));
    const cost = Math.abs(sums[0] - sums[1]) + (sides[1] === 1 ? 0 : 80); // The second most serious one is best at the top right
    if (!best || cost < best.cost) best = { sides, sums, cost };
  }
  const columns: { card: Card; order: number }[][] = [[], []];
  const { sides, sums } = best!;
  cards.forEach((card, order) => {
    const side = sides[order] ?? (sums[1] < sums[0] ? 1 : 0);
    if (order >= first) sums[side]! += tall[order]!;
    columns[side]!.push({ card, order });
  });
  return columns.filter((column) => column.length);
}

const SHARES: Record<string, [string, string]> = { S5: ["Share of revenue", "Largest customer"], S7: ["Share of revenue", "From an event that won't last"], L11: ["Share of revenue", "Largest customer"], K9: ["Share of deposits", "Without deposit protection"], E8: ["Share of the controlling holder's shares", "Pledged for loans"] };
const RANK = { critical: 0, high: 1, medium: 2, low: 3 };
const CONFLICTS: Record<Conflict["type"], string> = { number: "Two figures don't match", status: "Two sources disagree about a status", story: "The figures tell another story", timing: "Two dates don't match", omission: "One source leaves something out" };

/** 100 - 94.0 is 6.0. */
const restOf = (percent: string) => {
  const places = percent.split(".")[1]?.length ?? 0;
  return pad(shift(String(10n ** BigInt(places + 2) - BigInt(percent.replace(".", ""))), -places), places);
};

/** "RMB million", for above figures that share it. */
const moneyUnit = (fact: Fact) => `${(SIGNS[fact.currency ?? ""] ?? fact.currency ?? "").trim()} ${fact.scale === "one" ? "" : (fact.scale ?? "")}`.trim();

function comparison(evidence: Fact[]): Figure | null {
  const [one, two] = evidence;
  if (evidence.length !== 2 || !one || !two || one.unit !== "currency" || two.unit !== "currency" || one.currency !== two.currency || one.scale !== two.scale || Number(one.value) <= 0 || Number(two.value) <= 0) return null;
  const most = Math.max(Number(one.value), Number(two.value));
  return { kind: "bars", caption: [moneyUnit(one), period(one)].filter(Boolean).join(", "), bars: [one, two].map((fact) => ({ label: itemName(fact.item), value: group(fact.value!), share: (Number(fact.value) / most) * 100, tone: "plain" })) };
}

export function figureFor(ratio: Ratio, rule: LevelRule | undefined, evidence: Fact[]): Figure | null {
  const share = SHARES[ratio.code];
  if (share && ratio.value != null && Number(ratio.value) >= 0 && Number(ratio.value) <= 1 && /^[\d.]+%$/.test(ratio.display)) {
    const percent = ratio.display.slice(0, -1);
    return { kind: "bars", caption: share[0], bars: [{ label: share[1], value: ratio.display, share: Number(percent), tone: ratio.level === "healthy" ? "good" : "bad" }, { label: "Everything else", value: `${restOf(percent)}%`, share: 100 - Number(percent), tone: "plain" }] };
  }
  const scale = scaleOf(ratio, rule);
  return scale ? { kind: "scale", caption: ratio.formula, scale } : comparison(evidence);
}

function conflictFigure(conflict: Conflict, facts: Map<string, Fact>, claims: Claim[], view: ReportView): Figure | null {
  const short = (text: string) => text.length <= 60; // A longer passage stands under Evidence, where it has room
  const sides = [...(conflict.fact_ids ?? []).flatMap((id) => facts.get(id) ?? []).map((fact) => ({ top: view.source_labels[fact.document_id] ?? fact.document_title, value: amount(fact), bottom: [itemName(fact.item), period(fact)].filter(Boolean).join(", ") })), ...(conflict.claim_ids ?? []).flatMap((id) => claims.find((claim) => claim.id === id) ?? []).map((claim) => ({ top: "The claim", value: claim.text, bottom: "" }))];
  const [one, two] = (conflict.fact_ids ?? []).flatMap((id) => facts.get(id) ?? []);
  if (one && two && one.value != null && two.value != null && one.unit === "currency" && two.unit === "currency" && one.currency === two.currency && one.scale === two.scale) {
    [one, two].forEach((fact, index) => (sides[index]!.value = group(fact.value!)));
    return { kind: "versus", caption: moneyUnit(one), boxes: sides.slice(0, 2) };
  }
  return sides.length < 2 || !sides.slice(0, 2).every((side) => short(side.value)) ? null : { kind: "versus", caption: "What each source says", boxes: sides.slice(0, 2) };
}

/** The findings as cards: the most serious first, then conflicts that were explained. Low ones are kept apart. */
export function cardsOf(view: ReportView, facts: Map<string, Fact>): { cards: Card[]; small: Card[] } {
  const ratios = new Map(view.ratios.map((ratio) => [ratio.id, ratio]));
  const judgements = new Map((finalDecision(view)?.judgements ?? []).map((judgement) => [judgement.finding_id, judgement]));
  const actions = view.report?.sections?.flatMap((item) => item.actions ?? []) ?? [];
  const claims = new Map(view.claims.map((claim) => [claim.id, claim]));
  const graded = new Set(view.findings.filter((finding) => finding.source_type === "ratio").map((finding) => finding.source_id));
  const trends = new Map(view.findings.filter((finding) => finding.source_type === "trend").map((finding) => [finding.source_id, withoutCode(finding)]));

  const made = view.findings.filter((finding) => !(finding.source_type === "trend" && graded.has(finding.source_id))).map((finding) => {
    const { word, tone } = SEVERITIES[finding.severity_after];
    const notes: Card["notes"] = [];
    const card: Card = { id: finding.id, tone, word, title: "", text: "", figure: null, evidence: [], notes };
    const ratio = ratios.get(finding.source_id);
    const conflict = finding.source_type === "conflict" ? view.conflicts.find((item) => item.id === finding.source_id) : undefined;
    if (ratio) {
      card.ratio = ratio;
      card.evidence = inputs(ratio, facts);
      card.figure = figureFor(ratio, view.levels[ratio.code], card.evidence);
      Object.assign(card, ratioWords(finding, ratio, view.levels[ratio.code], facts));
      const trend = trends.get(ratio.id);
      if (trend && finding.source_type === "ratio") card.text = `${card.text} ${endStop(trend)}`.trim();
    } else if (conflict) {
      Object.assign(card, conflictCard(conflict, view, facts), { id: finding.id, tone, word });
    } else {
      const claim = claims.get(finding.source_id);
      const [, title = finding.summary, rest = ""] = /^(.*?)\s*(?:\(([^()]*)\))?$/s.exec(finding.summary) ?? [];
      card.title = claim ? "A claim is contradicted" : title;
      card.text = claim ? [claim.text, claim.reason].filter(Boolean).map((text) => endStop(text!)).join(" ") : rest && endStop(rest.charAt(0).toUpperCase() + rest.slice(1));
      card.evidence = claim ? (claim.evidence_fact_ids ?? []).flatMap((id) => facts.get(id) ?? []) : [facts.get(finding.source_id)].filter((fact) => fact !== undefined);
    }
    const judgement = judgements.get(finding.id);
    if (judgement) notes.unshift({ lead: judgement.answer === "unclear" ? "The evidence is unclear:" : finding.severity_after !== finding.severity ? `Lowered from ${SEVERITIES[finding.severity].word}:` : "What it means:", text: plain(judgement.reason, view.ratios) });
    const action = actions.find((item) => item.finding_id === finding.id);
    if (action && !conflict) notes.push({ lead: "Next step:", text: endStop(action.what) });
    return { card, rank: RANK[finding.severity_after] };
  });
  made.sort((one, two) => one.rank - two.rank);
  const explained = view.conflicts.filter((conflict) => conflict.state === "explained").map((conflict) => conflictCard(conflict, view, facts));
  return { cards: [...made.filter((item) => item.rank < 3).map((item) => item.card), ...explained], small: made.filter((item) => item.rank === 3).map((item) => item.card) };
}

const withoutCode = (finding: Finding) => finding.summary.replace(/^[A-Z]+\d+ /, "");

function ratioWords(finding: Finding, ratio: Ratio, rule: LevelRule | undefined, facts: Map<string, Fact>): Pick<Card, "title" | "text"> {
  const standard = `${ratio.code} ${ratio.name}: ${ratio.display}.`;
  if (!finding.summary.startsWith(standard)) {
    const [title = "", ...rest] = withoutCode(finding).split(/\.\s+/);
    return { title: title.replace(/\.$/, ""), text: rest.length ? endStop(rest.join(". ")) : "" };
  }
  const extra = finding.summary.slice(standard.length).trim();
  const said = ratio.result === "not_meaningful" ? ratio.notes?.[0] : undefined;
  const title = said ? `${ratio.name}: ${lowerFirst(said)}` : `${ratio.name} is ${ratioText(ratio, facts)}`;
  const row = byItsLimits(ratio, rule) ? levelRows(rule).find((item) => item.word === (ratio.raw_level === "high" ? "High" : "Healthy")) : undefined;
  const limit = row ? (row.word === "High" ? `${row.text} is high.` : `Healthy is ${lowerFirst(row.text)}.`) : endStop((said ? ratio.notes?.[1] : ratio.notes?.[0]) ?? (rule ? ratio.formula : ""));
  return { title, text: [limit === "." ? "" : limit, extra].filter(Boolean).join(" ") };
}

function conflictCard(conflict: Conflict, view: ReportView, facts: Map<string, Fact>): Card {
  const explained = conflict.state === "explained";
  const severity = conflict.severity ? SEVERITIES[conflict.severity] : null;
  return {
    id: conflict.id, tone: explained ? "ok" : (severity?.tone ?? ""), word: explained ? "Explained" : (severity?.word ?? "Open"), title: CONFLICTS[conflict.type], text: endStop(plain(conflict.likely_explanation, view.ratios)), figure: conflictFigure(conflict, facts, view.claims, view),
    evidence: (conflict.fact_ids ?? []).flatMap((id) => facts.get(id) ?? []), notes: conflict.settling_action ? [{ lead: explained ? "What settles it:" : "Next step:", text: endStop(plain(conflict.settling_action, view.ratios)) }] : [],
  };
}

/** "2 high", "1 medium", "1 explained", for beside the heading. */
export function cardCounts(cards: Card[]): { word: string; tone: Tone }[] {
  return [...new Set(cards.map((card) => card.word))].map((word) => {
    const same = cards.filter((card) => card.word === word);
    return { word: `${same.length} ${word.toLowerCase()}`, tone: same[0]!.tone };
  });
}

// ------------------------------------------------------------------ where a fact is used
export const SECTIONS: Partial<Record<Section["key"], string>> & { actions: string; coverage: string } = { decision_summary: "Why this result", company_snapshot: "The company", analysis: "The analysis in words", contradictions: "Contradictions", risks_and_changes: "Risks and what could change", actions: "What to do next", coverage: "Questions we asked", sources: "Sources" };
export type Use = { label: string; href: string };

/** Everything in the report that rests on this fact or this ratio. */
export function usedIn(view: ReportView, at: { pageId: string; factId?: string | null; ratioId?: string | null }): Use[] {
  const report = reportHref(view.case.id, olderVersion(view));
  const { factId, ratioId } = at;
  const uses: Use[] = [];
  const codes = new Set(["L16", "L17", "L1", "T3", "K1", "N1", "S1", "RETURN"]);
  const { shown } = ratioRows(view.ratios);
  const using = factId ? shown.filter((ratio) => ratio.input_fact_ids?.includes(factId)) : [];
  const own = view.ratios.find((ratio) => ratio.id === ratioId);
  if (view.verdict && (own ? codes.has(own.code) : using.some((ratio) => codes.has(ratio.code)) || view.ratios.some((ratio) => ratio.code === "RETURN" && factId && ratio.input_fact_ids?.includes(factId)))) uses.push({ label: "Verdict", href: report });
  uses.push(...using.filter((ratio) => ratio.id !== ratioId).map((ratio) => ({ label: ratio.name, href: sourceHref(view, at.pageId, factId, ratio.id) })));
  if (factId && !own) {
    uses.push(...view.findings.filter((finding) => finding.source_type === "event" && finding.source_id === factId).map((finding) => ({ label: finding.summary, href: `${report}#found` })));
    if (view.conflicts.some((conflict) => conflict.fact_ids?.includes(factId))) uses.push({ label: "A conflict between sources", href: `${report}#found` });
    if (view.claims.some((claim) => claim.evidence_fact_ids?.includes(factId))) uses.push({ label: "A test of a claim", href: `${report}#claims` });
  }
  for (const item of view.report?.sections ?? []) {
    if (item.key !== "actions") continue; // The other written sections aren't on this screen
    if (item.sentences?.some((sentence) => (own ? sentence.ratio_ids?.includes(own.id) : factId && sentence.fact_ids?.includes(factId)))) uses.push({ label: SECTIONS.actions, href: `${report}#${item.key}` });
  }
  return [...new Map(uses.map((use) => [use.label, use])).values()];
}

export const ENDED = new Set<Case["stage"]>(["finished", "stopped", "failed"]);
