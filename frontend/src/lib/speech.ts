/** Speech to text, behind one small interface. To use another service, such as Wispr Flow, write a new SpeechInput and change `speech` at the end. */
export type SpeechEvents = {
  /** All the words so far. Called many times while the person is speaking. */
  onText: (text: string) => void;
  /** Listening has stopped, for any reason. Always the last call. */
  onEnd: () => void;
  onError: (message: string) => void;
};

export interface SpeechInput {
  supported: () => boolean;
  start: (events: SpeechEvents) => void;
  /** Stops listening. Words that were heard already may still arrive before onEnd. */
  stop: () => void;
}

/** The part of the browser's SpeechRecognition that is used here. TypeScript doesn't describe it yet. */
type Recognition = {
  lang: string;
  interimResults: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};
type RecognitionMaker = new () => Recognition;

const recognition = (): RecognitionMaker | undefined => {
  if (typeof window === "undefined") return undefined;
  const page = window as unknown as { SpeechRecognition?: RecognitionMaker; webkitSpeechRecognition?: RecognitionMaker };
  return page.SpeechRecognition ?? page.webkitSpeechRecognition;
};

const PROBLEMS: Record<string, string> = {
  "not-allowed": "The microphone is blocked. Allow it in your browser's settings, or type your question.",
  "service-not-allowed": "The microphone is blocked. Allow it in your browser's settings, or type your question.",
  "audio-capture": "We couldn't find a microphone. Type your question instead.",
  "no-speech": "We didn't hear anything. Press the microphone to try again.",
  aborted: "",
};
export const speechProblem = (code: string) => PROBLEMS[code] ?? "Speech isn't working right now. Type your question instead.";
export const UNSUPPORTED = "This browser can't turn speech into text. Type your question instead.";

/** The browser's own speech recognition. Privacy: Chrome sends the audio to Google to turn it into text. Safari may send it to Apple. */
export function browserSpeech(): SpeechInput {
  let active: Recognition | null = null;
  return {
    supported: () => recognition() !== undefined,
    start(events) {
      const Maker = recognition();
      if (!Maker) return;
      if (active) {
        active.onresult = active.onerror = active.onend = null;
        active.stop();
      }
      const listener = new Maker();
      active = listener;
      listener.lang = navigator.language || "en-GB";
      listener.interimResults = true;
      listener.onresult = ({ results }) => events.onText(Array.from(results, (result) => result[0]?.transcript ?? "").join("").trim());
      listener.onerror = ({ error }) => {
        const message = speechProblem(error);
        if (message) events.onError(message);
      };
      listener.onend = () => {
        if (active === listener) active = null;
        events.onEnd();
      };
      try {
        listener.start();
      } catch {
        active = null;
        events.onError(speechProblem(""));
        events.onEnd();
      }
    },
    stop: () => active?.stop(),
  };
}

/** The one place that chooses the service. */
export const speech: SpeechInput = browserSpeech();
