"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { STATUS_LABEL, VERDICT, statusTone, timeAgo } from "@/lib/format";
import type { CheckRequest, CheckStatus, Health, Scenario, TaskType } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Skeleton } from "./ui";

type Recent = Awaited<ReturnType<typeof api.recent>>;

export default function Home() {
  const router = useRouter();
  const [scenarios, setScenarios] = useState<Scenario[] | null>(null);
  const [repos, setRepos] = useState<string[]>([]);
  const [recent, setRecent] = useState<Recent>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [starting, setStarting] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  const fetchAll = useCallback(() =>
    Promise.all([api.scenarios(), api.repos(), api.health(), api.recent()]).then(
      ([s, r, h, c]) => {
        setScenarios(s);
        setRepos(r);
        setHealth(h);
        setRecent(c);
        setLoadError(null);
      },
      (e) => setLoadError(e instanceof ApiError ? e.message : String(e)),
    ), []);

  const load = () => {
    setLoadError(null);
    fetchAll();
  };

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const start = async (key: string, req: CheckRequest) => {
    setStarting(key);
    setStartError(null);
    try {
      const { check_id } = await api.start(req);
      router.push(`/checks/${check_id}`);
    } catch (e) {
      setStartError(e instanceof ApiError ? e.message : String(e));
      setStarting(null);
    }
  };

  return (
    <div className="space-y-8">
      <section className="max-w-3xl space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight">Check a coding agent&apos;s change before you accept it</h1>
        <p className="text-sm leading-6 text-zinc-600">
          Snag reruns the tests in isolation to see whether the results can be trusted, explores behaviour the tests
          don&apos;t pin down, and asks you at most three concrete questions. Your answers become tests that are verified
          to pass on the behaviour you chose and fail on the one you rejected. No model decides what is true.
        </p>
        {health && health.agent !== "on" && (
          <p className="text-sm text-zinc-500">
            {health.agent === "replay"
              ? "The investigator agent replays recorded runs on this server."
              : "The investigator agent is off on this server (no API key), so checks use the deterministic exploration only."}
          </p>
        )}
      </section>

      {loadError && <ErrorBox action={<Button variant="secondary" onClick={load}>Retry</Button>}>{loadError}</ErrorBox>}
      {startError && <ErrorBox>{startError}</ErrorBox>}

      <section className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Scenarios</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {scenarios === null && !loadError &&
            Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-44" />)}
          {scenarios?.map((s) => (
            <ScenarioCard key={s.id} s={s} busy={starting === s.id} disabled={starting !== null}
              onStart={() => start(s.id, { scenario_id: s.id })} />
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <CustomChange repos={repos} publicMode={health?.public_mode ?? false} busy={starting === "custom"}
          disabled={starting !== null} onStart={(req) => start("custom", req)} />
        <Card title="Recent checks">
          {recent.length === 0 ? (
            <p className="text-sm text-zinc-500">No checks yet.</p>
          ) : (
            <ul className="divide-y divide-zinc-100">
              {recent.map((c) => (
                <li key={c.id}>
                  <Link href={`/checks/${c.id}`} className="flex items-center justify-between gap-3 py-2 text-sm hover:bg-zinc-50">
                    <span className="truncate">
                      <span className="font-mono text-xs text-zinc-500">{c.id}</span>{" "}
                      {c.request.scenario_id ?? `custom change on ${c.request.repo_id}`}
                    </span>
                    <span className="flex shrink-0 items-center gap-2">
                      <Badge tone={statusTone(c.status as CheckStatus)}>{STATUS_LABEL[c.status as CheckStatus] ?? c.status}</Badge>
                      <span className="text-xs text-zinc-400">{timeAgo(c.created_at)}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

function ScenarioCard({ s, busy, disabled, onStart }:
  { s: Scenario; busy: boolean; disabled: boolean; onStart: () => void }) {
  const expected = s.expected_verdict ? VERDICT[s.expected_verdict] : null;
  return (
    <article className="flex flex-col rounded-lg border border-zinc-200 bg-white p-4">
      <div className="mb-1 flex items-center gap-2 text-xs text-zinc-500">
        <span className="font-mono">{s.id}</span>
        <span>·</span>
        <span>{s.task_type}</span>
      </div>
      <h3 className="text-sm font-semibold leading-5 text-zinc-900">{s.title}</h3>
      <p className="mt-2 line-clamp-3 flex-1 text-sm leading-5 text-zinc-600">{s.task}</p>
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {s.tags.map((t) => <Badge key={t}>{t}</Badge>)}
        {s.has_recorded_agent_run && <Badge tone="blue">recorded agent run</Badge>}
      </div>
      <div className="mt-3 flex items-center justify-between gap-2">
        <span className="text-xs text-zinc-500">
          {expected && <>Expected: <Badge tone={expected.tone}>{expected.label}</Badge></>}
        </span>
        <Button onClick={onStart} disabled={disabled}>{busy ? "Starting…" : "Run check"}</Button>
      </div>
    </article>
  );
}

function CustomChange({ repos, publicMode, busy, disabled, onStart }:
  { repos: string[]; publicMode: boolean; busy: boolean; disabled: boolean; onStart: (r: CheckRequest) => void }) {
  const [repo, setRepo] = useState("");
  const [taskType, setTaskType] = useState<TaskType>("bugfix");
  const [task, setTask] = useState("");
  const [diff, setDiff] = useState("");
  const repoId = repo || repos[0] || "";
  const valid = repoId && task.trim() && diff.trim();

  return (
    <Card title="Custom change">
      <form className="space-y-3" onSubmit={(e) => {
        e.preventDefault();
        if (valid) onStart({ repo_id: repoId, task_type: taskType, task_description: task, diff });
      }}>
        <p className="text-sm text-zinc-600">
          Paste a unified diff against one of the bundled repositories.
          {publicMode && " This server runs custom changes only in an isolated sandbox."}
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm">
            <span className="mb-1 block font-medium text-zinc-700">Repository</span>
            <select value={repoId} onChange={(e) => setRepo(e.target.value)}
              className="w-full rounded-md border border-zinc-300 bg-white px-2 py-1.5 text-sm">
              {repos.map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium text-zinc-700">Kind of change</span>
            <select value={taskType} onChange={(e) => setTaskType(e.target.value as TaskType)}
              className="w-full rounded-md border border-zinc-300 bg-white px-2 py-1.5 text-sm">
              <option value="bugfix">Bug fix</option>
              <option value="feature">Feature</option>
              <option value="refactor">Refactor (behaviour should not change)</option>
            </select>
          </label>
        </div>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-zinc-700">What was the agent asked to do?</span>
          <textarea value={task} onChange={(e) => setTask(e.target.value)} rows={2} maxLength={4000}
            className="w-full rounded-md border border-zinc-300 px-2 py-1.5 text-sm" />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-zinc-700">Diff</span>
          <textarea value={diff} onChange={(e) => setDiff(e.target.value)} rows={8} spellCheck={false}
            placeholder={"diff --git a/tinyutils/text.py b/tinyutils/text.py\n..."}
            className="w-full rounded-md border border-zinc-300 px-2 py-1.5 font-mono text-xs" />
        </label>
        <div className="flex justify-end">
          <Button type="submit" disabled={!valid || disabled}>{busy ? "Starting…" : "Run check"}</Button>
        </div>
      </form>
    </Card>
  );
}
