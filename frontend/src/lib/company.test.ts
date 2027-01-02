import { expect, it } from "vitest";
import type { Company } from "@/api/types";
import { choices, exchangesOf, fromHongKong, isListedStartup, listedAs, mustChoose, nameAndCode, placeName, proofOf } from "./company";

const company = (part: Partial<Company>): Company => ({ legal_name: "GDS Holdings Limited", confirmed_by_user: false, ...part }) as Company;

it("puts places in words", () => {
  expect(placeName("KY")).toBe("Cayman Islands");
  expect(placeName("US-CA")).toBe("California, United States");
  expect(placeName("Cayman Islands")).toBe("Cayman Islands");
  expect(placeName(null)).toBeNull();
});
it("says only what the records show", () => {
  const apple = company({ legal_name: "Apple Inc.", place_of_registration: "US-CA", scope_evidence: "Files with the SEC as CIK 320193 (Nasdaq)" });
  expect(exchangesOf(apple)).toBe("Nasdaq");
  expect(exchangesOf(company({ scope_evidence: "Files with the SEC as CIK 1 (no exchange listed)" }))).toBeNull();
  expect(proofOf(apple)).toBe("Registered in California, United States. Files with the SEC (Nasdaq).");
});
it("shows whose website counts as the company's own", () => {
  expect(proofOf(company({ listed_on_hkex: true, website: "https://en.mgmchinaholdings.com/investors" }))).toBe("Listed on HKEX. Its own website: en.mgmchinaholdings.com.");
});
it("shows the whole four-digit code", () => expect(nameAndCode(company({ stock_code: "0001.HK" }))).toBe("GDS Holdings Limited, 0001"));
it("offers each company once", () => {
  const mine = company({ stock_code: "9698.HK", lei: "A" });
  expect(choices(mine, [company({ lei: "A" })])).toEqual([mine]);
  expect(choices(mine, [company({ lei: "B" })])).toHaveLength(2);
});
it("asks for a choice when only a name was typed", () => {
  const typed = company({ legal_name: "CK" });
  const matches = [company({ legal_name: "CK Asset", lei: "A" }), company({ legal_name: "CK Hutchison", lei: "B" })];
  expect(choices(typed, matches)).toEqual(matches);
  expect(mustChoose(typed)).toBe(true);
  expect(mustChoose(matches[0]!)).toBe(false);
  expect(choices(typed, [])).toEqual([typed]);
});

it("refuses a listed company as a start-up", () => {
  const listed = company({ listed_on_hkex: true, stock_code: "0005.HK" });
  expect(isListedStartup("startup", listed)).toBe(true);
  expect(isListedStartup("startup", company({ stock_code: "0005.HK" }))).toBe(true);
  expect(isListedStartup("lender", listed)).toBe(false);
  expect(isListedStartup("startup", company({}))).toBe(false);
  expect(isListedStartup("startup", null)).toBe(false);
  expect(listedAs(listed)).toBe("It's listed on the Hong Kong stock exchange as 0005.");
});

it("lets a person say that a company without a public record is registered in Hong Kong", () => {
  const typed = company({ legal_name: "Harbour Robots Limited" });
  expect(mustChoose(typed)).toBe(true);
  const said = fromHongKong(typed);
  expect(said).toMatchObject({ legal_name: "Harbour Robots Limited", place_of_registration: "Hong Kong", hong_kong_incorporated: true });
  expect(mustChoose(said)).toBe(false);
  expect(proofOf(said)).toBe("Registered in Hong Kong.");
});
