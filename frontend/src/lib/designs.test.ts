import { existsSync, readFileSync } from "node:fs";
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

test("the styles only name pictures that exist", () => {
  const named = [...readFileSync("src/styles/designs.css", "utf8").matchAll(/url\((\/designs\/[^)]+)\)/g)].map((found) => found[1]!);
  expect(named.length).toBeGreaterThan(12);
  expect(named.filter((path) => !existsSync(`public${path}`))).toEqual([]);
});
