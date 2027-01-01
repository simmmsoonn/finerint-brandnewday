import { existsSync, readFileSync } from "node:fs";
import { expect, test, vi } from "vitest";
import { DESIGNS, designOf, lastDesign, rememberDesign } from "./designs";

test("an unknown design opens as our own", () => {
  expect(designOf("orbit").label).toBe("Orbit");
  expect([designOf(null).name, designOf("../x").name]).toEqual(["house", "house"]);
});

test("each report remembers the design it was last seen in", () => {
  const kept = new Map<string, string>();
  vi.stubGlobal("localStorage", { getItem: (key: string) => kept.get(key) ?? null, setItem: (key: string, value: string) => void kept.set(key, value) });
  expect(lastDesign("one")).toBeNull();
  rememberDesign("one", "mosaic");
  rememberDesign("one", "dusk");
  rememberDesign("two", "house");
  expect([lastDesign("one")?.label, lastDesign("two")?.label]).toEqual(["Dusk", "House Style"]);
  kept.forEach((_, key) => kept.set(key, "a design that is gone"));
  expect(lastDesign("one")).toBeNull();
  // A browser can refuse to store anything. The report still opens
  const refuse = () => {
    throw new Error("refused");
  };
  vi.stubGlobal("localStorage", { getItem: refuse, setItem: refuse });
  rememberDesign("one", "orbit");
  expect(lastDesign("one")).toBeNull();
  vi.unstubAllGlobals();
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
