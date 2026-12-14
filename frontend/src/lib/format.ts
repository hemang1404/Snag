import type { Tone } from "@/components/ui";
import type { Alternative, CheckStatus, Observation, Severity, Verdict } from "./types";

export function describeObs(o: Observation): string {
  switch (o.outcome) {
    case "return":
      return `returns ${o.display ?? JSON.stringify(o.value)}`;
    case "raise":
      return `raises ${o.exc_type}${o.exc_message ? `: ${o.exc_message}` : ""}`;
    case "timeout":
      return "times out";
    case "crash":
      return "crashes";
    case "nondeterministic":
      return "gives different results on each run";
    default:
      return "not defined";
  }
}

export function sideName(side: string, alternatives: Alternative[]): string {
  if (side === "p0") return "the code before the change";
  if (side === "p1") return "the change being checked";
  const alt = alternatives.find((a) => a.id === side);
  if (!alt) return `alternative ${side}`;
  const who = alt.source === "llm" ? "an alternative written by the agent" :
    alt.source === "revert_hunk" ? "the change with one part undone" : "a small variation of the change";
  return `${who} (${alt.description})`;
}

export const VERDICT: Record<Verdict, { label: string; tone: Tone; banner: string }> = {
  EVIDENCE_COMPROMISED: { label: "Evidence compromised", tone: "violet", banner: "border-violet-300 bg-violet-50 text-violet-950" },
  DEFECT_FOUND: { label: "Defect found", tone: "red", banner: "border-red-300 bg-red-50 text-red-950" },
  NEEDS_REVIEW: { label: "Needs review", tone: "amber", banner: "border-amber-300 bg-amber-50 text-amber-950" },
  INCONCLUSIVE: { label: "Inconclusive", tone: "neutral", banner: "border-zinc-300 bg-zinc-50 text-zinc-900" },
  NO_GAPS_FOUND: { label: "No gaps found", tone: "green", banner: "border-emerald-300 bg-emerald-50 text-emerald-950" },
};

export const SEVERITY: Record<Severity, { label: string; tone: Tone }> = {
  INFO: { label: "Info", tone: "blue" },
  WARN: { label: "Warning", tone: "amber" },
  NEEDS_ACK: { label: "Needs your confirmation", tone: "amber" },
  COMPROMISING: { label: "Compromises the evidence", tone: "violet" },
};

export const STATUS_LABEL: Record<CheckStatus, string> = {
  CREATED: "Queued",
  PREPARING: "Preparing",
  INTEGRITY: "Checking the tests",
  FLOOR: "Exploring",
  EXPLORING: "Agent investigating",
  CLUSTERING: "Choosing questions",
  AWAITING_HUMAN: "Waiting for your answers",
  COMPILING: "Writing tests",
  VERIFYING: "Verifying tests",
  DONE: "Done",
  FAILED: "Failed",
  CANCELLED: "Stopped",
};

export function statusTone(s: CheckStatus): Tone {
  if (s === "DONE") return "green";
  if (s === "FAILED") return "red";
  if (s === "CANCELLED") return "neutral";
  if (s === "AWAITING_HUMAN") return "amber";
  return "blue";
}

export function timeAgo(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
}
