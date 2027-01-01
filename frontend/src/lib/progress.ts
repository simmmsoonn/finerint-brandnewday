/** Turns the backend's progress events into what the Research screen shows. Pure functions, so they can be tested with a real run. */
import type { PlanQuestion, ProgressEvent } from "@/api/types";
import { clock } from "./words";

/** An event with its number in the stream. 0 is the backend's stand-in when it has no saved events, such as after a restart. */
export type SeenEvent = ProgressEvent & { id: number };

const KEEP = 400; // The backend keeps as many
const ENDS = ["finished", "stopped", "failed", "out_of_scope"];
export const RUNNING = ["intake", "researching", "cross_checking", "calculating", "deciding", "writing", "verifying"];

/** Adds new events in order. After a reconnection the backend sends old ones again, and after its restart the numbers begin at 1 again, so the time counts too. */
export function addEvents(seen: SeenEvent[], incoming: SeenEvent[]): SeenEvent[] {
  const known = new Set(seen.map((event) => `${event.id} ${event.time}`));
  const fresh = incoming.filter((event) => event.id > 0 && !known.has(`${event.id} ${event.time}`) && known.add(`${event.id} ${event.time}`));
  if (fresh.length) return [...seen.filter((event) => event.id > 0), ...fresh].slice(-KEEP);
  const standIn = incoming.find((event) => event.id === 0);
  return standIn && !seen.length ? [standIn] : seen;
}

/** Only the newest run: what came after the last run that ended. A run that has just ended is still the newest. */
export function newestRun(events: SeenEvent[]): SeenEvent[] {
  const before = events.slice(0, -1).findLastIndex((event) => ENDS.includes(event.stage));
  return events.slice(before + 1);
}

// ------------------------------------------------------------------ the six bars
export const STEPS = ["Plan", "Research", "Cross-check", "Calculate", "Decide", "Write and verify"] as const;
const STEP_OF: Partial<Record<ProgressEvent["stage"], number>> = { intake: 0, awaiting_approval: 0, researching: 1, cross_checking: 2, calculating: 3, deciding: 4, writing: 5, verifying: 5, finished: 6 };

/** Seconds that set the speed of each bar, from real runs. A step that takes twice as long as its number stands at 77% when it ends. Cross-check is slow, because rounds 2 and 3 of the research run inside it. */
const PACE = [10, 160, 300, 3, 30, 90];

/** The backend can't say how far a step is, so the bar only shows that time passes: quick at first, slower and slower, never past 90. */
export const fakeShare = (seconds: number, step: number) => Math.floor(90 * (1 - Math.exp(-Math.max(0, seconds) / PACE[step]!)));

export type Bar = { name: string; state: "done" | "now" | "next"; share: number };

/** The step that runs is the furthest one reached, so nothing moves backwards when the backend goes back for another round. */
export function bars(run: SeenEvent[], now: number): { bars: Bar[]; step: number; fill: number } {
  const step = run.reduce((furthest, event) => Math.max(furthest, STEP_OF[event.stage] ?? 0), 0);
  const began = run.find((event) => STEP_OF[event.stage] === step)?.time;
  const share = began && step < STEPS.length ? fakeShare((Math.max(now, Date.parse(run.at(-1)!.time)) - Date.parse(began)) / 1000, step) : 0;
  return {
    step,
    fill: Math.min(step * 100 + share, 600),
    bars: barsAt(step * 100 + share),
  };
}

/** The six bars for a place between 0 and 600. */
export function barsAt(fill: number): Bar[] {
  const step = Math.floor(fill / 100);
  return STEPS.map((name, index) => ({ name, state: index < step ? "done" : index === step ? "now" : "next", share: index < step ? 100 : index === step ? Math.floor(fill - step * 100) : 0 }));
}

/** When a step ends, its number counts up to 100 instead of jumping. Milliseconds for the way: short, and never so long that the report opens first. */
export const countTime = (way: number) => Math.min(1_300, 350 + way * 7);
/** Where the count is after some of that time. It starts fast and slows a little at the end. */
export const countedTo = (from: number, to: number, passed: number) => (passed >= countTime(to - from) ? to : from + (to - from) * (1 - (1 - Math.max(0, passed) / countTime(to - from)) ** 1.6));

/** A quick update of a finished report does no research, so it is over much sooner. */
export const usualTime = (run: SeenEvent[]) => (run.some((event) => event.message.startsWith("Updating the report with what you added")) ? "about 3 to 5 minutes" : "10 to 20 minutes");

// ------------------------------------------------------------------ the ducks
export type Room = "supervisor" | "finance" | "business" | "legal" | "goal";
export type Duck = { on: boolean; word: "Working" | "Finished" | "Waiting" | "Resting" };
const ROOM_OF: Partial<Record<ProgressEvent["agent"], Exclude<Room, "supervisor">>> = { financial: "finance", business: "business", legal: "legal", goal: "goal" };

/** Older events have no "event" field, so then the words tell. */
function change(event: SeenEvent): "started" | "finished" | null {
  if (event.event) return event.event;
  if (/ started on\b/.test(event.message)) return "started";
  return / (finished|stopped early)\b/.test(event.message) ? "finished" : null;
}

export function ducks(run: SeenEvent[]): Record<Room, Duck> {
  const rooms: Record<Room, Duck> = { supervisor: { on: false, word: "Resting" }, finance: { on: false, word: "Waiting" }, business: { on: false, word: "Waiting" }, legal: { on: false, word: "Waiting" }, goal: { on: false, word: "Waiting" } };
  for (const event of run) {
    const room = ROOM_OF[event.agent];
    const what = room && change(event);
    if (room && what) rooms[room] = what === "started" ? { on: true, word: "Working" } : { on: false, word: "Finished" };
  }
  const stage = run.at(-1)?.stage;
  if (stage && stage !== "researching") {
    for (const room of ["finance", "business", "legal", "goal"] as const) if (rooms[room].on) rooms[room] = { on: false, word: "Finished" };
  }
  const ended = stage !== undefined && ENDS.includes(stage);
  const handedOut = rooms.finance.on || rooms.business.on || rooms.legal.on || rooms.goal.on;
  if (!ended && !handedOut) rooms.supervisor = { on: true, word: "Working" };
  else rooms.supervisor.word = ended ? "Finished" : "Waiting";
  return rooms;
}

// ------------------------------------------------------------------ words
const HEADLINES: Partial<Record<ProgressEvent["stage"], string>> = {
  researching: "Reading the filings",
  cross_checking: "Comparing the sources",
  calculating: "Calculating the ratios",
  deciding: "Weighing the findings",
  writing: "Writing the report",
  verifying: "Checking every sentence",
  finished: "The report is ready",
};

export function headline(run: SeenEvent[]): string {
  const last = run.at(-1);
  if (last?.stage === "researching" && run.filter((event) => event.agent === "supervisor" && ROUND.test(event.message)).length > 1) return "Looking for what is still missing";
  return (last && HEADLINES[last.stage]) ?? "Starting the research";
}

const ROUND = /^Research round \d+ of \d+$/;
const QUESTION = /\b(?:COM|LEN|EQ|STA|USER)-\d+\b/g;
const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
const short = (text: string, most: number) => (text.length <= most ? text : `${text.slice(0, most).replace(/\s+\S*$/, "")}…`);

/** The checklist's own paragraph numbers, such as "(A3.6, A11)", mean nothing to the reader. */
export const withoutRules = (text: string) => text.replace(/\s*\(A\d+(?:\.\d+)*(?:,\s*A\d+(?:\.\d+)*)*\)/g, "");

/** Never shows a question's code: one question is quoted, several are counted. */
function inWords(text: string, questions: Pick<PlanQuestion, "id" | "text">[]): string {
  const quoted = (id: string) => {
    const found = questions.find((question) => question.id === id);
    return found ? `“${short(withoutRules(found.text), 80)}”` : "one question";
  };
  return withoutRules(text)
    .replace(/\b(?:COM|LEN|EQ|STA|USER)-\d+(?:(?:,? and |, ?)(?:COM|LEN|EQ|STA|USER)-\d+)+/g, (list) => {
      const count = list.match(QUESTION)!.length;
      return `${NUMBERS[count] ?? count} questions`;
    })
    .replace(QUESTION, quoted)
    .replace(/(\w)_(?=\w)/g, "$1 ");
}

const NAMES: Record<ProgressEvent["agent"], string> = {
  intake: "", system: "", supervisor: "Supervisor", financial: "Finance", business: "Business", legal: "Legal", goal: "Goal specialist",
  cross_checker: "Cross-checker", calculator: "Calculator", decision: "Decision maker", writer: "Writer", citation_checker: "Citation checker",
};
const DOTS: Partial<Record<ProgressEvent["agent"], string>> = { financial: "d-finance", business: "d-business", legal: "d-legal", goal: "d-goal" };
const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);

/** One event as a plain sentence that begins with who did it. */
export function sentence(event: Pick<SeenEvent, "agent" | "message">, questions: Pick<PlanQuestion, "id" | "text">[] = []): string {
  const name = NAMES[event.agent];
  const message = event.message.trim();
  if (!name) return short(inWords(message, questions), 220);
  if (ROUND.test(message)) return `${name} started ${lower(message)}`;
  const whole = event.agent === "cross_checker" && message.length > 100 && !/[.!?…)”"']$/.test(message) ? message.replace(/\s+\S*$/, "…") : message; // The backend cuts long quotes in the middle of a word
  const told = short(inWords(whole, questions), 220);
  if (ROOM_OF[event.agent]) {
    const did = / (started on|finished|stopped early)\b(.*)$/.exec(told);
    if (did) return `${name} ${did[1]}${did[1] === "stopped early" ? did[2]!.replace(/^ \(\w+\)$/, "") : did[1] === "started on" ? did[2]!.trim() ? did[2] : " its questions" : ""}`;
    return /^Code (added|read)\b/.test(told) ? told.replace(/^Code/, name) : `${name}: ${lower(told)}`;
  }
  if (/^\w+ing\b/.test(told)) return `${name} is ${lower(told)}`;
  const known: [RegExp, string][] = [
    [/^Not counted as an event: /, "didn't count this as an event: "],
    [/^Now cited from the original document: /, "found the original document for: "],
    [/^Left out, because its source doesn't show it: /, "left this out, because its source doesn't show it: "],
  ];
  const match = known.find(([start]) => start.test(told));
  return match ? `${name} ${told.replace(match[0], match[1])}` : `${name}: ${told}`;
}

export type LogLine = { key: string; dot: string; text: string; time: string };

/** The Agent Log, newest first. The approval has no event of its own, but research can't start without it. */
export function logLines(run: SeenEvent[], questions: Pick<PlanQuestion, "id" | "text">[]): LogLine[] {
  const lines: LogLine[] = [];
  run.forEach((event, index) => {
    if (event.id === 0) return;
    if (event.stage === "researching" && run[index - 1]?.stage === "awaiting_approval") lines.push({ key: `you ${event.time}`, dot: "d-you", text: "You approved the plan", time: clock(event.time) });
    lines.push({ key: `${event.id} ${event.time}`, dot: DOTS[event.agent] ?? "d-supervisor", text: sentence(event, questions), time: clock(event.time) });
  });
  return lines.reverse();
}
