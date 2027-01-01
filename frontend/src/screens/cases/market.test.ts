import { expect, test } from "vitest";
import type { MarketShare } from "@/api/types";
import { closeWords, linePath, sectorsOf, signed } from "./market";

const share = (code: string, sector: MarketShare["sector"]): MarketShare => ({ code, name: code, sector, day: "2026-12-30", price: "1.00", currency: "HKD", change: 0, history: [1] });

test("a group without a share has no button", () => expect(sectorsOf([share("0700", "technology"), share("0941", "other")]).map(({ key }) => key)).toEqual(["all", "technology", "other"]));
test("a fall has a minus sign, so its colour isn't needed", () => expect([signed(-0.62), signed(1.23), signed(0)]).toEqual(["−0.62%", "+1.23%", "0.00%"]));
test("the day of the close is always named", () => expect(closeWords("2026-12-30")).toBe("Close, 30 Dec 2026"));
test("a flat line doesn't divide by zero, and one price has no line", () => {
  expect(linePath([5, 5])?.stroke).toBe("M0.0 22.0L100.0 22.0");
  expect(linePath([5])).toBeNull();
});
