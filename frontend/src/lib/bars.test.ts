import { expect, test } from "vitest";
import { barLines, parseBars } from "./bars";

test("the longest bar is the largest figure", () => {
  expect(parseBars("Interest-only cover | 0.90x | high\n12-month cash cover | 2.10x | healthy\n")).toEqual([
    { label: "Interest-only cover", value: "0.90x", level: "high", width: 43 },
    { label: "12-month cash cover", value: "2.10x", level: "healthy", width: 100 },
  ]);
});

test("reads commas, brackets, minus signs and big units", () => {
  const widths = (text: string) => parseBars(text)?.map((bar) => bar.width);
  expect(widths("Net profit | RMB 959.4 million | none\nOne-off gain | RMB 2,364.1 million | warning\nOperating loss | RMB (55.8) million | high")).toEqual([41, 100, 2]);
  expect(widths("A | -50% | high\nB | 100% | none")).toEqual([50, 100]);
  expect(widths("A | HKD 1.5 billion | none\nB | HKD 750 million | none")).toEqual([100, 50]);
  expect(widths("A | 0 | none\nB | 0 | none")).toEqual([0, 0]);
});

test.each([
  ["one line", "A | 1x | high"],
  ["five lines", "A | 1x | high\n".repeat(5)],
  ["an unknown level", "A | 1x | bad\nB | 2x | high"],
  ["no level", "A | 1x\nB | 2x"],
  ["no figure", "A | unknown | none\nB | 2x | high"],
  ["mixed units", "A | 0.90x | high\nB | RMB 5 million | none"],
  ["nothing", ""],
])("refuses %s", (_, text) => expect(parseBars(text)).toBeNull());

test("a block that can't be drawn becomes plain lines", () => {
  expect(barLines("| Cover | 0.90x | high |\n\nProfit | RMB 5 million | none\nJust words")).toEqual(["Cover: 0.90x, high", "Profit: RMB 5 million", "Just words"]);
});
