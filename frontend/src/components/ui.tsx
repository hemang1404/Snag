import type { ButtonHTMLAttributes, ReactNode } from "react";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

type Variant = "primary" | "accent" | "secondary" | "danger" | "ghost";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-ink text-paper hover:bg-ink-2 disabled:bg-faint",
  accent: "bg-accent text-white hover:bg-accent-ink disabled:bg-faint",
  secondary: "border border-line-2 bg-surface text-ink hover:bg-paper-2 disabled:text-faint",
  danger: "border border-red-300 bg-surface text-red-700 hover:bg-red-50 disabled:text-red-300",
  ghost: "text-ink-2 hover:bg-paper-2",
};

export const buttonClass = (variant: Variant = "primary", className?: string) =>
  cx("inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-full px-4 py-2 text-sm font-medium",
    "transition-colors disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-offset-2",
    "focus-visible:outline-ink", VARIANTS[variant], className);

export function Button({ variant = "primary", className, ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button {...props} className={buttonClass(variant, className)} />;
}

export function Card({ title, action, children, className }:
  { title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx("rounded-2xl border border-line bg-surface shadow-[0_1px_0_rgb(26_24_20/0.03)]", className)}>
      {(title || action) && (
        <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {action}
        </header>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

/** Small uppercase mono label used above headings and in lists. */
export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p className={cx("font-mono text-[11px] font-medium uppercase tracking-[0.16em] text-muted", className)}>{children}</p>
  );
}

export type Tone = "neutral" | "green" | "red" | "amber" | "violet" | "blue";

const TONES: Record<Tone, string> = {
  neutral: "bg-paper-2 text-ink-2 ring-line-2",
  green: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  red: "bg-red-50 text-red-800 ring-red-200",
  amber: "bg-amber-50 text-amber-900 ring-amber-200",
  violet: "bg-violet-50 text-violet-800 ring-violet-200",
  blue: "bg-sky-50 text-sky-800 ring-sky-200",
};

export function Badge({ tone = "neutral", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={cx("inline-flex items-center rounded-md px-1.5 py-0.5 text-xs font-medium ring-1 ring-inset",
      TONES[tone], className)}>
      {children}
    </span>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={cx("inline-block size-3.5 animate-spin rounded-full border-2 border-line-2 border-t-ink", className)}
    />
  );
}

export function Code({ children, className }: { children: ReactNode; className?: string }) {
  return <code className={cx("rounded bg-paper-2 px-1 py-0.5 font-mono text-[0.85em] text-ink", className)}>{children}</code>;
}

export function Pre({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <pre className={cx("overflow-x-auto rounded-xl border border-line bg-paper p-3 font-mono text-xs leading-5 text-ink-2",
      className)}>
      {children}
    </pre>
  );
}

export function ErrorBox({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div role="alert" className="flex items-start justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800">
      <div>{children}</div>
      {action}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("animate-pulse rounded-2xl bg-paper-2", className)} />;
}
