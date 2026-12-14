"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { VERDICT, sideName } from "@/lib/format";
import type { CheckState } from "@/lib/types";
import { Badge, Button, Card, ErrorBox, Pre, cx } from "../ui";
import { useActor } from "./questions";

export function Verdict({ state }: { state: CheckState }) {
  const rep = state.report;
  if (!rep) return null;
  const v = VERDICT[rep.verdict];
  return (
    <section className={cx("rounded-lg border p-4", v.banner)}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-lg font-semibold">{v.label}</span>
        {rep.reason_codes.map((r) => <Badge key={r}>{r}</Badge>)}
      </div>
      <p className="mt-2 text-sm leading-6"><span className="font-medium">What this means:</span> {rep.means}</p>
      <p className="mt-1 text-sm leading-6"><span className="font-medium">What it does not mean:</span> {rep.does_not_mean}</p>
      <p className="mt-2 text-xs opacity-80">{rep.summary}</p>
    </section>
  );
}

/** Everything in the report after the verdict: the agent's summary, the tests, export, budget. */
export function ReportDetails({ state, checkId, onChange }: { state: CheckState; checkId: string; onChange: () => void }) {
  const rep = state.report;
  if (!rep) return null;
  return (
    <div className="space-y-5">
      {state.agent.summary && (
        <Card title="Agent's summary">
          <p className="text-sm leading-6 text-zinc-700">{state.agent.summary}</p>
          <p className="mt-2 text-xs text-zinc-500">The agent only adds inputs and alternatives; it has no say in the verdict.</p>
        </Card>
      )}

      {state.tests.length > 0 && <Tests state={state} />}
      {rep.tests_patch && <Approve state={state} checkId={checkId} onChange={onChange} />}
      <Budget state={state} />
    </div>
  );
}

function Tests({ state }: { state: CheckState }) {
  return (
    <Card title="Tests written from your answers">
      <ul className="space-y-4">
        {state.tests.map((t) => (
          <li key={t.id} className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="font-mono">{t.name || "(no test)"}</span>
              {t.kept ? <Badge tone="green">verified</Badge> : <Badge>{t.drop_reason ?? "not kept"}</Badge>}
            </div>
            {t.name && (
              <p className="text-xs text-zinc-500">
                Passes on {t.passes_on.map((s) => sideName(s, state.alternatives)).join(", ") || "nothing"};{" "}
                fails on {t.fails_on.map((s) => sideName(s, state.alternatives)).join(", ") || "nothing"}.
              </p>
            )}
            {t.code && <Pre className="max-h-64">{t.code}</Pre>}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Approve({ state, checkId, onChange }: { state: CheckState; checkId: string; onChange: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [patch, setPatch] = useState<string | null>(state.approval ? state.report?.tests_patch ?? null : null);
  const [actor] = useActor();
  const [copied, setCopied] = useState(false);

  const approve = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.approve(checkId, actor);
      setPatch(r.tests_patch);
      setConfirming(false);
      onChange();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const download = () => {
    const url = URL.createObjectURL(new Blob([patch ?? ""], { type: "text/x-diff" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `snag-${checkId}-tests.patch` });
    a.click();
    URL.revokeObjectURL(url);
  };

  if (state.approval && patch) {
    return (
      <Card title="Approved tests" action={
        <div className="flex gap-2">
          <Button variant="secondary" onClick={async () => {
            await navigator.clipboard.writeText(patch);
            setCopied(true);
          }}>{copied ? "Copied" : "Copy"}</Button>
          <Button variant="secondary" onClick={download}>Download .patch</Button>
        </div>
      }>
        <p className="mb-2 text-xs text-zinc-500">Approved by {state.approval.actor}. Apply with <code>git apply</code>.</p>
        <Pre className="max-h-96">{patch}</Pre>
      </Card>
    );
  }

  return (
    <Card title="Export the tests">
      <p className="text-sm leading-6 text-zinc-600">
        Approving adds these tests to the record of this check and gives you a patch that adds them to the repository.
        Coding agents connected over MCP can read the patch only after a person approves it.
      </p>
      {error && <div className="mt-3"><ErrorBox>{error}</ErrorBox></div>}
      <div className="mt-3 flex justify-end">
        <Button onClick={() => setConfirming(true)} disabled={!state.tests.some((t) => t.kept)}>Approve and export tests</Button>
      </div>
      {confirming && (
        <div role="dialog" aria-modal="true" aria-labelledby="approve-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-900/40 p-4">
          <div className="w-full max-w-md space-y-3 rounded-lg bg-white p-5 shadow-xl">
            <h3 id="approve-title" className="text-base font-semibold">Approve these tests?</h3>
            <p className="text-sm leading-6 text-zinc-600">
              {state.tests.filter((t) => t.kept).length} verified test(s) will be recorded as approved by{" "}
              <span className="font-medium">{actor}</span>. They encode the decisions you made above.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setConfirming(false)} disabled={busy}>Cancel</Button>
              <Button onClick={approve} disabled={busy} autoFocus>{busy ? "Approving…" : "Approve"}</Button>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}

function Budget({ state }: { state: CheckState }) {
  const b = state.budget;
  const rows: [string, string][] = [
    ["Inputs run", String(b.inputs_run)],
    ["Alternatives tried", `${b.alternatives_tried} (${b.alternatives_survived} pass the tests)`],
    ["Test runs", String(b.pytest_runs)],
    ["Model cost", b.llm_cost_usd ? `$${b.llm_cost_usd.toFixed(3)} (${b.llm_tokens.toLocaleString()} tokens)` : "none"],
    ["Time", `${b.wall_seconds.toFixed(1)} s (sandbox ${b.sandbox_seconds.toFixed(1)} s)`],
  ];
  return (
    <Card title="Budget used">
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-zinc-500">{k}</dt>
            <dd className="text-zinc-800">{v}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
