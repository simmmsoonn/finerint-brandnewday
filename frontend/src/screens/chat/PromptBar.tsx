"use client";
import { useEffect } from "react";
import type { Prompt } from "./usePrompt";

const MOST = 2000; // The backend's limit for one question

/** The microphone. It becomes the orange send button when there is something to send. */
export const SendOrTalk = ({ prompt }: { prompt: Prompt }) =>
  prompt.canSend ? (
    <button className="round go" type="submit" aria-label="Send" disabled={prompt.busy}>
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M10 16V4.500M4.800 9.500L10 4.300l5.200 5.200" />
      </svg>
    </button>
  ) : (
    <button className={prompt.listening ? "round on" : "round"} type="button" aria-label={prompt.listening ? "Stop listening" : "Speak your question"} onClick={prompt.talk}>
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.700" strokeLinecap="round" aria-hidden>
        <rect x="7" y="2" width="6" height="10" rx="3" />
        <path d="M3.800 9.500a6.200 6.200 0 0 0 12.400 0M10 15.700V18" />
      </svg>
    </button>
  );

export const QuestionBox = ({ prompt, rows, placeholder }: { prompt: Prompt; rows: number; placeholder: string }) => (
  <textarea ref={prompt.box} aria-label="Your question" rows={rows} maxLength={MOST} placeholder={placeholder} value={prompt.draft} onChange={(event) => prompt.type(event.target.value)} onKeyDown={prompt.keys} />
);

/** The question box at the bottom of a conversation. */
export function PromptBar({ prompt, focus }: { prompt: Prompt; focus: boolean }) {
  const { box } = prompt;
  useEffect(() => {
    if (focus) box.current?.focus();
  }, [box, focus]);
  return (
    <form className="promptbar" onSubmit={prompt.submit}>
      <QuestionBox prompt={prompt} rows={1} placeholder={prompt.listening ? "Listening…" : "Ask about this report"} />
      <span className="sr" role="status">
        {prompt.listening && "Listening…"}
      </span>
      <SendOrTalk prompt={prompt} />
    </form>
  );
}
