import { describe, expect, it } from "vitest";
import type { Conflict, Fact, Finding, LevelRule, Ratio, ReportView } from "@/api/types";
import { paperBlocks, place } from "./paper";
import { amount, bareValue, cardsOf, sum, group, keyTests, largeMoney, levelRows, limitText, money, olderVersion, onlyPart, period, plain, rangeOf, ratioRows, ratioText, reportHref, round, safeLink, scaleOf, shift, shortSummary, sourceHref, usedIn, webOnly, withoutQuestionIds } from "./report";

const L3: LevelRule = { name: "Net leverage", better: "lower", healthy: "3.0", high: "5.0", unit: "x", formula: "Net debt / EBITDA", capped: false };
const L16: LevelRule = { name: "Interest-only cover", better: "higher", healthy: "1.50", high: "1.00", unit: "x", formula: "Cash / interest", capped: false };
const ratio = (code: string, value: string | null, level: Ratio["level"], more: Partial<Ratio> = {}): Ratio => ({ id: `r_${code}`, code, name: code === "L3" ? "Net leverage" : code === "L16" ? "Interest-only cover" : code, case_name: "base", variant: "main", value, display: value == null ? "Not found" : `${value}x`, result: value == null ? "not_found" : "ok", formula: "a / b", input_fact_ids: [], level, raw_level: level, notes: [], sets_level: true, ...more }) as Ratio;
const fact = (id: string, value: string, more: Partial<Fact> = {}): Fact => ({ id, item: "net_profit", value, unit: "currency", currency: "RMB", scale: "million", page_id: "p1", document_id: "d1", document_title: "Accounts", page_number: 1, citation: { label: "GDS 20-F", tier: "A", document_id: "d1", text: "", pages: [] }, ...more }) as unknown as Fact;
const viewOf = (more: Partial<ReportView>): ReportView => ({ case: { id: "c1", goal: "lender", company_type: "ordinary", review_status: "Draft levels, not yet reviewed" }, report: null, verdict: null, decisions: [], ratios: [], findings: [], conflicts: [], claims: [], gaps: [], coverage: [], facts: [], sources: [], source_labels: {}, citations: {}, models: {}, levels: { L3, L16 }, edited: false, ...more }) as unknown as ReportView;

describe("numbers keep every stored digit", () => {
  it("groups thousands", () => {
    expect(group("33218.10")).toBe("33,218.10");
    expect(group("-1234567")).toBe("-1,234,567");
    expect(group("9007199254740993.123456789")).toBe("9,007,199,254,740,993.123456789");
  });
  it("moves the decimal point", () => {
    expect(shift("0.653", 2)).toBe("65.3");
    expect(shift("-0.03", 2)).toBe("-3");
    expect(shift("1", 2)).toBe("100");
    expect(shift("3365300000", -6)).toBe("3365.3");
    expect(shift("5", -3)).toBe("0.005");
    expect(shift("-0.0", 2)).toBe("0");
  });
  it("rounds half up", () => {
    expect(round("1.005", 2)).toBe("1.01");
    expect(round("-9.96", 1)).toBe("-10.0");
    expect(round("0.4", 0)).toBe("0");
    expect(round("2.5", 1)).toBe("2.5");
  });
  it("writes money, negative too", () => {
    expect(money("-55.8", "RMB", "million")).toBe("-RMB 55.8 million");
    expect(money("288.90", "HKD")).toBe("HK$288.90");
    expect(largeMoney("3365300000.00", "RMB")).toBe("RMB 3,365.3 million");
    expect(largeMoney("-2", "USD")).toBe("-US$2");
  });
  it("writes a large ratio amount as money, and leaves a multiple or a share price alone", () => {
    const held = new Map([["a", fact("a", "1")]]);
    const shown = (display: string, value: string) => ratioText(ratio("EBITDA", value, null, { display, input_fact_ids: ["a"] }), held);
    expect(shown("17,610,237,000.00", "17610237000")).toBe("RMB 17,610.2 million");
    expect(shown("19.16x", "19.16")).toBe("19.16x");
    expect(shown("182.40", "182.4")).toBe("182.40");
  });
  it("takes out the codes of stored facts, and keeps figures in brackets", () => {
    expect(withoutQuestionIds("Sales fell (fact 6399365831a5, fact 441a38eaefb8).")).toBe("Sales fell.");
    expect(withoutQuestionIds("Sales fell (fact_6399365831a5).")).toBe("Sales fell.");
    expect(withoutQuestionIds("Stock code (009992) and a sum (1234567)")).toBe("Stock code (009992) and a sum (1234567)");
  });
  it("writes a fact in its own unit", () => {
    expect(amount(fact("a", "33218.1"))).toBe("RMB 33,218.1 million");
    expect(amount(fact("a", "24.01", { unit: "percent", currency: null, scale: "one" }))).toBe("24.01%");
    expect(amount(fact("a", "9", { unit: "months", currency: null, scale: "one" }))).toBe("9 months");
    expect(amount({ value: null, text_value: "Yes", unit: null, currency: null, scale: "one" })).toBe("Yes");
  });
  it("names a period without moving its days", () => {
    expect(period({ period_start: "2025-01-01", period_end: "2025-12-31" })).toBe("2025");
    expect(period({ period_start: null, period_end: "2025-06-30" })).toBe("at 30 Jun 2025");
    expect(period({ period_start: "2024-07-01", period_end: "2025-06-30" })).toBe("1 Jul 2024 to 30 Jun 2025");
  });
});

describe("levels", () => {
  it("writes the limits in the ratio's unit", () => {
    expect([limitText("5.0", "x"), limitText("0.60", "percent"), limitText("-0.03", "points"), limitText("12", "months")]).toEqual(["5.00x", "60%", "-3 points", "12 months"]);
    expect(levelRows(L16).map((row) => row.text)).toEqual(["1.50x or more", "1.00x to 1.50x", "Below 1.00x"]);
    expect(levelRows({ ...L3, high: null }).map((row) => row.word)).toEqual(["Healthy", "Warning"]);
    expect(levelRows({ ...L3, healthy: null })).toEqual([]);
  });
  it("puts the marker inside the zone of its level", () => {
    const scale = scaleOf(ratio("L3", "6.15", "high"), L3)!;
    expect(scale.zones.map((zone) => zone.level)).toEqual(["healthy", "warning", "high"]);
    expect(scale.marker).toBeGreaterThan(scale.zones[0]!.share + scale.zones[1]!.share);
    expect(scaleOf(ratio("L16", "0.90", "high"), L16)!.marker).toBeLessThan(scaleOf(ratio("L16", "0.90", "high"), L16)!.zones[0]!.share);
    expect(scaleOf(ratio("L3", "60", "high"), L3)!.marker).toBe(98);
    expect(scaleOf(ratio("L3", "-0.2", "healthy"), L3)!.marker).toBe(1);
  });
  it("reads a bank's limits from its own requirement", () => {
    const K1: LevelRule = { name: "CET1 capital ratio", better: "higher", healthy: "0.02", high: "0.0", unit: "percent", formula: "", requirement: "0.115", capped: false };
    expect(sum("0.115", "0.02")).toBe("0.135");
    expect(levelRows(K1, "K1").map((row) => row.text)).toEqual(["13.5% or more", "11.5% to 13.5%", "Below 11.5%"]);
    expect(scaleOf(ratio("K1", "0.12", "warning"), K1)!.zones.map((zone) => zone.level)).toEqual(["high", "warning", "healthy"]);
    expect(scaleOf(ratio("K1", "0.12", "warning"), { ...K1, requirement: null })).toBeNull();
  });
  it("draws no scale if something else set the level", () => {
    expect(scaleOf(ratio("L3", "2.0", "high"), L3)).toBeNull();
    expect(scaleOf(ratio("L3", "6.15", "high", { level_source: "covenant" }), L3)).toBeNull();
    expect(scaleOf(ratio("L3", null, null), L3)).toBeNull();
  });
});

describe("picks", () => {
  it("keeps missing ratios apart", () => {
    const rows = ratioRows([ratio("L3", "6.15", "high"), ratio("L4", null, null), ratio("L3", "9", "high", { id: "x", variant: "unadjusted", sets_level: false }), ratio("L3", "9", null, { id: "y", case_name: "downside" }), ratio("DCF", "9", null)]);
    expect(rows.shown.map((row) => row.id)).toEqual(["r_L3"]);
    expect(rows.missing.map((row) => row.id)).toEqual(["r_L4"]);
  });
  it("says so if a core figure is missing", () => {
    const tests = keyTests(viewOf({ ratios: [ratio("L16", "0.90", "high"), ratio("L16", "0.19", null, { id: "d", case_name: "downside" }), ratio("L17", null, null)] }), new Map());
    expect(tests[0]!.hint).toBe("Interest-only cover. Needs 1.00x to pass. In the downside case: 0.19x");
    expect(tests[1]!.big).toBe("Not found");
  });
  it("orders the cards, joins a trend to its ratio, and shows a conflict's two sides", () => {
    const facts = [fact("a", "959.4"), fact("b", "901.2")];
    const finding = (id: string, source_type: Finding["source_type"], source_id: string, severity: Finding["severity"], summary: string) => ({ id, source_type, source_id, code: "L3", family: "debt_load", severity, severity_after: severity, summary }) as Finding;
    const conflict = { id: "k", question_id: "LEN-2", type: "number", fact_ids: ["a", "b"], claim_ids: [], harmless_causes_checked: [], likely_explanation: "One leaves out minorities", settling_action: "Ask the company", state: "open", severity: "medium" } as Conflict;
    const view = viewOf({ facts, conflicts: [conflict], ratios: [ratio("L3", "6.15", "high")], findings: [finding("2", "conflict", "k", "medium", "x"), finding("1", "ratio", "r_L3", "high", "L3 Net leverage: 6.15x."), finding("3", "trend", "r_L3", "medium", "L3 Net leverage got worse by 30% in one year, to 6.15x"), finding("4", "ratio", "r_L3", "low", "A listed risk")] });
    const { cards, small } = cardsOf(view, new Map(facts.map((item) => [item.id, item])));
    expect(cards.map((card) => card.title)).toEqual(["Net leverage is 6.15x", "Two figures don't match"]);
    expect(cards[0]!.text).toBe("Above 5.00x is high. Net leverage got worse by 30% in one year, to 6.15x.");
    expect(cards[1]!.figure).toMatchObject({ kind: "versus", caption: "RMB million", boxes: [{ value: "959.4" }, { value: "901.2" }] });
    expect(small).toHaveLength(1);
  });
  it("takes the writer's own sentences for the summary", () => {
    const say = (text: string, citation_result: string | null = null) => ({ id: text, text, kind: "fact", citation_result });
    const view = viewOf({ verdict: { label: "Lend", headline: "Model result: Lend (covers the borrower only, not a specific loan)", settled_because: null } as ReportView["verdict"], report: { sections: [{ key: "decision_summary", sentences: [say("Model result: Lend."), say("Draft levels, not yet reviewed."), say("Cash is strong."), say("Wrong.", "unsupported"), say("Debt is high.")] }] } as unknown as ReportView["report"] });
    expect(shortSummary(view).map((sentence) => sentence.text)).toEqual(["Cash is strong.", "Debt is high."]);
    expect(onlyPart(view)).toBe("Covers the borrower only, not a specific loan.");
  });
  it("lists where a fact is used", () => {
    const view = viewOf({ facts: [fact("a", "1")], verdict: {} as ReportView["verdict"], ratios: [ratio("L16", "0.90", "high", { input_fact_ids: ["a"] }), ratio("L3", "2", "healthy", { input_fact_ids: ["a"] })] });
    expect(usedIn(view, { pageId: "p1", factId: "a", ratioId: "r_L16" }).map((use) => use.label)).toEqual(["Verdict", "Net leverage"]);
  });
  it("links a fact only to parts that are on the report screen", () => {
    const sentence = { id: "s1", text: "Debt is high.", kind: "fact", fact_ids: ["a"], ratio_ids: [], conflict_ids: [] };
    const sections = ["decision_summary", "analysis", "contradictions", "risks_and_changes", "company_snapshot", "actions"].map((key) => ({ key, sentences: [sentence], actions: [] }));
    const view = viewOf({ report: { id: "rep", version: 1, sections } as unknown as ReportView["report"] });
    expect(usedIn(view, { pageId: "p1", factId: "a" }).map((use) => use.label)).toEqual(["What to do next"]);
  });
  it("replaces rule codes with names", () => {
    const ratios = [ratio("L16", "0.9", "high"), ratio("L3", "6", "high")];
    expect(plain("Only L16 is below 1.00x. L3 Net leverage: 6.15x (A3.6, A11)", ratios)).toBe("Only Interest-only cover is below 1.00x. Net leverage: 6.15x");
    expect(plain("L3 net leverage is high", ratios)).toBe("Net leverage is high");
    expect(plain("Settle A4 paper size (2025)", ratios)).toBe("Settle A4 paper size (2025)");
    expect(plain("The full patent schedule (STA-5), and a debt plan (EQ-8 and COM-4).", ratios)).toBe("The full patent schedule, and a debt plan.");
    expect(plain("It would close the five EQ-8 debt conflicts and answer LEN-3.", ratios)).toBe("It would close the five debt conflicts and answer this question.");
    expect(plain("2 critical questions are open: LEN-1, LEN-3", ratios)).toBe("2 critical questions are open");
    expect(plain("The notes are due in 2027 (fact_d07c2b9534cd).", ratios)).toBe("The notes are due in 2027.");
  });
  it("keeps labels on the value bar apart", () => {
    const range = rangeOf(["100", "101", "200"], "150")!;
    expect(range.labels[1]! - range.labels[0]!).toBeGreaterThanOrEqual(26.9);
    expect(range.marks[1]! - range.marks[0]!).toBeLessThan(2);
    expect(range.price).toBeCloseTo(50, 0);
  });
  it("links only to safe places", () => {
    expect(safeLink("https://www.sec.gov/a")).toBe("https://www.sec.gov/a");
    for (const address of ["javascript:alert(1)", "data:text/html,x", "https://www1.hkexnews.hk/a", "https://www.hkex.com.hk/", "nonsense", null]) expect(safeLink(address)).toBeNull();
  });
});

describe("a stored page", () => {
  it("makes rows from bars and marks the quote across cells", () => {
    const text = "RMB million\nRevenue | 11,432.3 | 10,322.1\nNet profit | 959.4\nThe end";
    const start = text.indexOf("Revenue");
    const blocks = paperBlocks(text, start, start + "Revenue | 11,432.3".length);
    expect(blocks.map((block) => block.kind)).toEqual(["text", "table", "text"]);
    const table = blocks[1] as Extract<(typeof blocks)[number], { kind: "table" }>;
    expect(table.rows).toHaveLength(2);
    expect(table.rows[0]!.map((cell) => cell.some((piece) => piece.marked))).toEqual([true, true, false]);
  });
  it("counts emoji as one character, like the backend", () => {
    expect(place("😀ab", 1)).toBe(2);
    expect(paperBlocks("😀 cash is 5", 2, 6)).toEqual([{ kind: "text", pieces: [{ text: "😀 ", marked: false }, { text: "cash", marked: true }, { text: " is 5", marked: false }] }]);
  });
});

it("figures that stand only on tier D web pages are counted once", () => {
  const fact = (id: string, item: string, document_id: string, tier: string, value: string | null = "1") => ({ id, item, document_id, tier, value }) as unknown as Fact;
  const sources = [{ id: "web", kind: "web_extract", tier: "D" }, { id: "deck", kind: "upload", tier: "D" }, { id: "report", kind: "filing", tier: "A" }] as ReportView["sources"];
  const facts = [fact("1", "revenue", "web", "D"), fact("2", "revenue", "web", "D"), fact("3", "net_profit", "web", "D"), fact("4", "net_profit", "report", "A"), fact("5", "forecast", "deck", "D"), fact("6", "owner", "web", "D", null)];
  expect(webOnly({ facts, sources })).toBe(1);
});

it("a value that already names its currency doesn't get a second one", () => {
  expect(money(bareValue("HKD 1,779.46"), "HKD")).toBe("HK$1,779.46");
  expect(money(bareValue("779.46"), "HKD")).toBe("HK$779.46");
});

it("links from an older version stay in that version", () => {
  const versions = [1, 2].map((version) => ({ version, created_at: "2027-01-01T00:00:00Z", available: true }));
  const shown = (version: number) => viewOf({ versions, report: { id: "rep", version, sections: [] } as unknown as ReportView["report"] });
  expect([olderVersion(shown(1)), olderVersion(shown(2)), olderVersion(viewOf({}))]).toEqual([1, undefined, undefined]);
  expect(sourceHref(shown(1), "p1", "a", "r")).toBe("/cases/c1/source/p1?fact=a&ratio=r&version=1");
  expect(sourceHref(shown(2), "p1", "a")).toBe("/cases/c1/source/p1?fact=a");
  expect(reportHref("c1", olderVersion(shown(1)))).toBe("/cases/c1/report?version=1");
});
