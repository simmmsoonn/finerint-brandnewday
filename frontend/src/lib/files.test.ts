import { expect, test } from "vitest";
import { checkFile, guessType, uploadForm } from "./files";

test("only readable files of up to 50 MB are accepted", () => {
  expect(checkFile({ name: "Report.PDF", size: 10 })).toBeNull();
  expect(checkFile({ name: "Report.pdf", size: 50 * 1024 * 1024 })).toBeNull();
  expect(checkFile({ name: "Report.pdf", size: 50 * 1024 * 1024 + 1 })).toMatch(/50 MB/);
  expect(checkFile({ name: "Report.pdf", size: 0 })).toMatch(/empty/);
  expect(checkFile({ name: "Accounts.xls", size: 10 })).toMatch(/\.xlsx/);
  expect(checkFile({ name: "notes", size: 10 })).toMatch(/Only PDF/);
});

test("a type is guessed only when the name says it and the goal has it", () => {
  expect(guessType("lender", "GDS_2025_annual_report.pdf")).toBe("annual_report");
  expect(guessType("lender", "Unaudited accounts.xlsx")).toBe("management_accounts");
  expect(guessType("startup", "Pitch deck.pdf")).toBe("pitch_deck");
  expect(guessType("lender", "Pitch deck.pdf")).toBe("");
  expect(guessType("lender", "scan 12.pdf")).toBe("");
});

test("the form leaves out a date that isn't known", () => {
  const file = new File(["x"], "a.pdf");
  expect(uploadForm(file, "other").has("published_on")).toBe(false);
  expect(uploadForm(file, "other", "2026-01-31").get("published_on")).toBe("2026-01-31");
});
