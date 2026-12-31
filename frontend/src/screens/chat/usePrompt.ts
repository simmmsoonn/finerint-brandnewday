"use client";
import { useEffect, useRef, useState, type KeyboardEvent, type SubmitEvent } from "react";
import { speech, UNSUPPORTED } from "@/lib/speech";

/** The question box: typing, speaking and sending. The first screen and the conversation share it. */
export function usePrompt({ draft, setDraft, busy, onSend }: { draft: string; setDraft: (text: string) => void; busy: boolean; onSend: (text: string) => void }) {
  const box = useRef<HTMLTextAreaElement>(null);
  const [listening, setListening] = useState(false);
  const [note, setNote] = useState("");
  const turn = useRef(0); // Words from an earlier turn of listening are ignored

  const stop = () => {
    turn.current++;
    setListening(false);
    speech.stop();
  };
  useEffect(() => () => (turn.current++, speech.stop()), []);

  // Browsers without field-sizing need help to make the box grow with its text
  useEffect(() => {
    if (!box.current || CSS.supports("field-sizing", "content")) return;
    box.current.style.height = "auto";
    box.current.style.height = `${box.current.scrollHeight}px`;
  }, [draft]);

  const send = () => {
    const text = draft.trim();
    if (!text || busy) return;
    stop();
    setNote("");
    onSend(text);
    box.current?.focus();
  };
  return {
    box,
    draft,
    busy,
    listening,
    note,
    canSend: Boolean(draft.trim()) && !listening,
    type: (text: string) => {
      if (listening) stop();
      setNote("");
      setDraft(text);
    },
    keys: (event: KeyboardEvent) => {
      // While someone picks Chinese characters, Enter belongs to the keyboard
      if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
      event.preventDefault();
      send();
    },
    submit: (event: SubmitEvent) => {
      event.preventDefault();
      send();
    },
    talk: () => {
      if (listening) return speech.stop(); // The last words may still arrive
      setNote("");
      if (!speech.supported()) return setNote(UNSUPPORTED);
      const mine = ++turn.current;
      const live = () => mine === turn.current;
      setListening(true);
      speech.start({
        onText: (text) => live() && setDraft(text),
        onError: (message) => live() && setNote(message),
        onEnd: () => {
          if (!live()) return;
          setListening(false);
          box.current?.focus();
        },
      });
    },
  };
}
export type Prompt = ReturnType<typeof usePrompt>;
