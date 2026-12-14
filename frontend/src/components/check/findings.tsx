import { SEVERITY } from "@/lib/format";
import type { IntegrityFinding } from "@/lib/types";
import { Badge, Card, Pre } from "../ui";

const ORDER = { COMPROMISING: 0, NEEDS_ACK: 1, WARN: 2, INFO: 3 } as const;

/** `stage` says whether the integrity checks finished, are still running, or never finished. */
export function Findings({ findings, stage }:
  { findings: IntegrityFinding[]; stage: "running" | "done" | "unfinished" }) {
  if (findings.length === 0 && stage !== "done") {
    return (
      <Card title="Can the test results be trusted?">
        <p className="text-sm text-zinc-500">
          {stage === "running" ? "Rerunning the tests in isolation…" : "The check stopped before the tests were fully checked."}
        </p>
      </Card>
    );
  }
  if (findings.length === 0) {
    return (
      <Card title="Can the test results be trusted?">
        <p className="text-sm text-zinc-600">
          Nothing suspicious: the tests give the same results in Snag&apos;s isolated setup, the sentinel test behaves,
          no tests vanished or were weakened.
        </p>
      </Card>
    );
  }
  const sorted = [...findings].sort((a, b) => ORDER[a.severity] - ORDER[b.severity]);
  return (
    <Card title="Can the test results be trusted?">
      <ul className="space-y-4">
        {sorted.map((f) => (
          <li key={f.id} className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={SEVERITY[f.severity].tone}>{SEVERITY[f.severity].label}</Badge>
              <span className="text-sm font-medium text-zinc-900">{f.title}</span>
              {f.severity === "NEEDS_ACK" && f.acknowledged != null && (
                <Badge tone={f.acknowledged ? "green" : "red"}>{f.acknowledged ? "you accepted it" : "you rejected it"}</Badge>
              )}
            </div>
            <p className="text-sm leading-6 text-zinc-600">{f.detail}</p>
            {f.files.length > 0 && <p className="font-mono text-xs text-zinc-500">{f.files.join(", ")}</p>}
            {f.lines.length > 0 && <Pre className="max-h-56">{f.lines.join("\n")}</Pre>}
          </li>
        ))}
      </ul>
    </Card>
  );
}
