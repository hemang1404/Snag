import Link from "next/link";
import { cx } from "./ui";

export const GITHUB_URL = "https://github.com/hemang1404/Snag";

/** The wordmark: a serif "Snag" with a small orange hook-dot. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <Link href="/" className={cx("group inline-flex items-baseline gap-1 font-serif text-2xl leading-none text-ink", className)}
      aria-label="Snag home">
      Snag
      <span className="size-1.5 translate-y-[-0.05em] rounded-full bg-accent transition-transform group-hover:scale-125" />
    </Link>
  );
}
