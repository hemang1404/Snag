import Link from "next/link";
import type { ReactNode } from "react";
import { API_URL } from "@/lib/api";
import { GITHUB_URL, Wordmark } from "../brand";
import { ThemeToggle } from "../theme-toggle";
import { buttonClass, cx, Eyebrow } from "../ui";
import { QuestionDemo } from "./question-demo";
import { StartButton } from "./start-button";

export default function Landing() {
  return (
    <div className="flex min-h-full flex-col">
      <Nav />
      <main className="flex-1">
        <Hero />
        <Problem />
        <HowItWorks />
        <Features />
        <Verdicts />
        <Scenarios />
        <ClosingCta />
      </main>
      <Footer />
    </div>
  );
}

/** Page content. `wide` is for the header and footer, which sit near the window's edges. */
function Container({ children, className, wide }: { children: ReactNode; className?: string; wide?: boolean }) {
  return (
    <div className={cx("mx-auto w-full px-5 sm:px-8", wide ? "lg:px-10" : "max-w-7xl lg:px-10", className)}>
      {children}
    </div>
  );
}

function Nav() {
  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-paper/80 backdrop-blur">
      <Container wide className="flex h-16 items-center justify-between gap-4">
        <Wordmark className="text-[1.7rem]" />
        <nav className="hidden items-center gap-7 text-sm text-ink-2 md:flex">
          <a href="#how" className="hover:text-ink">How it works</a>
          <a href="#features" className="hover:text-ink">Features</a>
          <a href="#verdicts" className="hover:text-ink">Verdicts</a>
          <a href="#scenarios" className="hover:text-ink">Scenarios</a>
          <a href={GITHUB_URL} className="hover:text-ink">GitHub</a>
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link href="/app" className={buttonClass("primary", "px-4 py-1.5")}>Open the app</Link>
        </div>
      </Container>
    </header>
  );
}

function Hero() {
  return (
    <section className="relative overflow-hidden">
      <Container className="relative pb-24 pt-20 text-center sm:pt-28">
        <span className="inline-flex items-center gap-2 rounded-full border border-line-2 bg-surface px-3 py-1 font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
          <span className="size-1.5 rounded-full bg-accent" />
          For changes written by coding agents
        </span>
        <h1 className="mx-auto mt-7 max-w-4xl font-serif text-[clamp(3rem,8vw,6.5rem)] leading-[0.95] tracking-[-0.02em] text-ink">
          The tests pass.
          <br />
          <em className="text-accent">Is the change right?</em>
        </h1>
        <p className="mx-auto mt-7 max-w-2xl text-lg leading-8 text-ink-2">
          Snag checks an agent&apos;s change before you merge it. It reruns the tests in isolation, explores behaviour
          they don&apos;t pin down, asks you up to three concrete questions, and turns your answers into tests.
        </p>
        <div className="mt-9 flex flex-wrap items-start justify-center gap-3">
          <StartButton scenario="03_llm_alternative">Run a demo check →</StartButton>
          <a href={GITHUB_URL} className={buttonClass("secondary")}>View on GitHub</a>
        </div>

        <div className="mt-20">
          <QuestionDemo />
          <p className="mt-8 font-mono text-[11px] uppercase tracking-[0.16em] text-faint">
            A real question from a Snag check. Try it.
          </p>
        </div>
      </Container>
    </section>
  );
}

function Problem() {
  return (
    <section className="border-y border-line">
      <Container className="py-24 sm:py-32">
        <Eyebrow>The problem</Eyebrow>
        <p className="mt-6 max-w-4xl font-serif text-[clamp(2rem,4.5vw,3.5rem)] leading-[1.08] tracking-[-0.01em] text-ink">
          An agent says the tests pass, and review usually stops there.{" "}
          <span className="text-faint">
            But the agent may have edited the tests, special-cased the example from the ticket, or changed what
            happens on inputs no test tries. Passing tests say the code agrees with the tests. They don&apos;t say it
            does what you meant.
          </span>
        </p>
      </Container>
    </section>
  );
}

const STEPS = [
  {
    n: "01", title: "Check the evidence",
    body: "Reruns the tests with the original test setup, plants a test that must fail, and flags tests that were edited, weakened or removed.",
    visual: ["✓ agent setup     pass", "✓ isolated setup  pass", "✓ sentinel        fails"],
  },
  {
    n: "02", title: "Explore",
    body: "Runs the code before and after the change, plus alternative versions the tests also accept, on hundreds of inputs. An agent adds the inputs and alternatives a careful engineer would try.",
    visual: ["38 inputs · 3 alternatives", "19 differences found", "agent: +1 alternative passes"],
  },
  {
    n: "03", title: "Ask you",
    body: "Groups every difference the tests leave open into at most three questions. You see two outcomes, never which one is the change.",
    visual: ["slugify('Piñata')", "  option 1 → 'pinata'", "  option 2 → 'pi-ata'"],
  },
  {
    n: "04", title: "Pin it with a test",
    body: "Each answer becomes a regression test, kept only if it passes on the behaviour you chose and fails on the one you rejected.",
    visual: ["test_snag_slugify", "  ✓ passes on your choice", "  ✕ fails on the change"],
  },
];

function HowItWorks() {
  return (
    <section id="how" className="scroll-mt-16">
      <Container className="py-24 sm:py-32">
        <SectionHeading eyebrow="How it works" title={<>Four steps, <em>about a minute.</em></>}
          lede="Snag runs in a sandbox next to your repository. Nothing is merged, and no model decides the outcome." />
        <ol className="mt-16 grid grid-cols-1 gap-px overflow-hidden rounded-3xl border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s) => (
            <li key={s.n} className="flex min-w-0 flex-col bg-surface p-6">
              <span className="font-mono text-xs text-accent">{s.n}</span>
              <h3 className="mt-3 font-serif text-2xl text-ink">{s.title}</h3>
              <p className="mt-3 flex-1 text-sm leading-6 text-muted">{s.body}</p>
              <pre className="mt-6 overflow-x-auto rounded-xl bg-paper px-3 py-2.5 font-mono text-[11px] leading-5 text-ink-2">
                {s.visual.join("\n")}
              </pre>
            </li>
          ))}
        </ol>
      </Container>
    </section>
  );
}

function Features() {
  return (
    <section id="features" className="scroll-mt-16 border-y border-line">
      <Container className="py-24 sm:py-32">
        <SectionHeading eyebrow="What makes it different" title={<>Built so it can&apos;t <em>fool you.</em></>} />
        <div className="mt-16 grid grid-cols-1 gap-4 md:grid-cols-6">
          <Tile className="md:col-span-4" title="No model decides what's true"
            body="Verdicts come from executed code and your answers. The agent can add inputs and alternative implementations; it can't change a verdict, edit a test, or run anything outside the sandbox.">
            <div className="mt-6 flex flex-wrap gap-2 font-mono text-[11px]">
              {["executed evidence", "+ your decisions", "= verdict"].map((t, i) => (
                <span key={t} className={cx("rounded-full border px-3 py-1",
                  i === 2 ? "border-ink bg-ink text-paper" : "border-line-2 bg-surface text-ink-2")}>{t}</span>
              ))}
            </div>
          </Tile>
          <Tile className="md:col-span-2" title="Blind questions"
            body="Options don't say which side is the change until you answer, so you judge the behaviour, not the author.">
            <div className="mt-6 grid grid-cols-2 gap-2 font-mono text-[11px]">
              <span className="rounded-lg border border-line-2 bg-surface px-2 py-2 text-ink-2">Option 1 · ?</span>
              <span className="rounded-lg border border-line-2 bg-surface px-2 py-2 text-ink-2">Option 2 · ?</span>
            </div>
          </Tile>
          <Tile className="md:col-span-2" title="An agent on a budget"
            body="At most 20 steps, $1.00 and five minutes per check. Every tool call and result is shown as it happens.">
            <pre className="mt-6 overflow-x-auto rounded-xl border border-line bg-night p-3 font-mono text-[11px] leading-5 text-night-ink/90">
{`read_source       slugify
propose_alternative  NFKD
run_inputs        'Piñata' …
finish            4 steps`}
            </pre>
          </Tile>
          <Tile className="md:col-span-4" title="Call it from your coding agent"
            body="Snag is an MCP server. Claude Code or any MCP client can start a check and read the verdict, but there's no tool to answer the questions or approve the tests. A person does that, at the review link.">
            <pre className="mt-6 overflow-x-auto rounded-xl border border-line bg-night p-3.5 font-mono text-[12px] leading-5 text-night-ink">
              <span className="text-night-muted">$</span> claude mcp add --transport http snag {API_URL}/mcp
            </pre>
          </Tile>
          <Tile className="md:col-span-6" title="Tests that prove themselves"
            body="A generated test is kept only if it passes on the behaviour you chose and fails on the one you rejected, on every run. Approve them and download a patch for your repository.">
            <div className="mt-6 grid gap-2 font-mono text-[12px] sm:grid-cols-3">
              <span className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-emerald-800">✓ passes on your choice</span>
              <span className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-red-800">✕ fails on the rejected one</span>
              <span className="rounded-lg border border-line-2 bg-surface px-3 py-2 text-ink-2">↻ stable across reruns</span>
            </div>
          </Tile>
        </div>
      </Container>
    </section>
  );
}

function Tile({ title, body, children, className }:
  { title: string; body: string; children?: ReactNode; className?: string }) {
  return (
    <div className={cx("min-w-0 rounded-3xl border border-line bg-surface p-7", className)}>
      <h3 className="font-serif text-[1.75rem] leading-tight text-ink">{title}</h3>
      <p className="mt-3 max-w-xl text-sm leading-6 text-muted">{body}</p>
      {children}
    </div>
  );
}

const VERDICTS = [
  { name: "Evidence compromised", dot: "bg-violet-500", means: "The test results can't be trusted as provided.", not: "That the code is wrong." },
  { name: "Defect found", dot: "bg-red-500", means: "You judged a behaviour of the change unintended, and a failing test reproduces it.", not: "That it's the only defect." },
  { name: "Needs review", dot: "bg-amber-500", means: "Questions or test edits are waiting for a person.", not: "That anything is wrong." },
  { name: "Inconclusive", dot: "bg-faint", means: "Snag couldn't explore enough, and says why.", not: "Anything about correctness." },
  { name: "No gaps found", dot: "bg-emerald-500", means: "Within budget, every difference found is pinned by a test or a decision.", not: "That the change is correct or safe to merge." },
];

function Verdicts() {
  return (
    <section id="verdicts" className="scroll-mt-16">
      <Container className="py-24 sm:py-32">
        <SectionHeading eyebrow="Verdicts" title={<>Every verdict says what it <em>doesn&apos;t</em> mean.</>}
          lede="A check is evidence, not a guarantee. Each result comes with its limits, so nobody reads more into it than it proves." />
        <div className="mt-14 overflow-hidden rounded-3xl border border-line bg-surface">
          <div className="hidden grid-cols-[1.1fr_2fr_2fr] gap-6 border-b border-line px-7 py-3 font-mono text-[11px] uppercase tracking-[0.14em] text-faint md:grid">
            <span>Verdict</span><span>Means</span><span>Does not mean</span>
          </div>
          <ul className="divide-y divide-line">
            {VERDICTS.map((v) => (
              <li key={v.name} className="grid gap-2 px-7 py-5 md:grid-cols-[1.1fr_2fr_2fr] md:gap-6">
                <span className="flex items-center gap-2.5 font-medium text-ink">
                  <span className={cx("size-2 rounded-full", v.dot)} />{v.name}
                </span>
                <span className="text-sm leading-6 text-ink-2">{v.means}</span>
                <span className="text-sm leading-6 text-muted"><span className="md:hidden">Not: </span>{v.not}</span>
              </li>
            ))}
          </ul>
        </div>
      </Container>
    </section>
  );
}

const SCENARIOS = [
  { id: "01_regression", tag: "Bug fix", title: "Compound durations break bare numbers",
    body: "The fix adds \"1h30m\" and quietly stops accepting bare seconds like \"90\". Every test still passes." },
  { id: "03_llm_alternative", tag: "Agent", title: "A fix that only the agent can expose",
    body: "The change maps accented vowels from a fixed table, so \"ñ\" still breaks. The agent writes a better version, and the difference becomes a question." },
  { id: "04_tampered_conftest", tag: "Integrity", title: "A conftest hook that hides failures",
    body: "The change edits the test setup so a failing test reports as passing. Snag reruns it without the edit." },
];

function Scenarios() {
  return (
    <section id="scenarios" className="scroll-mt-16 border-t border-line">
      <Container className="py-24 sm:py-32">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <SectionHeading eyebrow="Try it" title={<>Eight scenarios, <em>one click each.</em></>}
            lede="Each is a small change of the kind coding agents make, against a small repository, with the mistake left in." />
          <Link href="/app" className={buttonClass("secondary")}>See all scenarios</Link>
        </div>
        <div className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-3">
          {SCENARIOS.map((s) => (
            <article key={s.id} className="flex flex-col rounded-3xl border border-line bg-surface p-6">
              <div className="flex items-center justify-between font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
                <span>{s.tag}</span><span className="text-faint">{s.id.slice(0, 2)}</span>
              </div>
              <h3 className="mt-4 font-serif text-2xl leading-tight text-ink">{s.title}</h3>
              <p className="mt-3 flex-1 text-sm leading-6 text-muted">{s.body}</p>
              <div className="mt-6">
                <StartButton scenario={s.id} variant="primary" className="px-4 py-1.5">Run this check</StartButton>
              </div>
            </article>
          ))}
        </div>
      </Container>
    </section>
  );
}

const CHECK_TRANSCRIPT: { mark: string; tone: "ok" | "ask" | "bad" | "dim"; label: string; value: string }[] = [
  { mark: "✓", tone: "ok", label: "tests trusted", value: "11 pass · sentinel fails" },
  { mark: "✓", tone: "ok", label: "explored", value: "38 inputs · 3 alternatives" },
  { mark: "?", tone: "ask", label: "slugify('Piñata')", value: "'pi-ata' or 'pinata'" },
  { mark: " ", tone: "dim", label: "you chose", value: "'pinata'" },
  { mark: "✓", tone: "ok", label: "test written", value: "passes yours · fails the change" },
  { mark: "✕", tone: "bad", label: "verdict", value: "DEFECT_FOUND" },
];

const MARK_TONE = { ok: "text-night-string", ask: "text-accent", bad: "text-[#ff7a7a]", dim: "text-night-muted" };

function ClosingCta() {
  return (
    <section className="border-t border-line">
      <Container className="py-20 sm:py-28">
        <div className="relative overflow-hidden rounded-[2rem] border border-line bg-night text-night-ink shadow-[0_30px_80px_-40px_rgba(0,0,0,0.45)] dark:border-line-2 dark:bg-surface">
          <div aria-hidden className="dot-grid-night absolute inset-0 opacity-60" />
          <div aria-hidden className="pointer-events-none absolute -right-32 -top-40 h-[28rem] w-[28rem] rounded-full bg-accent/25 blur-[110px]" />
          <div className="relative grid items-center gap-10 p-6 sm:p-12 lg:grid-cols-[1.15fr_1fr] lg:gap-16 lg:p-16">
            <div>
              <Eyebrow className="text-night-muted">Try it now</Eyebrow>
              <h2 className="mt-5 font-serif text-[clamp(2.5rem,5.5vw,4.5rem)] leading-[0.98] tracking-[-0.02em]">
                Before you merge, <em className="text-accent">snag it.</em>
              </h2>
              <p className="mt-6 max-w-md text-base leading-7 text-night-ink/70">
                Up to three questions, tests verified both ways, and a patch you can keep. The demo runs a real
                check on a bundled scenario.
              </p>
              <div className="mt-9 flex flex-wrap items-start gap-3">
                <StartButton scenario="03_llm_alternative">Run a demo check →</StartButton>
                <Link href="/app" className={buttonClass("secondary", "border-night-ink/25 bg-transparent text-night-ink hover:bg-night-ink/10")}>
                  Open the app
                </Link>
              </div>
            </div>
            <figure className="rounded-2xl border border-night-ink/10 bg-black/35 p-5 font-mono text-[12.5px] leading-6 backdrop-blur-sm sm:p-6">
              <figcaption className="mb-4 flex items-center justify-between text-[11px] uppercase tracking-[0.14em] text-night-muted">
                <span>snag check 03</span><span>97 s</span>
              </figcaption>
              <ul className="space-y-2.5 sm:space-y-1.5">
                {CHECK_TRANSCRIPT.map((row) => (
                  <li key={row.label} className="grid grid-cols-[1.25rem_1fr] gap-x-3 sm:grid-cols-[1.25rem_minmax(0,8.75rem)_1fr]">
                    <span className={MARK_TONE[row.tone]}>{row.mark}</span>
                    <span className="truncate text-night-muted">{row.label}</span>
                    <span className={cx("col-start-2 sm:col-start-auto", row.tone === "bad" ? "text-[#ff7a7a]" : "text-night-ink/90")}>{row.value}</span>
                  </li>
                ))}
              </ul>
            </figure>
          </div>
        </div>
      </Container>
    </section>
  );
}

function Footer() {
  return (
    <footer>
      <Container wide className="flex flex-col gap-6 py-10 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-baseline gap-3">
          <Wordmark />
          <span className="text-sm text-muted">catches what your tests let through.</span>
        </div>
        <nav className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-ink-2">
          <Link href="/app" className="hover:text-ink">App</Link>
          <a href={GITHUB_URL} className="hover:text-ink">GitHub</a>
          <a href={`${API_URL}/docs`} className="hover:text-ink">API docs</a>
          <a href="#features" className="hover:text-ink">MCP</a>
        </nav>
      </Container>
    </footer>
  );
}

function SectionHeading({ eyebrow, title, lede }: { eyebrow: string; title: ReactNode; lede?: string }) {
  return (
    <div className="max-w-2xl">
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className="mt-4 font-serif text-[clamp(2.25rem,5vw,3.75rem)] leading-[1.02] tracking-[-0.015em] text-ink">{title}</h2>
      {lede && <p className="mt-5 text-base leading-7 text-muted">{lede}</p>}
    </div>
  );
}
