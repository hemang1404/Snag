"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useStartCheck } from "@/lib/useStartCheck";
import { buttonClass, Spinner } from "../ui";

/** Starts a bundled scenario and opens its check page. If the API can't be reached, it says so
 * and links to the app instead. */
export function StartButton({ scenario, children, variant = "accent", className }:
  { scenario: string; children: ReactNode; variant?: "accent" | "primary" | "secondary"; className?: string }) {
  const { start, starting, error } = useStartCheck();
  return (
    <span className="inline-flex flex-col items-start gap-1.5">
      <button onClick={() => start(scenario, { scenario_id: scenario })} disabled={starting !== null}
        className={buttonClass(variant, className)}>
        {starting ? <><Spinner className="border-white/40 border-t-white" /> Starting…</> : children}
      </button>
      {error && (
        <span role="alert" className="text-xs text-red-700">
          {error} <Link href="/app" className="underline">Open the app</Link>
        </span>
      )}
    </span>
  );
}
