"use client";
import { useEffect, useId, useRef, useState } from "react";
import type { PlanQuestion } from "@/api/types";
import { withoutRules } from "@/lib/progress";
import { plural } from "@/lib/words";

type Researcher = PlanQuestion["researcher"];
const RESEARCHERS: Record<Researcher, string> = { financial: "Financial", legal: "Legal", business: "Business", goal: "Goal specialist" };
const LONGEST = 600;

/** A new question needs an id that no other question has had, also not one that was just removed. */
export const newId = (questions: PlanQuestion[]) => `USER-${1 + Math.max(0, ...questions.map((question) => Number(/^USER-(\d+)$/.exec(question.id)?.[1] ?? 0)))}`;

type Props = { questions: PlanQuestion[]; open: boolean; busy: boolean; onChange: (questions: PlanQuestion[]) => Promise<unknown> };

/** The questions as a table. Every change is saved at once, and a removed question can be put back. */
export function Questions({ questions, open, busy, onChange }: Props) {
  const [editing, setEditing] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [removed, setRemoved] = useState<{ question: PlanQuestion; at: number } | null>(null);
  const undo = useRef<HTMLButtonElement>(null);
  useEffect(() => undo.current?.focus(), [removed]);

  /** The keyboard goes back to the button that opened the row. */
  const closeEdit = (id: string) => {
    setEditing(null);
    requestAnimationFrame(() => document.getElementById(`edit-${id}`)?.focus());
  };

  /** The error is shown by the screen, so here a failed change only stays open. */
  const save = (next: PlanQuestion[], after: () => void) => void onChange(next).then(after, () => {});
  const remove = (question: PlanQuestion, at: number) => save(questions.filter((other) => other.id !== question.id), () => setRemoved({ question, at }));
  const putBack = () => removed && save([...questions.slice(0, removed.at), removed.question, ...questions.slice(removed.at)], () => setRemoved(null));

  return (
    <section className="panel">
      <div className="row" style={{ marginBottom: 12 }}>
        <h2 className="grow">{plural(questions.length, "question")} to answer</h2>
        {open && (
          <button className="btn" type="button" aria-expanded={adding} onClick={() => setAdding(true)}>
            Add a question
          </button>
        )}
      </div>
      {adding && open && (
        <NewQuestion
          busy={busy}
          onCancel={() => setAdding(false)}
          onAdd={(text, researcher) => save([...questions, { id: newId(removed ? [...questions, removed.question] : questions), text, researcher, order: questions.length, critical: false, status: "open", status_reason: null }], () => setAdding(false))}
        />
      )}
      {removed && open && (
        <div className="msg" role="status" style={{ marginBottom: 12 }}>
          <p className="grow">Removed: {withoutRules(removed.question.text)}</p>
          <button ref={undo} className="btn" type="button" disabled={busy} onClick={putBack}>
            Put it back
          </button>
        </div>
      )}
      <div className="scroll">
        <table className="t">
          <thead>
            <tr>
              <th scope="col" style={{ width: open ? "46%" : "64%" }}>
                Question
              </th>
              <th scope="col" style={{ width: open ? "13%" : "16%" }}>
                Researcher
              </th>
              <th scope="col" style={{ width: open ? "17%" : "20%" }}>
                Required for{" "}
                <span style={{ whiteSpace: "nowrap" }}>
                  answer
                  <Required />
                </span>
              </th>
              {open && (
                <th scope="col" style={{ width: "24%" }}>
                  <span className="sr">Change</span>
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {questions.map((question, index) =>
              open && editing === question.id ? (
                <EditRow key={question.id} question={question} busy={busy} onCancel={() => closeEdit(question.id)} onSave={(text) => save(questions.map((other) => (other.id === question.id ? { ...other, text } : other)), () => closeEdit(question.id))} />
              ) : (
                <tr key={question.id}>
                  <th scope="row">{withoutRules(question.text)}</th>
                  <td>{RESEARCHERS[question.researcher]}</td>
                  <td>{question.critical ? <span className="tag act req">Required</span> : "Not required"}</td>
                  {open && (
                    <td>
                      <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                        <button id={`edit-${question.id}`} className="btn sq" type="button" aria-label={`Edit question ${index + 1}`} onClick={() => setEditing(question.id)}>
                          Edit
                        </button>
                        <button className="btn sq stop" type="button" aria-label={`Remove question ${index + 1}`} disabled={busy || questions.length === 1} title={questions.length === 1 ? "Keep at least one question" : undefined} onClick={() => remove(question, index)}>
                          Remove
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ),
            )}
          </tbody>
        </table>
        {questions.length === 0 && <p className="hint">No questions were drafted.</p>}
      </div>
    </section>
  );
}

const usable = (text: string) => text.trim().length >= 3;

function EditRow({ question, busy, onSave, onCancel }: { question: PlanQuestion; busy: boolean; onSave: (text: string) => void; onCancel: () => void }) {
  const [text, setText] = useState(() => withoutRules(question.text));
  const unchanged = text.trim() === withoutRules(question.text).trim();
  return (
    <tr>
      <td colSpan={4}>
        <form
          className="stack edit"
          onSubmit={(event) => {
            event.preventDefault();
            if (unchanged) onCancel();
            else if (usable(text)) onSave(text.trim());
          }}
          onKeyDown={(event) => event.key === "Escape" && onCancel()}
        >
          <textarea className="field" aria-label="Question" autoFocus maxLength={LONGEST} value={text} onChange={(event) => setText(event.target.value)} />
          <div className="row">
            <button className="btn sq main" type="submit" disabled={busy || !usable(text)}>
              Save
            </button>
            <button className="btn sq" type="button" onClick={onCancel}>
              Cancel
            </button>
          </div>
        </form>
      </td>
    </tr>
  );
}

function NewQuestion({ busy, onAdd, onCancel }: { busy: boolean; onAdd: (text: string, researcher: Researcher) => void; onCancel: () => void }) {
  const [text, setText] = useState("");
  const [researcher, setResearcher] = useState<Researcher>("financial");
  const id = useId();
  return (
    <form
      className="stack edit new"
      onSubmit={(event) => {
        event.preventDefault();
        if (usable(text)) onAdd(text.trim(), researcher);
      }}
      onKeyDown={(event) => event.key === "Escape" && onCancel()}
    >
      <label htmlFor={`${id}t`}>
        Your question
        <textarea id={`${id}t`} className="field" autoFocus maxLength={LONGEST} value={text} onChange={(event) => setText(event.target.value)} />
      </label>
      <label htmlFor={`${id}r`}>
        Researcher
        <select id={`${id}r`} className="field" value={researcher} onChange={(event) => setResearcher(event.target.value as Researcher)}>
          {Object.entries(RESEARCHERS).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <div className="row">
        <button className="btn sq main" type="submit" disabled={busy || !usable(text)}>
          Add
        </button>
        <button className="btn sq" type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

const Required = () => (
  <>
    <button className="info" type="button" aria-label="What does required mean?" aria-describedby="req-info">
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
        <circle cx="8" cy="8" r="6.7" stroke="currentColor" strokeWidth="1.4" />
        <path d="M8 7.3v3.9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        <circle cx="8" cy="4.8" r="1" fill="currentColor" />
      </svg>
    </button>
    <span className="infotip" id="req-info" role="tooltip">
      <span>
        <b>Required</b>The decision relies on this. If the agents can&apos;t find the answer, the report&apos;s confidence goes down.
      </span>
      <span>
        <b>Not required</b>Good to know. Missing it won&apos;t lower the confidence.
      </span>
      <span className="last">The agents research every question either way.</span>
    </span>
  </>
);
