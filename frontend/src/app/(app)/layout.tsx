import Link from "next/link";
import type { ReactNode } from "react";
import { GITHUB_URL, Wordmark } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";

/** Layout for the app pages (/app and /check): a slim header over the working area. */
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <header className="sticky top-0 z-40 border-b border-line bg-paper/85 backdrop-blur">
        <div className="mx-auto flex h-14 items-center justify-between gap-4 px-5 sm:px-8 lg:px-10">
          <div className="flex items-baseline gap-3">
            <Wordmark className="text-[1.6rem]" />
            <span className="hidden font-mono text-[11px] uppercase tracking-[0.14em] text-faint sm:inline">
              acceptance check
            </span>
          </div>
          <nav className="flex items-center gap-1 text-sm">
            <Link href="/app" className="rounded-md px-2.5 py-1.5 text-ink-2 hover:bg-paper-2">Checks</Link>
            <a href={GITHUB_URL} className="rounded-md px-2.5 py-1.5 text-ink-2 hover:bg-paper-2">GitHub</a>
            <ThemeToggle className="ml-1" />
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-8">{children}</main>
    </>
  );
}
