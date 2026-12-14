"use client";

import { useState } from "react";
import { SEVERITY, VERDICT } from "@/lib/format";
import type { CheckStatus, SnagEvent } from "@/lib/types";
import { Badge, Code, Pre, Spinner, cx } from "../ui";

export const STAGES: { key: string; label: string; statuses: CheckStatus[] }[] = [
  { key: "prepare", label: "Prepare", statuses: ["CREATED", "PREPARING"] },
  { key: "integrity", label: "Check the tests", statuses: ["INTEGRITY"] },
  { key: "floor", label: "Explore behaviour", statuses: ["FLOOR"] },
  { key: "agent", label: "Agent investigates", statuses: ["EXPLORING"] },
  { key: "questions", label: "Choose questions", statuses: ["CLUSTERING"] },
  { key: "human", label: "Your answers", statuses: ["AWAITING_HUMAN"] },
  { key: "tests", label: "Write and verify tests", statuses: ["COMPILING", "VERIFYING"] },
  { key: "report", label: "Report", statuses: ["DONE"] },
];

const stageOf = (s: CheckStatus) => STAGES.findIndex((st) => st.statuses.includes(s));

const VERSION_LABEL: Record<string, string> = {
  p1: "The change, with its own test setup",
  p0: "The code before the change",
  p1h: "The change, in Snag's isolated setup",
  p0t: "The new tests on the code before the change",
};

type StageState = "pending" | "active" | "waiting" | "done" | "stopped" | "skipped";

/** Events grouped under the stage they happened in. */
export function groupByStage(events: SnagEvent[]) {
  const groups: SnagEvent[][] = STAGES.map(() => []);
  let cur = 0;
  for (const ev of events) {
    if (ev.type === "status") {
      const i = stageOf(ev.data.status);
      if (i >= 0) cur = i;
      continue;
    }
    groups[cur].push(ev);
  }
  return groups;
}

export function stageStates(events: SnagEvent[], status: CheckStatus): StageState[] {
  const reached = new Set<number>();
  for (const ev of events) {
    if (ev.type === "status") {
      const i = stageOf(ev.data.status);
      if (i >= 0) reached.add(i);
    }
  }
  const terminal = status === "DONE" || status === "FAILED" || status === "CANCELLED";
  const last = Math.max(0, ...reached);
  return STAGES.map((_, i) => {
    if (status === "DONE") return reached.has(i) ? "done" : "skipped";
    if (i === last) return terminal ? "stopped" : status === "AWAITING_HUMAN" ? "waiting" : "active";
    if (i < last) return reached.has(i) ? "done" : "skipped";
    return "pending";
  });
}

export function Activity({ events, status }: { events: SnagEvent[]; status: CheckStatus }) {
  const groups = groupByStage(events);
  const states = stageStates(events, status);
  // Difference events name the version on each side. Until the questions are answered, show only
  // how many there are, so the feed doesn't give away which option is the change.
  const blind = !events.some((e) => e.type === "answer") && !["DONE", "FAILED", "CANCELLED"].includes(status)
    && events.some((e) => e.type === "question");
  return (
    <ol className="space-y-1">
      {STAGES.map((st, i) => (
        <StageRow key={st.key} label={st.label} state={states[i]} events={groups[i]} blind={blind} />
      ))}
    </ol>
  );
}

function StageIcon({ state }: { state: StageState }) {
  if (state === "active") return <Spinner />;
  if (state === "waiting") return <span className="size-2.5 rounded-full bg-amber-500" aria-label="waiting for you" />;
  if (state === "done") return <span className="text-emerald-600">✓</span>;
  if (state === "stopped") return <span className="text-red-600">✕</span>;
  if (state === "skipped") return <span className="text-zinc-300">–</span>;
  return <span className="text-zinc-300">○</span>;
}

function StageRow({ label, state, events, blind }:
  { label: string; state: StageState; events: SnagEvent[]; blind: boolean }) {
  const items = summarize(events, blind);
  return (
    <li className="rounded-md">
      <div className={cx("flex items-center gap-2.5 py-1.5 text-sm",
        state === "pending" || state === "skipped" ? "text-zinc-400" : "font-medium text-zinc-900")}>
        <span className="flex w-4 justify-center"><StageIcon state={state} /></span>
        {label}
      </div>
      {items.length > 0 && <div className="mb-2 ml-[7px] space-y-1.5 border-l border-zinc-200 pl-5">{items}</div>}
    </li>
  );
}

function summarize(events: SnagEvent[], blind: boolean) {
  const out: React.ReactNode[] = [];
  const diffs = events.filter((e) => e.type === "difference");
  const alts = events.filter((e) => e.type === "alternative" && e.data.source !== "llm");
  const used = new Set<number>();
  let i = 0;
  while (i < events.length) {
    const ev = events[i];
    const d = ev.data;
    switch (ev.type) {
      case "prepared":
        out.push(<Line key={ev.seq}>Changed: {d.functions.map((f: { qualname: string; supported: boolean }) =>
          <Code key={f.qualname} className="mr-1">{f.qualname}</Code>)}</Line>);
        break;
      case "tests_run":
        out.push(<Line key={ev.seq} muted>
          {VERSION_LABEL[d.version] ?? d.version}: {d.passed} passed, {d.failed} failed
          {d.sentinel_ok === false && <Badge tone="violet" className="ml-1.5">sentinel test misreported</Badge>}
        </Line>);
        break;
      case "finding":
        out.push(<Line key={ev.seq}><Badge tone={SEVERITY[d.severity as keyof typeof SEVERITY].tone} className="mr-1.5">
          {SEVERITY[d.severity as keyof typeof SEVERITY].label}</Badge>{d.title}</Line>);
        break;
      case "agent_started":
        out.push(<Line key={ev.seq} muted>Model {d.model}, up to {d.max_steps} steps and ${d.max_cost_usd.toFixed(2)}</Line>);
        break;
      case "agent_skipped":
        out.push(<Line key={ev.seq} muted>Skipped: {d.reason}</Line>);
        break;
      case "agent": {
        if (d.kind === "tool_call") {
          // Other events (alternatives, differences) can land between a call and its result.
          const result = events.find((e, j) => j > i && !used.has(e.seq) && e.type === "agent"
            && e.data.kind === "tool_result" && e.data.step === d.step);
          if (result) used.add(result.seq);
          out.push(<ToolCall key={ev.seq} call={d as ToolCallData} result={result?.data as ToolResultData | undefined} blind={blind} />);
        } else if (d.kind === "tool_result") {
          // Normally shown with its call; one with no matching call is shown on its own.
          if (!used.has(ev.seq)) out.push(<Line key={ev.seq} muted>Tool result without a call</Line>);
        } else if (blind && (d.kind === "thinking" || d.kind === "text")) {
          out.push(<Line key={ev.seq} muted>{d.kind === "thinking" ? "Thinking" : "Note"} (shown after you answer)</Line>);
        } else if (d.kind === "thinking") {
          out.push(<Expandable key={ev.seq} label="Thinking" muted>{d.content}</Expandable>);
        } else if (d.kind === "notice") {
          out.push(<Line key={ev.seq}><Badge tone="amber" className="mr-1.5">budget</Badge>{d.content}</Line>);
        } else if (d.kind === "text") {
          out.push(<Line key={ev.seq}><span className="text-zinc-800">{d.content}</span></Line>);
        }
        break;
      }
      case "alternative":
        if (d.source === "llm") {
          out.push(<Line key={ev.seq}>
            Agent alternative <Code>{d.id}</Code>: {d.description} —{" "}
            {d.survived ? <Badge tone="amber">passes the tests</Badge> : <Badge>fails the tests</Badge>}
          </Line>);
        }
        break;
      case "agent_finished":
        out.push(<Line key={ev.seq} muted>
          {d.status === "finished" ? "Finished" : `Stopped: ${d.reason}`} after {d.steps} step(s):{" "}
          {d.inputs_added} input(s), {d.alternatives_proposed} alternative(s), {d.differences_found} new difference(s),
          ${Number(d.cost_usd).toFixed(3)}
        </Line>);
        break;
      case "question":
        out.push(<Line key={ev.seq}>Question: <Code>{d.call}</Code>
          {d.cluster_size > 1 && <span className="text-zinc-500"> (covers {d.cluster_size} similar differences)</span>}</Line>);
        break;
      case "answer":
        out.push(<Line key={ev.seq} muted>Answered {d.question_id}: {d.choice.replace("_", " ").toLowerCase()}</Line>);
        break;
      case "test_verified":
        out.push(<Line key={ev.seq}>
          <Code>{d.name}</Code> {d.kept ? <Badge tone="green">verified</Badge> : <Badge>dropped: {d.drop_reason}</Badge>}
        </Line>);
        break;
      case "verdict":
        out.push(<Line key={ev.seq}><Badge tone={VERDICT[d.verdict as keyof typeof VERDICT].tone}>
          {VERDICT[d.verdict as keyof typeof VERDICT].label}</Badge></Line>);
        break;
      case "approved":
        out.push(<Line key={ev.seq}>Tests approved by {d.actor}</Line>);
        break;
      case "note":
        out.push(<Line key={ev.seq} muted>{d.text}</Line>);
        break;
      case "fatal":
        out.push(<Line key={ev.seq}><Badge tone="red" className="mr-1.5">stopped</Badge>{d.reason}{d.detail ? `: ${d.detail}` : ""}</Line>);
        break;
      case "error":
        out.push(<Line key={ev.seq}><Badge tone="red" className="mr-1.5">error</Badge>{d.message}</Line>);
        break;
      case "cancel_requested":
        out.push(<Line key={ev.seq} muted>Stop requested</Line>);
        break;
      case "cancelled":
        out.push(<Line key={ev.seq}><Badge className="mr-1.5">stopped</Badge>Check stopped</Line>);
        break;
    }
    i++;
  }
  if (alts.length) {
    const survived = alts.filter((a) => a.data.survived);
    out.push(<Expandable key="alts" label={`${alts.length} alternative version(s) of the change tried, ${survived.length} pass the tests`}>
      {alts.map((a) => `${a.data.id} ${a.data.survived ? "PASSES " : "fails  "} ${a.data.description}`).join("\n")}
    </Expandable>);
  }
  if (diffs.length && blind) {
    out.push(<Line key="diffs" muted>{diffs.length} behaviour difference(s) found; details after you answer</Line>);
  } else if (diffs.length) {
    out.push(<Expandable key="diffs" label={`${diffs.length} behaviour difference(s) found`}>
      {diffs.slice(0, 40).map((x) => `${x.data.id} ${x.data.function}: ${x.data.a}  |  ${x.data.b}`).join("\n")}
      {diffs.length > 40 ? `\n… ${diffs.length - 40} more` : ""}
    </Expandable>);
  }
  return out;
}

function Line({ children, muted }: { children: React.ReactNode; muted?: boolean }) {
  return <div className={cx("text-sm leading-6", muted ? "text-zinc-500" : "text-zinc-700")}>{children}</div>;
}

function Expandable({ label, children, muted }: { label: string; children: React.ReactNode; muted?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="text-sm">
      <button onClick={() => setOpen(!open)} aria-expanded={open}
        className={cx("text-left hover:underline", muted ? "italic text-zinc-500" : "text-zinc-700")}>
        {open ? "▾" : "▸"} {label}
      </button>
      {open && <Pre className="mt-1 max-h-80 whitespace-pre-wrap">{children}</Pre>}
    </div>
  );
}

type ToolCallData = { tool: string; content: string; step: number };
type ToolResultData = { content: string; is_error: boolean };

function ToolCall({ call, result, blind }: { call: ToolCallData; result?: ToolResultData; blind: boolean }) {
  const [open, setOpen] = useState(false);
  let args = call.content;
  try {
    args = JSON.stringify(JSON.parse(call.content), null, 2);
  } catch { /* keep raw */ }
  const brief = summarizeArgs(call.content);
  return (
    <div className="text-sm">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-start gap-1.5 text-left hover:underline">
        <span className="text-zinc-500">{open ? "▾" : "▸"}</span>
        <span>
          <Code>{call.tool}</Code> <span className="text-zinc-500">{brief}</span>
          {result?.is_error && <Badge tone="red" className="ml-1.5">error</Badge>}
          {!result && <Spinner className="ml-1.5 align-middle" />}
        </span>
      </button>
      {open && (
        <div className="mt-1 space-y-1">
          <Pre className="max-h-60">{args}</Pre>
          {result && blind && <p className="text-xs text-zinc-500">
            The result is shown after you answer, because it says which version gave which output.</p>}
          {result && !blind && <Pre className={cx("max-h-80 whitespace-pre-wrap", result.is_error && "border-red-200 bg-red-50")}>
            {result.content}</Pre>}
        </div>
      )}
    </div>
  );
}

function summarizeArgs(raw: string): string {
  try {
    const a = JSON.parse(raw);
    if (Array.isArray(a.calls)) return a.calls.join(", ").slice(0, 120);
    if (a.description) return a.description.slice(0, 120);
    if (a.version) return `${a.function_id} (${a.version})`;
    if (a.summary) return "";
    return a.function_id ?? "";
  } catch {
    return "";
  }
}
