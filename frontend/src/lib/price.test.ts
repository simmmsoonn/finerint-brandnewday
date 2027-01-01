import { describe, expect, it } from "vitest";
import { cleanPrice, filledPrice, foundAt, listingCurrency, looksOld, NO_PRICE, priceProblem, wholeValue, yahooLink } from "./price";

it("builds the link from the stock code, whatever its length", () => {
  expect(yahooLink("700")).toBe("https://finance.yahoo.com/quote/0700.HK/");
  expect(yahooLink("0005.HK")).toBe("https://finance.yahoo.com/quote/0005.HK/");
  expect(yahooLink("80700")).toBe("https://finance.yahoo.com/quote/80700.HK/");
  expect([yahooLink(""), yahooLink(null), yahooLink("TCEHY"), yahooLink("0")]).toEqual([null, null, null, null]);
});
it("knows the renminbi counters", () => expect([listingCurrency("80700"), listingCurrency("700"), listingCurrency("8123")]).toEqual(["RMB", "HKD", "HKD"]));
it("keeps one point", () => expect([cleanPrice("HK$348.20"), cleanPrice("1,234.5"), cleanPrice("1.2.3")]).toEqual(["348.20", "1234.5", "1.23"]));
it("needs a price above zero and a date that isn't later than the case", () => {
  const price = { ...NO_PRICE, amount: "10", day: "2026-12-31" };
  expect(priceProblem(NO_PRICE, "2027-01-01")).toEqual({});
  expect(priceProblem(price, "2027-01-01")).toEqual({});
  expect(priceProblem({ ...price, amount: "0" }, "2027-01-01").amount).toBeTruthy();
  expect(priceProblem({ ...price, day: "" }, "2027-01-01").day).toBeTruthy();
  expect(priceProblem(price, "2026-06-30").day).toContain("on or before");
});
it("sees an old price, and not a weekend or a holiday week", () => {
  const price = { ...NO_PRICE, amount: "10", day: "2026-12-24" };
  expect(looksOld(price, "2026-12-31")).toBe(false);
  expect(looksOld({ ...price, day: "2026-12-01" }, "2026-12-31")).toBe(true);
  expect(looksOld({ ...price, day: "" }, "2026-12-31")).toBe(false);
});
it("shows what the whole company is worth at a price", () => {
  expect(wholeValue("350.60", "HKD", "9092234841")).toBe("HKD 3,187.7 billion");
  expect(wholeValue("35060", "HKD", "9092234841")).toBe("HKD 318,773.8 billion"); // A missing point is easy to see
  expect(wholeValue("0.50", "HKD", "400000000")).toBe("HKD 200.0 million");
  expect([wholeValue("", "HKD", "1000"), wholeValue("5", "HKD", null)]).toEqual([null, null]);
});

describe("the price that fills itself in", () => {
  const found = { available: true, price: "350.6", currency: "HKD", day: "2026-12-31", source: "Yahoo Finance, found automatically" };
  const filled = { amount: "350.6", currency: "HKD", day: "2026-12-31", source: found.source };
  it("fills empty boxes", () => expect(filledPrice(NO_PRICE, found, false)).toEqual(filled));
  it("never replaces what the person typed, or emptied", () => {
    expect(filledPrice({ ...NO_PRICE, amount: "12" }, found, true)).toBeNull();
    expect(filledPrice(NO_PRICE, found, true)).toBeNull();
  });
  it("knows a price that the app found from one that a person took from the same site", () => {
    expect([foundAt(found.source), foundAt("Marketstack closing price"), foundAt("Yahoo Finance"), foundAt(null)]).toEqual(["Yahoo Finance", "the market data service Marketstack", undefined, undefined]);
  });
  it("goes when the company or the date changes, until there is a new one", () => {
    expect(filledPrice(filled, undefined, false)).toEqual(NO_PRICE);
    expect(filledPrice(filled, { ...found, price: "81.4" }, false)?.amount).toBe("81.4");
    expect(filledPrice(filled, found, false)).toBeNull();
  });
});
