"use client";
import { useEffect, useRef } from "react";
import type { ChatMessage } from "@/api/types";
import { PixelGlass } from "@/components/icons";
import { Answer } from "./Answer";

const Mine = ({ text }: { text: string }) => (
  <div className="line mine">
    <div className="me">
      <span className="sr">You asked: </span>
      <p>{text}</p>
    </div>
  </div>
);

/** The conversation. `waiting` is the question that has no answer yet. */
export function Messages({ caseId, messages, waiting }: { caseId: string; messages: ChatMessage[]; waiting?: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [messages.length, waiting]);
  return (
    <div className="msgs" role="log" aria-label="Conversation" ref={box} tabIndex={0}>
      {messages.map((message) =>
        message.role === "user" ? (
          <Mine key={message.id} text={message.text} />
        ) : (
          <div className="line" key={message.id}>
            <div className="agent">
              <Answer caseId={caseId} message={message} />
            </div>
          </div>
        ),
      )}
      {waiting && (
        <>
          <Mine text={waiting} />
          <div className="line">
            <div className="agent finding" role="status">
              <PixelGlass />
              <span className="think">Thinking</span>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
