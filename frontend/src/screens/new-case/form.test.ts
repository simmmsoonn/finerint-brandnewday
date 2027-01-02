import { expect, test } from "vitest";
import type { CompanyMatch } from "@/api/types";
import { clearMatch, digitsOf, EMPTY_LOAN, monthsProblem, plainCode, publishedProblem, securityOf, toNewCase, withCommas, type Form } from "./form";

const match = (legal_name: string, stock_code: string | null = null) => ({ company: { legal_name, stock_code, confirmed_by_user: false }, proof: "", in_scope: true }) as CompanyMatch;
const TODAY = "2026-12-31";
const form = (changes: Partial<Form> = {}): Form => ({ goal: "lender", company: { match: match("GDS Holdings Limited", "9698.HK") }, borrower: "large", asOf: TODAY, worry: "", loan: EMPTY_LOAN, ...changes });

test("amounts", () => {
  expect(withCommas(digitsOf("50000000"))).toBe("50,000,000");
  expect(digitsOf("HK$50,000,000.00")).toBe("50000000");
  expect(digitsOf("007")).toBe("7");
});

test("stock codes", () => {
  expect(plainCode("09698.HK")).toBe("9698");
  expect(plainCode("0001")).toBe("1");
  expect(plainCode(null)).toBe("");
});

test("months and dates", () => {
  expect(monthsProblem("")).toBeNull();
  expect(monthsProblem("36")).toBeNull();
  expect(monthsProblem("601")).not.toBeNull();
  expect(publishedProblem("", TODAY, TODAY)).toBeNull();
  expect(publishedProblem("", "2026-04-30", TODAY)).toMatch(/Add its date/);
  expect(publishedProblem("2026-05-01", "2026-04-30", TODAY)).toMatch(/after/);
});

test("a match is taken without asking only if it is clear", () => {
  const many = [match("CK Hutchison Holdings Limited"), match("CK Asset Holdings Limited")];
  expect(clearMatch(many, "ck")).toBeNull();
  expect(clearMatch(many, "CK Asset Holdings")).toBe(many[1]);
  expect(clearMatch([many[0]!], "ck")).toBe(many[0]);
  expect(clearMatch([], "ck")).toBeNull();
  const listed = { ...match("Tencent Holdings Limited", "0700.HK") };
  listed.company = { ...listed.company, listed_on_hkex: true };
  const shell = { ...match("Tencent Limited"), in_scope: null };
  expect(clearMatch([listed, shell, match("Tencent Mobility Limited")], "Tencent")).toBe(listed);
  expect(clearMatch([shell, match("Tencent Mobility Limited")], "Tencent")).toBeNull();
  // "Lippo" is exactly Lippo Limited, which isn't listed any more. Lippo China Resources is, so the person sees both
  const resources = { ...match("LIPPO CHINA RESOURCES LTD", "0156.HK") };
  resources.company = { ...resources.company, listed_on_hkex: true };
  expect(clearMatch([resources, match("LIPPO LIMITED")], "lippo")).toBeNull();
});

test("a lender case carries the loan, with the amount as text", () => {
  const body = toNewCase(form({ loan: { ...EMPTY_LOAN, amount: "50000000", currency: "USD", months: "36", security: "None" } }), TODAY);
  expect(body.intake).toMatchObject({ amount: "50000000", currency: "USD", tenor_months: 36 });
  expect(body.intake?.collateral).toBeUndefined();
  expect(body.company?.stock_code).toBe("9698.HK");
  expect(body.as_of_date).toBeUndefined();
});

test("other goals carry no loan and no borrower type", () => {
  const body = toNewCase(form({ goal: "equity", asOf: "2026-04-30", loan: { ...EMPTY_LOAN, amount: "5" } }), TODAY);
  expect(body.intake?.amount).toBeUndefined();
  expect(body.borrower_type).toBeUndefined();
  expect(body.as_of_date).toBe("2026-04-30");
});

test("a name used as typed isn't a confirmed company", () => {
  const body = toNewCase(form({ company: { typedName: " Small Shop ", typedCode: "" } }), TODAY);
  expect(body).toMatchObject({ company_name: "Small Shop" });
  expect(body.company).toBeUndefined();
  expect(body.stock_code).toBeUndefined();
});

test("a guarantor alone never makes a loan secured", () => {
  expect(securityOf("None")).toEqual({});
  expect(securityOf("Office in Kowloon")).toEqual({ collateral: "Office in Kowloon" });
  expect(securityOf("Personal guarantee by Mr A and Ms B")).toEqual({ guarantor: "Personal guarantee by Mr A and Ms B" });
  expect(securityOf("Mortgage on a flat, guarantee by the owner")).toEqual({ collateral: "Mortgage on a flat", guarantor: "guarantee by the owner" });
});
