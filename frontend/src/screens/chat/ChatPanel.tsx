"use client";
import { useMutationState, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { messageOf } from "@/api/client";
import { askKey, keys, useAsk, useChat, useClearChat } from "@/api/hooks";
import type { Case, ChatMessage } from "@/api/types";
import { Confirm } from "@/components/Confirm";
import { ErrorNote } from "@/components/Page";
import { shortName } from "@/lib/words";
import "@/styles/chat.css";
import { Landing } from "./Landing";
import { Messages } from "./Messages";
import { PromptBar } from "./PromptBar";
import { usePrompt } from "./usePrompt";

/** The chat about one report. An answer keeps coming if the person looks at another tab meanwhile. */
export function ChatPanel({ current }: { current: Case }) {
  const { id } = current;
  const client = useQueryClient();
  const history = useChat(id);
  const ask = useAsk(id);
  const clear = useClearChat(id);
  const last = useMutationState({ filters: { mutationKey: askKey(id), exact: true }, select: ({ state }) => ({ text: state.variables as string, status: state.status, error: state.error }) }).at(-1);
  const waiting = last?.status === "pending" ? last.text : undefined;

  const draftKey = ["chat-draft", id];
  const [draft, setText] = useState(() => client.getQueryData<string>(draftKey) ?? "");
  const setDraft = (text: string) => {
    client.setQueryData(draftKey, text);
    setText(text);
  };
  const send = (text: string) => {
    setDraft("");
    ask.mutateAsync(text).then(
      ({ question, answer }) => client.setQueryData<ChatMessage[]>(keys.chat(id), (old = []) => [...old.filter((item) => item.id !== question.id && item.id !== answer.id), question, answer]),
      () => {
        if (!client.getQueryData(draftKey)) setDraft(text); // Unless the next question was already being written
        void client.invalidateQueries({ queryKey: keys.chat(id) });
      },
    );
  };
  const prompt = usePrompt({ draft, setDraft, busy: Boolean(waiting), onSend: send });
  const [startedEmpty, setStartedEmpty] = useState(false);

  if (!history.data)
    return (
      <section className="chat">
        {history.isError ? (
          <div className="stack">
            <ErrorNote error={history.error} />
            <div>
              <button className="btn" type="button" onClick={() => history.refetch()}>
                Try again
              </button>
            </div>
          </div>
        ) : (
          <p className="hint" role="status">
            Loading…
          </p>
        )}
      </section>
    );

  const landing = !history.data.length && !waiting;
  if (landing && !startedEmpty) setStartedEmpty(true); // So the box keeps the focus when the conversation begins

  const problems = (
    <>
      {prompt.note && (
        <p className="note" role="alert">
          {prompt.note}
        </p>
      )}
      {last?.status === "error" && (
        <div className="note failed" role="alert">
          <span>{messageOf(last.error)}</span>
          <button className="linkish" type="button" onClick={() => send(draft.trim() || last.text)}>
            Try again
          </button>
        </div>
      )}
      <ErrorNote error={clear.error} />
    </>
  );
  return (
    <section className="chat">
      {landing ? (
        <Landing company={shortName(current.company.legal_name)} prompt={prompt}>
          {problems}
        </Landing>
      ) : (
        <>
          <Messages caseId={id} messages={history.data} waiting={waiting} />
          <div className="ask">
            {problems}
            <PromptBar prompt={prompt} focus={startedEmpty} />
            <div className="hint">
              Answers come only from this case&apos;s sources. The chat can&apos;t change the verdict.{" "}
              <Confirm className="linkish quiet" label="Clear chat" title="Clear this chat?" words="This deletes every question and answer about this report. The report doesn't change." action="Clear chat" disabled={Boolean(waiting) || clear.isPending} onConfirm={() => clear.mutate()} />
            </div>
          </div>
        </>
      )}
    </section>
  );
}
