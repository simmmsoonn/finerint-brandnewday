import { existsSync } from "node:fs";
import { expect, test } from "vitest";
import { DESIGNS, designOf } from "./designs";

test("an unknown design opens as our own", () => {
  expect(designOf("orbit").label).toBe("Orbit");
  expect([designOf(null).name, designOf("../x").name]).toEqual(["house", "house"]);
});

test("every design has its pictures", () => {
  for (const { name } of DESIGNS) {
    expect(existsSync(`public/designs/${name}-small.png`), name).toBe(true);
    if (name !== "house") expect(existsSync(`public/designs/${name}.jpg`), name).toBe(true);
  }
});
