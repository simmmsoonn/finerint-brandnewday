"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ApiError, messageOf } from "@/api/client";
import { keys, useSaveDocument } from "@/api/hooks";
import type { Sheet } from "@/api/types";

const PAUSE = 1_200; // After the last change
const RETRY = [3_000, 6_000, 12_000, 30_000];

export type SaveState = { step: "saved" | "saving" | "retrying" | "refused" | "outdated"; words?: string };

/** Saves the person's copy shortly after each change, tries again if that fails, and never lets two saves overtake each other. */
export function useAutosave(id: string, reportId: string | undefined, read: () => Sheet[]) {
  const client = useQueryClient();
  const { mutateAsync: put } = useSaveDocument(id);
  const [state, setState] = useState<SaveState>({ step: "saved" });
  const book = useRef({ changes: 0, saved: 0, fails: 0, outdated: false, timer: undefined as ReturnType<typeof setTimeout> | undefined, running: null as Promise<boolean> | null });

  const later = (wait: number) => {
    clearTimeout(book.current.timer);
    book.current.timer = setTimeout(() => void flush(), wait);
  };

  async function saveOnce(): Promise<boolean> {
    const now = book.current;
    const upTo = now.changes;
    setState((old) => (old.step === "retrying" ? old : { step: "saving" }));
    try {
      const saved = await put({ report_id: reportId!, sheets: read() });
      now.saved = upTo;
      now.fails = 0;
      client.setQueryData(keys.document(id), saved);
      void client.invalidateQueries({ queryKey: keys.report(id) });
      setState({ step: now.changes === upTo ? "saved" : "saving" });
      return true;
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      if (status === 409) {
        now.outdated = true;
        setState({ step: "outdated", words: messageOf(error) });
      } else if (status >= 400 && status < 500 && status !== 401 && status !== 429) {
        setState({ step: "refused", words: messageOf(error) }); // The same text would be refused again. The next change tries again
      } else {
        setState({ step: "retrying", words: status === 401 ? "You're signed out. Sign in again in another tab, and we'll save your changes." : undefined });
        later(RETRY[Math.min(now.fails++, RETRY.length - 1)]!);
      }
      return false;
    } finally {
      now.running = null;
    }
  }

  /** Saves everything that isn't saved yet. False if it couldn't. */
  async function flush(): Promise<boolean> {
    const now = book.current;
    clearTimeout(now.timer);
    while (now.saved !== now.changes) {
      if (now.outdated) return false;
      now.running ??= saveOnce();
      if (!(await now.running)) return false;
    }
    return true;
  }

  const unsaved = () => book.current.saved !== book.current.changes && !book.current.outdated;
  const latest = useRef({ flush, unsaved });
  useLayoutEffect(() => {
    latest.current = { flush, unsaved };
  });

  // Leaving: inside the app the save goes on by itself. Closing the tab asks first
  useEffect(() => {
    const hide = () => document.visibilityState === "hidden" && void latest.current.flush();
    const close = (event: BeforeUnloadEvent) => {
      if (!latest.current.unsaved()) return;
      event.preventDefault();
      void latest.current.flush();
    };
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("beforeunload", close);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("beforeunload", close);
      void latest.current.flush();
    };
  }, []);

  return {
    state,
    flush,
    outdated: () => book.current.outdated,
    changed: () => {
      if (book.current.outdated) return;
      book.current.changes++;
      setState((old) => (old.step === "retrying" ? old : { step: "saving" }));
      if (state.step !== "retrying") later(PAUSE);
    },
    /** Waits for a save that is on its way, then runs the action. If it works, unsaved changes are forgotten. */
    replace: async (action: () => Promise<unknown>) => {
      const now = book.current;
      clearTimeout(now.timer);
      await now.running;
      try {
        await action();
        clearTimeout(now.timer);
        now.saved = now.changes;
        now.fails = 0;
        setState({ step: "saved" });
      } catch (error) {
        if (now.saved !== now.changes) later(PAUSE);
        throw error;
      }
    },
  };
}
