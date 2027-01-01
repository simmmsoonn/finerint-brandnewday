"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { api, ApiError, messageOf, upload as sendFile } from "@/api/client";
import { keys } from "@/api/hooks";
import type { Case, NewCase, UploadedDocument } from "@/api/types";
import { uploadForm } from "@/lib/files";
import { documentType } from "@/lib/words";

/** One of the person's files. "documentId" is set once the case has it, also if the form has changed since. */
export type Picked = { key: string; file: File; type: string; publishedOn: string; state: "new" | "sending" | "saved" | "failed"; share?: number; problem?: string; documentId?: string };

const ignoreMissing = (error: unknown) => {
  if (!(error instanceof ApiError && error.status === 404)) throw error;
};

/** The person's files, and how they get to a case. "button" is the button that tries again. */
export function useFiles(button: string) {
  const [files, setFiles] = useState<Picked[]>([]);
  const [step, setStep] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const change = (key: string, changes: Partial<Picked>) => setFiles((old) => old.map((item) => (item.key === key ? { ...item, ...changes } : item)));

  /** Uploads them one by one. True if the case has them all and they could be read. */
  const upload = async (id: string, queue: Picked[]): Promise<boolean> => {
    const left = queue.filter((item) => item.state !== "saved");
    let failed = 0;
    for (const [index, item] of left.entries()) {
      setStep(left.length > 1 ? `Uploading ${index + 1} of ${left.length} files…` : "Uploading the file…");
      change(item.key, { state: "sending", share: 0, problem: undefined });
      try {
        if (item.documentId) await api(`/api/cases/${id}/documents/${item.documentId}`, { method: "DELETE" }).catch(ignoreMissing);
        change(item.key, { documentId: undefined });
        const document = await sendFile<UploadedDocument>(`/api/cases/${id}/documents`, uploadForm(item.file, item.type, item.publishedOn), (share) => change(item.key, { share }));
        const unread = document.readable === false;
        const other = !unread && document.looks_like ? documentType(document.looks_like).toLowerCase() : null;
        if (unread || other) failed += 1;
        change(item.key, { state: "saved", documentId: document.id, problem: unread ? `Saved, but we couldn't read it: ${(document.problem ?? "no text was found").replace(/ \(\w+\)$/, "").replace(/\.$/, "")}. Remove it, or press “${button}” again to go on with it as it is.` : other ? `You chose “${documentType(item.type)}”, but its first pages look like “${other}”. Change the type, or press “${button}” again to keep it.` : undefined });
      } catch (problem) {
        failed += 1;
        change(item.key, { state: "failed", problem: `Not uploaded. ${messageOf(problem)}` });
      }
    }
    if (failed) setError(new Error(`${failed === 1 ? "One file needs" : `${failed} files need`} your attention. Fix or remove ${failed === 1 ? "it" : "them"}, then press “${button}” again.`));
    return !failed;
  };

  /** For a case that exists already. */
  const send = async (id: string): Promise<boolean> => {
    setError(null);
    try {
      return await upload(id, files);
    } finally {
      setStep(null);
    }
  };
  /** A finished case keeps every file it has, so one that is uploaded already only leaves the list. */
  const remove = (item: Picked) => setFiles((old) => old.filter((one) => one.key !== item.key));
  return { files, setFiles, step, setStep, error, setError, change, upload, send, remove };
}

/**
 * Makes the case, uploads its files one by one, then asks for the plan. If a step fails, the next try goes on from there.
 * There is never a second case: if the details changed after a failed try, the unfinished case is replaced.
 */
export function useMakePlan() {
  const client = useQueryClient();
  const { files, setFiles, step, setStep, error, setError, change, upload } = useFiles("Make a plan");
  const saved = useRef<{ id: string; body: string } | null>(null);
  const running = useRef(false);

  const remove = async (item: Picked) => {
    if (running.current) return;
    setError(null);
    try {
      if (saved.current && item.documentId) await api(`/api/cases/${saved.current.id}/documents/${item.documentId}`, { method: "DELETE" }).catch(ignoreMissing);
      setFiles((old) => old.filter((one) => one.key !== item.key));
    } catch (problem) {
      change(item.key, { problem: messageOf(problem) });
    }
  };

  /** The files' types must be settled before. Gives back the case's ID if the plan is being made. */
  const make = async (body: NewCase, wanted: Picked[]): Promise<string | null> => {
    if (running.current) return null;
    running.current = true;
    setError(null);
    try {
      setStep("Saving the case…");
      const text = JSON.stringify(body);
      let queue = wanted;
      if (saved.current && saved.current.body !== text) {
        await api(`/api/cases/${saved.current.id}`, { method: "DELETE" }).catch(ignoreMissing);
        saved.current = null;
        const fresh = { state: "new", documentId: undefined, problem: undefined } as const;
        queue = queue.map((item) => ({ ...item, ...fresh }));
        setFiles((old) => old.map((item) => ({ ...item, ...fresh })));
      }
      saved.current ??= { id: (await api<Case>("/api/cases", { method: "POST", body })).id, body: text };
      const { id } = saved.current;
      if (!(await upload(id, queue))) return null;
      setStep("Starting…");
      try {
        client.setQueryData(keys.case(id), { ...(await api<Case>(`/api/cases/${id}/runs`, { method: "POST" })), started: true });
      } catch (problem) {
        if (!(problem instanceof ApiError && problem.code === "already_running")) throw problem;
      }
      return id;
    } catch (problem) {
      setError(problem);
      return null;
    } finally {
      void client.invalidateQueries({ queryKey: keys.cases });
      running.current = false;
      setStep(null);
    }
  };
  return { files, setFiles, remove, make, step, error, kept: saved };
}
