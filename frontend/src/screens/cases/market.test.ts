import { expect, test } from "vitest";
import { linePath, signed, tilesOf } from "./market";

test("the index stands in every group, and a share only in its own", () => {
  expect(tilesOf("finance").map((tile) => tile.name)).toEqual(["Hang Seng Index", "HSBC", "AIA", "CCB"]);
  expect(tilesOf("all")).toHaveLength(8);
});
test("a fall has a minus sign, so its colour isn't needed", () => expect([signed(-0.62), signed(1.23)]).toEqual(["−0.62%", "+1.23%"]));
test("a flat line doesn't divide by zero", () => expect(linePath([5, 5]).stroke).toBe("M0.0 22.0L100.0 22.0"));
