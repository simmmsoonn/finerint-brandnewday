import { expect, test } from "vitest";
import type { Case } from "@/api/types";
import { caseLine, caseStatus, pickCases } from "./status";

const make = (changes: Partial<Case>, name = "GDS Holdings Limited") =>
  ({ id: "case_1", goal: "lender", stage: "intake", started: true, created_at: "2026-12-30T02:00:00Z", counts: {}, company: { legal_name: name, stock_code: null }, ...changes }) as Case;

test("each stage has its own words", () => {
  const result = (draft_verdict: string, draft_verdict_label: string) => caseStatus(make({ stage: "finished", draft_verdict, draft_verdict_label }));
  expect(result("lend_with_conditions", "Lend with conditions")).toEqual({ words: "Lend with conditions", tone: "ok" });
  expect(result("hold", "Hold")).toEqual({ words: "Hold", tone: "medium" });
  expect(result("dont_invest", "Don't invest")).toEqual({ words: "Don't invest", tone: "high" });
  expect(caseStatus(make({ stage: "finished" }))).toEqual({ words: "No decision", tone: "medium" });
  expect(caseStatus(make({ stage: "researching", counts: { questions_answered: 5, questions_total: 10 } })).words).toBe("Researching · 5 of 10 questions");
  expect(caseStatus(make({ started: false })).words).toBe("Not started");
  expect(caseStatus(make({})).words).toBe("Making the plan");
  expect(caseStatus(make({ stage: "awaiting_approval" })).tone).toBe("act");
});

test("files are called sources once the research has started", () => {
  expect(caseLine(make({ stage: "awaiting_approval", counts: { sources_read: 1 } }))).toBe("Lender · 30 Dec · 1 file");
  expect(caseLine(make({ stage: "finished", counts: { sources_read: 6 } }))).toBe("Lender · 30 Dec · 6 sources");
  expect(caseLine(make({}))).toBe("Lender · 30 Dec");
});

test("search and sort", () => {
  const cases = [make({ created_at: "2026-12-29T02:00:00Z" }, "Prenetics Global Limited"), make({ created_at: "2026-12-30T02:00:00Z" })];
  const names = (list: Case[]) => list.map((item) => item.company.legal_name[0]);
  expect(names(pickCases(cases, "", "recent"))).toEqual(["G", "P"]);
  expect(names(pickCases([...cases].reverse(), "", "name"))).toEqual(["G", "P"]);
  expect(names(pickCases(cases, "pren lender", "recent"))).toEqual(["P"]);
});
