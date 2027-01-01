import { describe, expect, it } from "vitest";
import type { ProgressEvent } from "@/api/types";
import { addEvents, bars, barsAt, countedTo, countTime, ducks, fakeShare, headline, logLines, newestRun, sentence, usualTime, withoutRules, type SeenEvent } from "./progress";

const START = Date.parse("2026-12-30T20:22:14Z");
const at = (seconds: number) => START + seconds * 1000;

/** A real lender run on GDS, as the backend sent it: seconds, stage, agent, words. Long messages are cut. */
const REAL: [number, ProgressEvent["stage"], ProgressEvent["agent"], string][] = [
  [0, "intake", "intake", "Looking up GDS Holdings Limited"],
  [20, "intake", "intake", "The Hong Kong stock code 9698.HK couldn't be checked automatically. Confirm it before research starts."],
  [20, "awaiting_approval", "system", "The plan is ready for you to approve"],
  [21, "researching", "supervisor", "Research round 1 of 3"],
  [29, "researching", "legal", "Legal and ownership researcher started on LEN-5, COM-4, COM-1"],
  [29, "researching", "financial", "Financial researcher started on LEN-3, LEN-2, LEN-4"],
  [29, "researching", "goal", "Goal specialist started on LEN-1, LEN-6, LEN-7"],
  [29, "researching", "business", "Business and news researcher started on COM-5, COM-3, COM-2"],
  [203, "researching", "legal", "Legal and ownership researcher finished"],
  [206, "researching", "goal", "Goal specialist finished"],
  [334, "researching", "business", "Business and news researcher finished"],
  [342, "researching", "financial", "Financial researcher finished"],
  [343, "researching", "financial", "Code added 5 reported figures that weren't found by hand"],
  [343, "cross_checking", "cross_checker", "Comparing facts from different sources"],
  [346, "cross_checking", "cross_checker", "Not counted as an event: Another loan can force ours into default. The passage only describes contractual terms: cross-default pro"],
  [371, "cross_checking", "cross_checker", "Now cited from the original document: Colocation services generated RMB10,373.4 million, or 90.8% of total net revenue in 2025, so"],
  [390, "cross_checking", "cross_checker", "Now cited from the original document: For FY2026 GDS guided total revenue of RMB12,400-12,900 million (up about 8.5%-12.8%) and ad"],
  [394, "cross_checking", "cross_checker", "Now cited from the original document: GDS completed a US$300 million private placement of Series B convertible preferred shares to"],
  [578, "cross_checking", "cross_checker", "10 of 12 questions answered, 3 conflicts logged"],
  [578, "researching", "supervisor", "Research round 2 of 3"],
  [592, "researching", "supervisor", "Following up on facts that rest on news"],
  [592, "researching", "financial", "Financial researcher started on LEN-3, LEN-4"],
  [592, "researching", "business", "Business and news researcher started on COM-2"],
  [592, "researching", "legal", "Legal and ownership researcher started on LEN-7"],
  [592, "researching", "goal", "Goal specialist started on LEN-1, LEN-6"],
  [667, "researching", "legal", "Legal and ownership researcher finished"],
  [727, "researching", "goal", "Goal specialist finished"],
  [773, "researching", "financial", "Financial researcher finished"],
  [825, "researching", "business", "Business and news researcher finished"],
  [825, "cross_checking", "cross_checker", "Comparing facts from different sources"],
  [828, "cross_checking", "cross_checker", "Not counted as an event: Planned management change. The passage describes Mr. Wojtaszek's roles at PURE data centers and DayOne; i"],
  [829, "cross_checking", "cross_checker", "Not counted as an event: Planned management change. The passage mentions Mr. Huang's role as chairman of DayOne until April 2026, "],
  [1006, "cross_checking", "cross_checker", "10 of 12 questions answered, 4 conflicts logged"],
  [1006, "researching", "supervisor", "Research round 3 of 3"],
  [1027, "researching", "financial", "Financial researcher started on LEN-3"],
  [1027, "researching", "legal", "Legal and ownership researcher started on LEN-5, LEN-7"],
  [1027, "researching", "goal", "Goal specialist started on LEN-1, LEN-6"],
  [1075, "researching", "financial", "Financial researcher finished"],
  [1086, "researching", "legal", "Legal and ownership researcher finished"],
  [1133, "researching", "goal", "Goal specialist finished"],
  [1133, "cross_checking", "cross_checker", "Comparing facts from different sources"],
  [1192, "cross_checking", "cross_checker", "10 of 12 questions answered, 4 conflicts logged"],
  [1192, "calculating", "calculator", "Calculating ratios, stress cases and the best verdict allowed"],
  [1192, "calculating", "calculator", "14 ratios calculated, 12 findings to judge"],
  [1192, "deciding", "decision", "Judging 12 findings in 3 separate runs"],
  [1221, "deciding", "decision", "Draft verdict: No lend for now"],
  [1221, "writing", "writer", "Writing the report from stored facts"],
  [1284, "writing", "writer", "All eight sections are written"],
  [1284, "verifying", "citation_checker", "Checking 65 factual sentences against their sources"],
  [1358, "verifying", "citation_checker", "11 sentences aren't fully supported"],
  [1358, "writing", "writer", "Rewriting unsupported sentences in 5 sections"],
  [1372, "verifying", "citation_checker", "Checking 20 factual sentences against their sources"],
  [1406, "verifying", "citation_checker", "Every factual sentence is supported"],
  [1406, "finished", "system", "The report is ready"],
];
const END = REAL.at(-1)![0];
const run: SeenEvent[] = REAL.map(([seconds, stage, agent, message], index) => ({ id: index + 1, time: new Date(at(seconds)).toISOString(), stage, agent, message, counts: {} }));
const until = (seconds: number) => run.filter((event) => Date.parse(event.time) <= at(seconds));
const QUESTIONS = [{ id: "COM-2", text: "Who are the directors and key managers (A3.6, A11)?" }];

describe("bars", () => {
  it("fills slowly, slower near 90, and never passes it", () => {
    const shares = Array.from({ length: 3000 }, (_, seconds) => fakeShare(seconds, 1));
    expect(shares[0]).toBe(0);
    expect(shares.every((share, index) => index === 0 || share >= shares[index - 1]!)).toBe(true);
    expect(shares[60]! - shares[0]!).toBeGreaterThan(shares[360]! - shares[300]!);
    expect(Math.max(...shares)).toBeLessThanOrEqual(90);
  });

  it("never moves backwards in a whole run, also when the backend goes back", () => {
    let before = -1;
    for (let second = 0; second <= END; second++) {
      const { fill } = bars(until(second), at(second));
      expect(fill).toBeGreaterThanOrEqual(before);
      before = fill;
    }
    expect(before).toBe(600);
  });

  it("stands where the time says after a reload", () => {
    const { bars: shown } = bars(until(200), at(200));
    expect(shown.map((bar) => bar.state)).toEqual(["done", "now", "next", "next", "next", "next"]);
    expect(shown[0]!.share).toBe(100);
    expect(shown[1]!.share).toBe(fakeShare(178, 1));
  });

  it("stays on Cross-check during the second round of research", () => expect(bars(until(600), at(600)).step).toBe(2));
  it("doesn't mind a computer clock that is behind", () => expect(bars(until(200), at(-900)).fill).toBeGreaterThanOrEqual(100));
});

describe("ducks", () => {
  const working = (seconds: number) => Object.entries(ducks(until(seconds))).filter(([, duck]) => duck.on).map(([room]) => room);
  it("follows who works, without the event field", () => {
    expect(working(22)).toEqual(["supervisor"]);
    expect(working(30)).toEqual(["finance", "business", "legal", "goal"]);
    expect(working(204)).toEqual(["finance", "business", "goal"]);
    expect(working(400)).toEqual(["supervisor"]);
    expect(working(580)).toEqual(["supervisor"]);
    expect(working(600)).toEqual(["finance", "business", "legal", "goal"]);
    expect(working(END)).toEqual([]);
  });
  it("prefers the event field to the words", () => {
    const event: SeenEvent = { id: 1, time: run[0]!.time, stage: "researching", agent: "legal", message: "Legal is at it", event: "started", counts: {} };
    expect(ducks([event]).legal.on).toBe(true);
  });
});

describe("the log", () => {
  it("never shows a question's code", () => expect(logLines(run, []).every((line) => !/[A-Z]{2,4}-\d/.test(line.text))).toBe(true));
  it("is newest first, with the approval and Hong Kong time", () => {
    const lines = logLines(until(30), QUESTIONS);
    expect(lines.map((line) => line.text)).toEqual([
      "Business started on three questions",
      "Goal specialist started on three questions",
      "Finance started on three questions",
      "Legal started on three questions",
      "Supervisor started research round 1 of 3",
      "You approved the plan",
      "The plan is ready for you to approve",
      "The Hong Kong stock code 9698.HK couldn't be checked automatically. Confirm it before research starts.",
      "Looking up GDS Holdings Limited",
    ]);
    expect(lines.at(-1)!.time).toBe("04:22");
  });
  it("begins with who did it", () => {
    const say = (agent: ProgressEvent["agent"], message: string) => sentence({ agent, message }, QUESTIONS);
    expect(say("business", "Business and news researcher started on COM-2")).toBe("Business started on “Who are the directors and key managers?”");
    expect(say("financial", "Code added 5 reported figures that weren't found by hand")).toBe("Finance added 5 reported figures that weren't found by hand");
    expect(say("legal", "Legal and ownership researcher stopped early (TimeoutError)")).toBe("Legal stopped early");
    expect(say("supervisor", "Looking again for: tax_paid_cash, adjusted_ebitda")).toBe("Supervisor is looking again for: tax paid cash, adjusted ebitda");
    expect(say("supervisor", "LEN-1 and LEN-6 are covered")).toBe("Supervisor: two questions are covered");
    expect(say("cross_checker", "10 of 12 questions answered, 3 conflicts logged")).toBe("Cross-checker: 10 of 12 questions answered, 3 conflicts logged");
    expect(say("writer", "Writing the report from stored facts")).toBe("Writer is writing the report from stored facts");
  });
  it("shows where the backend cut a text", () => expect(sentence({ agent: "cross_checker", message: `Now cited from the original document: ${"GDS raised US$300 million of shares ".repeat(3)}from Huatai Capital In` })).toMatch(/from Huatai Capital…$/));
  it("removes only the checklist's paragraph numbers", () => expect(withoutRules("Any warning events (A3.6, A11) or VIEs (China)?")).toBe("Any warning events or VIEs (China)?"));
});

describe("events", () => {
  it("adds each event once, and none after a reconnection", () => {
    expect(addEvents(run.slice(0, 5), run)).toEqual(run);
    expect(addEvents(run, run)).toBe(run);
  });
  it("keeps events whose numbers begin again after a restart of the backend", () => {
    const later = { ...run[0]!, time: new Date(at(9000)).toISOString() };
    expect(addEvents(run, [later])).toHaveLength(run.length + 1);
  });
  it("keeps at most 400", () => expect(addEvents([], Array.from({ length: 900 }, (_, index) => ({ ...run[0]!, id: index + 1 })))).toHaveLength(400));
  it("replaces the backend's stand-in with real events", () => {
    const standIn = { ...run[0]!, id: 0 };
    expect(addEvents([], [standIn])).toEqual([standIn]);
    expect(addEvents([standIn], [run[0]!])).toEqual([run[0]!]);
    expect(addEvents([run[0]!], [standIn])).toEqual([run[0]!]);
  });
  it("forgets an older run, but not one that has just ended", () => {
    expect(newestRun(run)).toEqual(run);
    const again = { ...run[3]!, id: 99, time: new Date(at(5000)).toISOString() };
    expect(newestRun([...run, again])).toEqual([again]);
    expect(bars([again], at(5000)).fill).toBe(100);
  });
  it("has a headline for each stage", () => {
    expect(headline([])).toBe("Starting the research");
    expect(headline(until(30))).toBe("Reading the filings");
    expect(headline(until(600))).toBe("Looking for what is still missing");
    expect(headline(run)).toBe("The report is ready");
  });
});

describe("the count when a step ends", () => {
  it("passes every stage on its way to 100 and ends exactly there", () => {
    const counted = Array.from({ length: 100 }, (_, frame) => countedTo(145, 200, frame * 16));
    expect(counted[0]).toBe(145);
    expect(counted.at(-1)).toBe(200);
    expect(counted.every((fill, index) => index === 0 || (fill >= counted[index - 1]! && fill - counted[index - 1]! < 4))).toBe(true);
    expect(barsAt(counted[20]!)[1]).toMatchObject({ state: "now" });
    expect(barsAt(200)[1]).toMatchObject({ state: "done", share: 100 });
    expect(barsAt(600).every((bar) => bar.share === 100)).toBe(true);
  });
  it("is over before the report opens by itself", () => expect(countTime(600)).toBeLessThan(1_800));
});

it("a quick update promises less time", () => {
  const event = { id: 1, time: "2027-01-01T10:00:00Z", stage: "researching", agent: "supervisor", message: "Updating the report with what you added. The facts from before are kept", counts: {} } as SeenEvent;
  expect(usualTime([event])).toBe("about 3 to 5 minutes");
  expect(usualTime([{ ...event, message: "Round 1 starts" }])).toBe("10 to 20 minutes");
});
