"use client";
/** Live progress of one case, over server-sent events. */
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { addEvents, RUNNING, type SeenEvent } from "@/lib/progress";
import { API } from "./client";
import { keys } from "./hooks";
import type { ProgressEvent } from "./types";

const WAITS = [1_000, 3_000, 10_000];

export type Live = {
  events: SeenEvent[];
  /** The connection was lost and is being made again. */
  lost: boolean;
  /** The backend answers, but nothing runs for this case. */
  idle: boolean;
  /** Connects again at once, for after a run was started. */
  restart: () => void;
};

/**
 * Follows a case. "follow" is on while its stage is a running one. Off, it reads the saved events once.
 * The hook reconnects by itself: a new connection brings every saved event again, so nothing is missed after a restart of the backend.
 */
export function useProgress(caseId: string, follow: boolean, enabled = true): Live {
  const client = useQueryClient();
  const [events, setEvents] = useState<SeenEvent[]>([]);
  const [lost, setLost] = useState(false);
  const [idle, setIdle] = useState(false);
  const [turn, setTurn] = useState(0);

  useEffect(() => {
    if (!enabled) return;
    let source: EventSource | null = null;
    let waiting: ReturnType<typeof setTimeout> | undefined;
    let flushing: ReturnType<typeof setTimeout> | undefined;
    let arrived: SeenEvent[] = [];
    let newest = "";
    let tries = 0;
    let quiet = 0;
    const refresh = () => void client.invalidateQueries({ queryKey: keys.case(caseId) });

    /** Events that arrive together are shown together. */
    const flush = () => {
      const batch = arrived;
      arrived = [];
      setEvents((seen) => addEvents(seen, batch));
      const last = batch.at(-1);
      if (last && last.id > 0 && !RUNNING.includes(last.stage)) refresh(); // The new stage of the case then ends or keeps this connection
    };

    const connect = () => {
      let opened = false;
      let news = false;
      source = new EventSource(`${API}/api/cases/${encodeURIComponent(caseId)}/progress`, { withCredentials: true });
      source.onopen = () => {
        opened = true;
        setLost(false);
      };
      source.addEventListener("progress", (message: MessageEvent<string>) => {
        const event = { ...(JSON.parse(message.data) as ProgressEvent), id: Number(message.lastEventId) || 0 };
        const mark = `${event.time} ${String(event.id).padStart(9, "0")}`;
        if (event.id > 0 && mark > newest) {
          newest = mark;
          news = true;
          quiet = 0;
          tries = 0;
          setIdle(false);
        }
        arrived.push(event);
        clearTimeout(flushing);
        flushing = setTimeout(flush, 60);
      });
      source.onerror = () => {
        source?.close();
        if (!follow) return;
        quiet = opened && !news ? quiet + 1 : 0;
        if (quiet >= 2) setIdle(true); // The backend closes the connection when nothing runs
        setLost(!opened);
        refresh();
        waiting = setTimeout(connect, WAITS[Math.min(tries++, WAITS.length - 1)]);
      };
    };
    connect();
    return () => {
      source?.close();
      clearTimeout(waiting);
      clearTimeout(flushing);
      if (arrived.length) flush();
      setLost(false);
      setIdle(false);
    };
  }, [caseId, client, enabled, follow, turn]);

  const restart = useCallback(() => setTurn((count) => count + 1), []);
  return { events, lost, idle, restart };
}
