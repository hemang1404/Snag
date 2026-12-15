"use client";

import { useState } from "react";
import { cx } from "../ui";

type Pick = 1 | 2 | null;

const OPTIONS = [
  { n: 1 as const, value: "'pinata'", source: "an alternative the agent wrote", detail: "Unicode NFKD normalisation" },
  { n: 2 as const, value: "'pi-ata'", source: "the change being checked", detail: "a fixed table of accented vowels" },
];

/** A static replay of one real Snag question (scenario 03): pick an option, see what it was and
 * what Snag does with the answer. */
export function QuestionDemo() {
  const [pick, setPick] = useState<Pick>(null);

  return (
    <div className="relative mx-auto w-full max-w-xl">
      {/* stacked sheets behind the card */}
      <div aria-hidden className="absolute inset-x-6 -bottom-3 h-full rounded-3xl border border-line bg-surface/70" />
      <div aria-hidden className="absolute inset-x-3 -bottom-1.5 h-full rounded-3xl border border-line bg-surface/90" />

      <div className="relative overflow-hidden rounded-3xl border border-line-2 bg-surface text-left shadow-[0_24px_60px_-30px_var(--shadow)]">
        <div className="flex items-center justify-between border-b border-line px-5 py-3">
          <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">Question 1 of 1</span>
          <span className="flex items-center gap-1.5 font-mono text-[11px] text-muted">
            <span className={cx("size-1.5 rounded-full", pick === null ? "bg-amber-500" : "bg-emerald-500")} />
            {pick === null ? "waiting for you" : "answered"}
          </span>
        </div>

        <div className="space-y-4 p-5">
          <p className="text-[15px] leading-6 text-ink">
            What should <code className="rounded bg-paper-2 px-1.5 py-0.5 font-mono text-[13px]">slugify(&apos;Piñata&apos;)</code> return?
          </p>

          <div className="grid gap-2.5 sm:grid-cols-2">
            {OPTIONS.map((o) => {
              const chosen = pick === o.n;
              const isChange = o.n === 2;
              return (
                <button key={o.n} onClick={() => setPick(o.n)} aria-pressed={chosen}
                  className={cx("group rounded-2xl border p-3.5 text-left transition-all",
                    pick === null && "border-line hover:-translate-y-0.5 hover:border-ink hover:shadow-sm",
                    chosen && "border-ink ring-1 ring-ink",
                    pick !== null && !chosen && "border-line opacity-70")}>
                  <span className="block font-mono text-[11px] uppercase tracking-[0.14em] text-muted">Option {o.n}</span>
                  <span className="mt-1 block font-mono text-[15px] text-ink">returns {o.value}</span>
                  <span className={cx("mt-2 block text-xs leading-5 transition-opacity",
                    pick === null ? "text-faint" : isChange ? "text-accent-ink" : "text-emerald-700")}>
                    {pick === null ? "Which version is this? Hidden until you answer." : `${o.source}: ${o.detail}`}
                  </span>
                </button>
              );
            })}
          </div>

          {pick === null && (
            <p className="text-xs leading-5 text-muted">
              The tests accept both. Pick the behaviour you meant.
            </p>
          )}

          {pick === 1 && (
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-red-50 px-2 py-0.5 text-xs font-medium text-red-800 ring-1 ring-inset ring-red-200">
                  Defect found
                </span>
                <span className="text-xs text-muted">Your answer becomes a test. It fails on the change.</span>
              </div>
              <pre className="overflow-x-auto rounded-xl border border-line bg-night p-3.5 font-mono text-[12px] leading-5 text-night-ink">
                <span className="text-night-muted"># Ledger L1: OPTION_1, decided by you</span>{"\n"}
                <span className="text-accent">def</span> test_snag_slugify():{"\n"}
                {"    "}assert slugify(<span className="text-night-string">&apos;Piñata&apos;</span>) == <span className="text-night-string">&apos;pinata&apos;</span>
              </pre>
              <p className="font-mono text-[11px] text-muted">✓ passes on the alternative &nbsp; ✕ fails on the change</p>
            </div>
          )}

          {pick === 2 && (
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800 ring-1 ring-inset ring-emerald-200">
                  Recorded as intended
                </span>
                <span className="text-xs text-muted">Snag pins it, so it can&apos;t change silently later.</span>
              </div>
              <p className="text-xs leading-5 text-muted">
                Most people pick option 1: a slug for &ldquo;Piñata&rdquo; should keep the n. The agent&apos;s change drops it,
                and no test in the repository noticed.
              </p>
            </div>
          )}

          {pick !== null && (
            <button onClick={() => setPick(null)} className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted underline-offset-4 hover:text-ink hover:underline">
              ↺ Try again
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
