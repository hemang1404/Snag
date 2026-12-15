"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { STATUS_LABEL, VERDICT, statusTone, timeAgo } from "@/lib/format";
import type { CheckRequest, CheckStatus, Health, Scenario, TaskType } from "@/lib/types";
import { useStartCheck } from "@/lib/useStartCheck";
import { Badge, Button, Card, ErrorBox, Eyebrow, Skeleton } from "./ui";

type Recent = Awaited<ReturnType<typeof api.recent>>;

export default function Home() {
  const [scenarios, setScenarios] = useState<Scenario[] | null>(null);
  const [repos, setRepos] = useState<string[]>([]);
  const [recent, setRecent] = useState<Recent>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const { start, starting, error: startError } = useStartCheck();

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

  return (
    <div className="space-y-12">
      <section className="flex flex-wrap items-end justify-between gap-6">
        <div className="max-w-2xl">
          <Eyebrow>Checks</Eyebrow>
          <h1 className="mt-3 font-serif text-5xl leading-[1.02] tracking-[-0.015em] text-ink">
            Pick a change <em className="text-accent">to check.</em>
          </h1>
          <p className="mt-4 text-[15px] leading-7 text-muted">
            Each scenario is a change of the kind coding agents make, with the mistake left in. Snag reruns the tests,
            explores what they don&apos;t pin down, and asks you up to three questions.
          </p>
        </div>
        {health && <ServerInfo health={health} />}
      </section>

      {loadError && <ErrorBox action={<Button variant="secondary" onClick={load}>Retry</Button>}>{loadError}</ErrorBox>}
      {startError && <ErrorBox>{startError}</ErrorBox>}

      <section className="space-y-4">
        <Eyebrow>Scenarios</Eyebrow>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {scenarios === null && !loadError &&
            Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-60" />)}
          {scenarios?.map((s) => (
            <ScenarioCard key={s.id} s={s} busy={starting === s.id} disabled={starting !== null}
              onStart={() => start(s.id, { scenario_id: s.id })} />
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <CustomChange repos={repos} publicMode={health?.public_mode ?? false} busy={starting === "custom"}
          disabled={starting !== null} onStart={(req) => start("custom", req)} />
        <Card title="Recent checks" className="lg:self-start">
          {recent.length === 0 ? (
            <p className="text-sm text-muted">No checks yet. Run a scenario and it shows up here.</p>
          ) : (
            <ul className="-mx-2 divide-y divide-line">
              {recent.map((c) => (
                <li key={c.id}>
                  <Link href={`/check?id=${c.id}`}
                    className="flex items-center justify-between gap-3 rounded-lg px-2 py-2.5 text-sm hover:bg-paper">
                    <span className="truncate">
                      <span className="font-mono text-xs text-faint">{c.id}</span>{" "}
                      <span className="text-ink">{c.request.scenario_id ?? `custom change on ${c.request.repo_id}`}</span>
                    </span>
                    <span className="flex shrink-0 items-center gap-2">
                      <Badge tone={statusTone(c.status as CheckStatus)}>{STATUS_LABEL[c.status as CheckStatus] ?? c.status}</Badge>
                      <span className="text-xs text-faint">{timeAgo(c.created_at)}</span>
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

function ServerInfo({ health }: { health: Health }) {
  const agent = health.agent === "on" ? "live" : health.agent === "replay" ? "replays recorded runs" : "off";
  return (
    <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-1 rounded-2xl border border-line bg-surface px-4 py-3 font-mono text-[11px]">
      <dt className="uppercase tracking-[0.14em] text-faint">Agent</dt><dd className="text-ink-2">{agent}</dd>
      <dt className="uppercase tracking-[0.14em] text-faint">Sandbox</dt><dd className="text-ink-2">{health.sandbox}</dd>
      {health.public_mode && <><dt className="uppercase tracking-[0.14em] text-faint">Mode</dt><dd className="text-ink-2">public demo</dd></>}
    </dl>
  );
}

function ScenarioCard({ s, busy, disabled, onStart }:
  { s: Scenario; busy: boolean; disabled: boolean; onStart: () => void }) {
  const expected = s.expected_verdict ? VERDICT[s.expected_verdict] : null;
  return (
    <article className="group flex flex-col rounded-2xl border border-line bg-surface p-5 transition-colors hover:border-line-2">
      <div className="flex items-center justify-between font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
        <span>{s.task_type}</span>
        <span className="text-faint">{s.id.slice(0, 2)}</span>
      </div>
      <h3 className="mt-3 font-serif text-[1.6rem] leading-[1.1] text-ink">{s.title}</h3>
      <p className="mt-3 line-clamp-3 flex-1 text-sm leading-6 text-muted">{s.task}</p>
      <div className="mt-4 flex flex-wrap items-center gap-1.5">
        {s.tags.map((t) => <Badge key={t}>{t}</Badge>)}
        {s.has_recorded_agent_run && <Badge tone="blue">recorded agent run</Badge>}
      </div>
      <div className="mt-5 flex items-center justify-between gap-2 border-t border-line pt-4">
        <span className="text-xs text-muted">
          {expected && <>Expected <Badge tone={expected.tone} className="ml-1">{expected.label}</Badge></>}
        </span>
        <Button onClick={onStart} disabled={disabled} className="px-3.5 py-1.5">{busy ? "Starting…" : "Run check"}</Button>
      </div>
    </article>
  );
}

const FIELD = "w-full rounded-xl border border-line-2 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-ink";

function CustomChange({ repos, publicMode, busy, disabled, onStart }:
  { repos: string[]; publicMode: boolean; busy: boolean; disabled: boolean; onStart: (r: CheckRequest) => void }) {
  const [repo, setRepo] = useState("");
  const [taskType, setTaskType] = useState<TaskType>("bugfix");
  const [task, setTask] = useState("");
  const [diff, setDiff] = useState("");
  const repoId = repo || repos[0] || "";
  const valid = repoId && task.trim() && diff.trim();

  return (
    <Card title="Check your own change">
      <form className="space-y-4" onSubmit={(e) => {
        e.preventDefault();
        if (valid) onStart({ repo_id: repoId, task_type: taskType, task_description: task, diff });
      }}>
        <p className="text-sm leading-6 text-muted">
          Paste a unified diff against one of the bundled repositories.
          {publicMode && " This public server only runs the bundled scenarios; custom changes need an isolated sandbox."}
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-ink-2">Repository</span>
            <select value={repoId} onChange={(e) => setRepo(e.target.value)} className={FIELD}>
              {repos.map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-ink-2">Kind of change</span>
            <select value={taskType} onChange={(e) => setTaskType(e.target.value as TaskType)} className={FIELD}>
              <option value="bugfix">Bug fix</option>
              <option value="feature">Feature</option>
              <option value="refactor">Refactor (behaviour should not change)</option>
            </select>
          </label>
        </div>
        <label className="block text-sm">
          <span className="mb-1.5 block font-medium text-ink-2">What was the agent asked to do?</span>
          <textarea value={task} onChange={(e) => setTask(e.target.value)} rows={2} maxLength={4000} className={FIELD} />
        </label>
        <label className="block text-sm">
          <span className="mb-1.5 block font-medium text-ink-2">Diff</span>
          <textarea value={diff} onChange={(e) => setDiff(e.target.value)} rows={8} spellCheck={false}
            placeholder={"diff --git a/tinyutils/text.py b/tinyutils/text.py\n..."}
            className={`${FIELD} font-mono text-xs`} />
        </label>
        <div className="flex justify-end">
          <Button type="submit" disabled={!valid || disabled}>{busy ? "Starting…" : "Run check"}</Button>
        </div>
      </form>
    </Card>
  );
}
