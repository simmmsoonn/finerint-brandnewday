"use client";
import type { ReactNode } from "react";
import { Duck } from "./Duck";
import { QuestionBox, SendOrTalk } from "./PromptBar";
import type { Prompt } from "./usePrompt";

/** The chat before its first question. */
export const Landing = ({ company, prompt, children }: { company: string; prompt: Prompt; children: ReactNode }) => (
  <div className="land">
    <h1>Ask me about {company}</h1>
    <form className="cbox" onSubmit={prompt.submit}>
      <Duck />
      <QuestionBox prompt={prompt} rows={2} placeholder={prompt.listening ? "" : "Ask about this report"} />
      <div className="cbar">
        <span className="heard" role="status">
          {prompt.listening && "Listening…"}
        </span>
        <SendOrTalk prompt={prompt} />
      </div>
    </form>
    {children}
  </div>
);
