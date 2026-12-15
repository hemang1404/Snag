"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { STATUS_LABEL, statusTone } from "@/lib/format";
import { TERMINAL, type CheckStatus } from "@/lib/types";
import { useCheck } from "@/lib/useCheck";
import { Badge, Button, Card, ErrorBox, Skeleton, Spinner } from "../ui";
import { Activity } from "./activity";
import { Findings } from "./findings";
import { AnsweredQuestions, Questions } from "./questions";
import { ReportDetails, Verdict } from "./report";

const AFTER_INTEGRITY: CheckStatus[] = ["FLOOR", "EXPLORING", "CLUSTERING", "AWAITING_HUMAN", "COMPILING", "VERIFYING", "DONE"];

export default function CheckView() {
  const id = useSearchParams().get("id") ?? "";
  const router = useRouter();
  const { view, events, connection, loadError, refresh } = useCheck(id);
  const [actionError, setActionError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);

  if (loadError && !view) {
    return (
      <ErrorBox action={loadError.status !== 404 && <Button variant="secondary" onClick={refresh}>Retry</Button>}>
        {loadError.status === 404 ? <>There is no check <code>{id}</code>. <Link className="underline" href="/app">Start one</Link>.</> : loadError.message}
      </ErrorBox>
    );
  }
  if (!view) return <CheckSkeleton />;

  const s = view.state;
  const status = view.status;
  const terminal = TERMINAL.includes(status);
  const req = view.request;

  const act = async (fn: () => Promise<void>) => {
    setActing(true);
    setActionError(null);
    try {
      await fn();
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setActing(false);
    }
  };
  const stop = () => act(async () => { await api.cancel(id); await refresh(); });
  const retry = () => act(async () => { const r = await api.retry(id); router.push(`/check?id=${r.check_id}`); });

  const errors = events.filter((e) => e.type === "error");
  const integrityDone = events.some((e) => e.type === "status" && AFTER_INTEGRITY.includes(e.data.status));
  const waiting = status === "AWAITING_HUMAN" && s && view.live;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-serif text-4xl leading-tight tracking-[-0.01em] text-ink">
              {req.scenario_id ? `Scenario ${req.scenario_id}` : `Custom change on ${req.repo_id}`}
            </h1>
            <Badge tone={statusTone(status)}>
              {!terminal && status !== "AWAITING_HUMAN" && <Spinner className="mr-1.5 size-3" />}
              {STATUS_LABEL[status]}
            </Badge>
            <span className="font-mono text-xs text-faint">{id}</span>
          </div>
          {s?.task_description && (
            <p className="max-w-3xl whitespace-pre-line text-sm leading-6 text-muted">{s.task_description}</p>
          )}
        </div>
        <div className="flex gap-2">
          {!terminal && view.live && <Button variant="danger" onClick={stop} disabled={acting}>Stop</Button>}
          {terminal && (
            <Button variant={status === "DONE" ? "secondary" : "primary"} onClick={retry} disabled={acting}>
              {status === "DONE" ? "Run again" : "Retry"}
            </Button>
          )}
        </div>
      </header>

      {connection === "reconnecting" && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Connection lost. Reconnecting… events will resume where they stopped.
        </div>
      )}
      {!view.live && !terminal && (
        <ErrorBox action={<Button variant="secondary" onClick={retry}>Retry</Button>}>
          This check was interrupted when the server restarted and can&apos;t continue.
        </ErrorBox>
      )}
      {actionError && <ErrorBox>{actionError}</ErrorBox>}
      {errors.map((e) => (
        <ErrorBox key={e.seq} action={terminal && <Button variant="secondary" onClick={retry}>Retry</Button>}>
          Something went wrong: {e.data.message}
        </ErrorBox>
      ))}
      {s?.fatal && !s.report && !s.fatal.startsWith("INTERNAL_ERROR") && (
        <ErrorBox>The check couldn&apos;t run to the end: <code>{s.fatal}</code>.</ErrorBox>
      )}

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <Card title="Progress" className="lg:sticky lg:top-4">
          <Activity events={events} status={status} />
        </Card>
        <div className="space-y-5">
          {waiting && s && <Questions state={s} checkId={id} onSubmitted={refresh} />}
          {s?.report && <Verdict state={s} />}
          {s && s.functions.length > 0 && (
            <Findings findings={s.integrity} stage={integrityDone ? "done" : terminal ? "unfinished" : "running"} />
          )}
          {s && !waiting && <AnsweredQuestions state={s} />}
          {s?.report && <ReportDetails state={s} checkId={id} onChange={refresh} />}
          {!s?.report && !waiting && !terminal && (
            <Card>
              <p className="text-sm text-muted">
                Snag is working. Questions will appear here if it finds behaviour the tests leave open; the full report
                follows your answers.
              </p>
            </Card>
          )}
          {s?.report?.verdict === "NO_GAPS_FOUND" && s.questions.length === 0 && (
            <p className="text-sm text-muted">
              No questions: within its budget Snag found no behaviour difference that the tests leave open.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export function CheckSkeleton() {
  return (
    <div className="space-y-5">
      <Skeleton className="h-8 w-72" />
      <Skeleton className="h-4 w-[32rem] max-w-full" />
      <div className="grid gap-5 lg:grid-cols-[5fr_6fr]">
        <Skeleton className="h-96" />
        <Skeleton className="h-64" />
      </div>
    </div>
  );
}
