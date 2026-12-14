"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { TERMINAL, type CheckView, type SnagEvent } from "./types";

// Events after which the projected state is worth fetching again.
const REFRESH_ON = new Set([
  "status", "prepared", "finding", "agent_finished", "agent_skipped", "question", "answer",
  "test_verified", "verdict", "fatal", "error", "cancelled", "approved", "end",
]);

export type Connection = "connecting" | "open" | "reconnecting" | "closed";

/** The check's state plus its live event log. The event stream replays from the start, and the
 * browser's EventSource resumes with Last-Event-ID after a dropped connection. */
export function useCheck(id: string) {
  const [view, setView] = useState<CheckView | null>(null);
  // Keyed by check id, so moving to another check starts from an empty log without resetting state in the effect.
  const [log, setLog] = useState<{ id: string; events: SnagEvent[] }>({ id, events: [] });
  const [conn, setConn] = useState<{ id: string; state: Connection }>({ id, state: "connecting" });
  const events = log.id === id ? log.events : [];
  const connection: Connection = conn.id === id ? conn.state : "connecting";
  const [loadError, setLoadError] = useState<{ status: number; message: string } | null>(null);
  const statusRef = useRef<string | null>(null);

  const refresh = useCallback(() =>
    api.get(id).then(
      (v) => {
        statusRef.current = v.status;
        setView(v);
        setLoadError(null);
      },
      (e) => {
        const err = e instanceof ApiError ? e : new ApiError(0, String(e));
        setLoadError({ status: err.status, message: err.message });
      },
    ), [id]);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const seen = new Set<number>();
    const setConnection = (state: Connection) => setConn({ id, state });
    const timer0 = setTimeout(refresh, 0);

    const scheduleRefresh = () => {
      clearTimeout(timer);
      timer = setTimeout(refresh, 120);
    };

    const es = new EventSource(api.eventsUrl(id));
    es.onopen = () => !stopped && setConnection("open");
    es.onmessage = (m) => {
      const ev = JSON.parse(m.data) as SnagEvent;
      if (seen.has(ev.seq)) return;
      seen.add(ev.seq);
      setLog((prev) => ({ id, events: prev.id === id ? [...prev.events, ev] : [ev] }));
      if (ev.type === "status") statusRef.current = ev.data.status;
      if (REFRESH_ON.has(ev.type)) scheduleRefresh();
      if (ev.type === "end") {
        es.close();
        setConnection("closed");
      }
    };
    es.onerror = () => {
      if (stopped) return;
      // The server closes the stream once a finished check has been replayed; don't reconnect then.
      if (es.readyState === EventSource.CLOSED || TERMINAL.includes(statusRef.current as never)) {
        es.close();
        setConnection("closed");
        scheduleRefresh();
      } else {
        setConnection("reconnecting");
      }
    };
    return () => {
      stopped = true;
      clearTimeout(timer0);
      clearTimeout(timer);
      es.close();
    };
  }, [id, refresh]);

  return { view, events, connection, loadError, refresh };
}
