import { expect, test } from "vitest";
import type { Chart, Design } from "@/api/types";
import { barColour, chartSvg } from "./chart";

const design = { id: "house", ink: "#1a1d22", accent: "#b93a17", dark: "#1a1d22", shade: "#eeeef1", page: "#ffffff" } as Design;
const bars: Chart = { id: "results", kind: "bars", title: "How have sales changed?", unit: "RMB million", places: 1, labels: ["2024", "2025"], bars: [{ name: "Revenue", values: [100, 1234.5] }, { name: "Net profit", values: [null, -9] }], ranges: [], line_label: "", source: "", words: "Revenue grew." };

test("every bar has its exact value, and a missing one says so", () => {
  const made = chartSvg(bars, design);
  expect(made).toContain(">1,234.5<");
  expect(made).toContain(">−9.0<");
  expect(made).toContain(">Not found<");
  expect(made).toContain("Revenue grew.");
});

test("the price stands as one line across the ranges", () => {
  const made = chartSvg({ ...bars, kind: "range", places: 2, ranges: [{ label: "Cash flow", low: 619.33, middle: 771.81, high: 954.91 }], line: 350.6, line_label: "Price at 31 December 2026" }, design);
  for (const text of [">619.33<", ">771.81<", ">954.91<", "Price at 31 December 2026: 350.60"]) expect(made).toContain(text);
});

test("words from a company can't become part of the page", () => {
  const made = chartSvg({ ...bars, kind: "range", ranges: [{ label: "<img src=x onerror=alert(1)>", low: 1, middle: 2, high: 3 }] }, design);
  expect(made).not.toContain("<img");
});

test("a bar is lighter than the mark on it", () => expect(barColour(design)).toBe("#a8a9ab"));
