/** What a card on "My cases" says about its case. */
import type { Case, Stage } from "@/api/types";
import { GOAL_NAMES, plural, shortDate, type Tone } from "@/lib/words";

const WORDS: Record<Exclude<Stage, "finished" | "researching">, { words: string; tone: Tone }> = {
  intake: { words: "Making the plan", tone: "" },
  awaiting_approval: { words: "Needs you: approve the plan", tone: "act" },
  cross_checking: { words: "Checking the facts…", tone: "" },
  calculating: { words: "Checking the numbers…", tone: "" },
  deciding: { words: "Checking the result…", tone: "" },
  writing: { words: "Writing the report…", tone: "" },
  verifying: { words: "Checking the sources…", tone: "" },
  out_of_scope: { words: "Not a Hong Kong company", tone: "medium" },
  stopped: { words: "Stopped", tone: "" },
  failed: { words: "Something went wrong", tone: "high" },
};

/** Green is a yes, with or without conditions. The rest is a "not now" or a no. */
const RESULTS: Record<string, Tone> = { lend: "ok", lend_with_conditions: "ok", no_lend_for_now: "medium", no_lend: "high", buy: "ok", hold: "medium", sell: "high", invest: "ok", invest_with_conditions: "ok", dont_invest_for_now: "medium", dont_invest: "high" };

export function caseStatus(item: Case): { words: string; tone: Tone } {
  const stage = item.stage ?? "intake";
  if (stage === "finished") return item.draft_verdict_label ? { words: item.draft_verdict_label, tone: RESULTS[item.draft_verdict ?? ""] ?? "" } : { words: "No decision", tone: "medium" };
  if (stage === "researching") {
    const { questions_answered: answered = 0, questions_total: total = 0 } = item.counts;
    return { words: total ? `Researching · ${answered} of ${plural(total, "question")}` : "Researching", tone: "" };
  }
  if (stage === "intake" && !item.started) return { words: "Not started", tone: "" };
  return WORDS[stage];
}

/** "Lender · 30 Dec · 6 sources". Before the research there are only the person's own files. */
export function caseLine(item: Case): string {
  const read = item.counts.sources_read ?? 0;
  const early = ["intake", "awaiting_approval"].includes(item.stage ?? "intake");
  return [GOAL_NAMES[item.goal], shortDate(item.created_at), read > 0 && plural(read, early ? "file" : "source")].filter(Boolean).join(" · ");
}

/** "2 reports ready to read", under the title. */
export function readyWords(cases: Case[]): string {
  const ready = cases.filter((item) => item.stage === "finished").length;
  return ready ? `${plural(ready, "report")} ready to read` : "No report is ready yet";
}

export type Order = "recent" | "name";

export function pickCases(cases: Case[], search: string, order: Order): Case[] {
  const words = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const found = cases.filter((item) => {
    const text = [item.company.legal_name, item.company.stock_code, caseLine(item), caseStatus(item).words].join(" ").toLowerCase();
    return words.every((word) => text.includes(word));
  });
  const recent = (a: Case, b: Case) => Date.parse(b.created_at) - Date.parse(a.created_at);
  return found.sort(order === "recent" ? recent : (a, b) => a.company.legal_name.localeCompare(b.company.legal_name, "en") || recent(a, b));
}
