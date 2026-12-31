import { afterEach, expect, test, vi } from "vitest";
import { browserSpeech, speechProblem } from "./speech";

class Fake {
  static last: Fake;
  onresult: ((event: unknown) => void) | null = null;
  onerror: ((event: unknown) => void) | null = null;
  onend: (() => void) | null = null;
  start = vi.fn();
  stop = vi.fn(() => this.onend?.());
  constructor() {
    Fake.last = this;
  }
}
afterEach(() => vi.unstubAllGlobals());
const events = () => ({ onText: vi.fn(), onEnd: vi.fn(), onError: vi.fn() });

test("gives all the words so far, then the end", () => {
  vi.stubGlobal("window", { webkitSpeechRecognition: Fake });
  const input = browserSpeech(), heard = events();
  expect(input.supported()).toBe(true);
  input.start(heard);
  Fake.last.onresult?.({ results: [[{ transcript: "why is it" }], [{ transcript: " not lend" }]] });
  expect(heard.onText).toHaveBeenLastCalledWith("why is it not lend");
  input.stop();
  expect(heard.onEnd).toHaveBeenCalledOnce();
});

test("says plainly why it can't listen, and stays quiet when the person stopped it", () => {
  vi.stubGlobal("window", { SpeechRecognition: Fake });
  const input = browserSpeech(), heard = events();
  input.start(heard);
  Fake.last.onerror?.({ error: "aborted" });
  expect(heard.onError).not.toHaveBeenCalled();
  Fake.last.onerror?.({ error: "not-allowed" });
  expect(heard.onError).toHaveBeenCalledWith(speechProblem("not-allowed"));
});

test("isn't supported without the browser's feature", () => {
  vi.stubGlobal("window", {});
  expect(browserSpeech().supported()).toBe(false);
});
