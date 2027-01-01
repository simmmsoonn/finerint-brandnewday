import { describe, expect, it } from "vitest";
import type { UpdateForm } from "@/api/types";
import { twoColumns, type Card } from "./report";
import { answersOf, filled, groupsOf, rateProblem, startOf, toUpdate } from "./update";

const form = {
  possible: true,
  unfinished: false,
  details: { amount: "50000000", currency: "HKD", tenor_months: 36, no_security: false },
  items: [
    { gap_id: "g1", item: "Purpose of the requested HKD 50,000,000 loan", request: "", fields: ["purpose"] },
    { gap_id: "g2", item: "Requested-loan figures: new_loan_rate", request: "", fields: ["amount", "tenor_months", "interest_rate", "security"] },
    { gap_id: "g3", item: "Revenue from the largest single customer", request: "", fields: [] },
  ],
} as UpdateForm;

describe("the form for missing data", () => {
  it("asks for what is missing, and not for what the case already says", () => {
    const { needed, others, questions } = groupsOf(form, "lender");
    expect(needed).toEqual(["purpose", "interest_rate", "security"]);
    expect(others).toEqual(["amount", "tenor_months", "facility_type", "repayment_source"]);
    expect(questions).toEqual([{ gap_id: "g3", name: "Revenue from the largest single customer" }]);
  });
  it("sends only what changed", () => {
    const start = startOf(form);
    expect(filled(toUpdate(form, start))).toBe(false);
    const body = toUpdate(form, { ...answersOf(answersOf(start, "interest_rate", "6.5"), "purpose", " New hotel tower "), texts: { g3: " ", g4: "5%" } });
    expect(body).toEqual({ details: { no_security: false, interest_rate: "0.065", purpose: "New hotel tower", repayment_source: undefined }, answers: [{ gap_id: "g4", text: "5%" }] });
    expect(filled(body)).toBe(true);
    expect(toUpdate(form, answersOf(start, "amount", "50000000", "USD")).details).toMatchObject({ amount: "50000000", currency: "USD" });
  });
  it("knows that none is an answer about security", () => {
    expect(toUpdate(form, answersOf(startOf(form), "security", "none")).details).toMatchObject({ no_security: true });
    expect(toUpdate(form, answersOf(startOf(form), "security", "Hotel in Macau")).details).toMatchObject({ no_security: false, collateral: "Hotel in Macau" });
  });
  it("checks the rate", () => {
    expect(["", "6.5", "12"].map(rateProblem)).toEqual([null, null, null]);
    expect([rateProblem("0"), rateProblem("650"), rateProblem("six")].every(Boolean)).toBe(true);
  });
});

describe("the two columns of findings", () => {
  const card = (id: string, notes = 0): Card => ({ id, tone: "bad", word: "High", title: id, text: "", figure: null, evidence: [], notes: Array.from({ length: notes }, () => ({ lead: "What it means", text: "x".repeat(200) })) }) as unknown as Card;
  const names = (cards: Card[]) => twoColumns(cards).map((column) => column.map((one) => one.card.id));
  it("lets both columns end at about the same place", () => {
    const all = ["a", "b", "c", "d", "e", "f", "g"].map((id) => card(id));
    const heights = [606, 524, 689, 537, 435, 382, 689]; // As measured in a real report
    const ends = twoColumns(all, heights).map((column) => column.reduce((sum, one) => sum + heights[one.order]!, 0));
    expect(Math.abs(ends[0]! - ends[1]!)).toBeLessThan(60);
    expect(twoColumns(all, heights).map((column) => column[0]!.card.id)).toEqual(["a", "b"]);
    expect(twoColumns([...all, ...all, ...all]).flat()).toHaveLength(21);
    expect(twoColumns([])).toEqual([]);
    expect(names([card("a", 4), card("b"), card("c"), card("d")])).toEqual([["a"], ["b", "c", "d"]]);
    expect(names([card("a")])).toEqual([["a"]]);
  });
});
