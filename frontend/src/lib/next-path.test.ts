import { expect, test } from "vitest";
import { nextPath } from "./next-path";

test("a path on this site is kept", () => {
  expect(nextPath("/cases/case_1/report?tab=chat")).toBe("/cases/case_1/report?tab=chat");
});

test("anything else goes to my cases", () => {
  for (const bad of [null, "", "cases", "//evil.com", "/\\evil.com", "/\t/evil.com", "/.//evil.com", "https://evil.com", "javascript:alert(1)", "/login?next=/login"]) expect(nextPath(bad)).toBe("/");
});
