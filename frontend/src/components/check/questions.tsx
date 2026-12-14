"use client";

import { useState, useSyncExternalStore } from "react";
import { api, ApiError } from "@/lib/api";
import { describeObs, sideName } from "@/lib/format";
import type { Answer, AnswerChoice, CheckState, Observation, Question } from "@/lib/types";
import { Badge, Button, Card, Code, ErrorBox, cx } from "../ui";

const CHOICES: { value: AnswerChoice; label: string; hint?: string }[] = [
  { value: "OPTION_1", label: "Option 1 is right" },
  { value: "OPTION_2", label: "Option 2 is right" },
  { value: "BOTH_ACCEPTABLE", label: "Both are fine", hint: "no test is written" },
  { value: "NEITHER", label: "Neither", hint: "say what it should do" },
  { value: "INPUT_INVALID", label: "Not a valid input", hint: "callers never pass this" },
  { value: "NOT_SURE", label: "Not sure" },
];

// The reviewer's name, kept in localStorage so it survives reloads and is shared by the
// question form and the approval dialog.
const actorListeners = new Set<() => void>();
const ACTOR_KEY = "snag.actor";
const DEFAULT_ACTOR = "web user";

function subscribeActor(fn: () => void) {
  actorListeners.add(fn);
  return () => actorListeners.delete(fn);
}

export function useActor(): [string, (s: string) => void] {
  const actor = useSyncExternalStore(subscribeActor,
    () => window.localStorage.getItem(ACTOR_KEY) ?? DEFAULT_ACTOR,
    () => DEFAULT_ACTOR);
  return [actor, (s: string) => {
    window.localStorage.setItem(ACTOR_KEY, s);
    actorListeners.forEach((fn) => fn());
  }];
}

/** The human step: answer the questions and confirm findings that need it. */
export function Questions({ state, checkId, onSubmitted }:
  { state: CheckState; checkId: string; onSubmitted: () => void }) {
  const [choices, setChoices] = useState<Record<string, AnswerChoice>>({});
  const [expected, setExpected] = useState<Record<string, string>>({});
  const [acks, setAcks] = useState<Record<string, boolean>>({});
  const [actor, setActor] = useActor();
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const openAcks = state.integrity.filter((f) => state.open_acknowledgements.includes(f.id));
  const missing = state.questions.filter((q) => !choices[q.id] || (choices[q.id] === "NEITHER" && !expected[q.id]?.trim()));
  const ready = missing.length === 0 && openAcks.every((f) => f.id in acks) && actor.trim();

  const submit = async () => {
    setSending(true);
    setError(null);
    const answers: Answer[] = state.questions.map((q) => ({
      question_id: q.id, choice: choices[q.id],
      expected: choices[q.id] === "NEITHER" ? expected[q.id].trim() : null,
    }));
    try {
      await api.answer(checkId, answers, acks, actor.trim());
      onSubmitted();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
      setSending(false);
    }
  };

  return (
    <Card title={state.questions.length ? `Snag has ${state.questions.length} question(s) for you` : "Confirm before Snag continues"}>
      <div className="space-y-6">
        {state.questions.length > 0 && (
          <p className="text-sm leading-6 text-zinc-600">
            For each input, two versions of the code behave differently and the tests accept both. Which behaviour is
            right? Snag doesn&apos;t say which option is the change being checked until you have answered.
          </p>
        )}
        {state.questions.map((q, i) => (
          <QuestionCard key={q.id} n={i + 1} q={q} choice={choices[q.id]} expected={expected[q.id] ?? ""}
            onChoice={(c) => setChoices({ ...choices, [q.id]: c })}
            onExpected={(v) => setExpected({ ...expected, [q.id]: v })} />
        ))}
        {openAcks.map((f) => (
          <div key={f.id} className="space-y-2 rounded-md border border-amber-200 bg-amber-50/60 p-3">
            <p className="text-sm font-medium text-zinc-900">{f.title}</p>
            <p className="text-sm text-zinc-700">{f.detail}</p>
            <div className="flex gap-2">
              <Button variant={acks[f.id] === true ? "primary" : "secondary"} onClick={() => setAcks({ ...acks, [f.id]: true })}>
                This is intended
              </Button>
              <Button variant={acks[f.id] === false ? "primary" : "secondary"} onClick={() => setAcks({ ...acks, [f.id]: false })}>
                Not intended
              </Button>
            </div>
          </div>
        ))}
        {error && <ErrorBox>{error}</ErrorBox>}
        <div className="flex flex-wrap items-end justify-between gap-3 border-t border-zinc-100 pt-4">
          <label className="text-sm">
            <span className="mb-1 block text-zinc-600">Your name (recorded with each decision)</span>
            <input value={actor} onChange={(e) => setActor(e.target.value)} maxLength={80}
              className="w-56 rounded-md border border-zinc-300 px-2 py-1.5 text-sm" />
          </label>
          <Button onClick={submit} disabled={!ready || sending}>{sending ? "Sending…" : "Submit answers"}</Button>
        </div>
      </div>
    </Card>
  );
}

function QuestionCard({ n, q, choice, expected, onChoice, onExpected }: {
  n: number; q: Question; choice?: AnswerChoice; expected: string;
  onChoice: (c: AnswerChoice) => void; onExpected: (v: string) => void;
}) {
  return (
    <fieldset className="space-y-3">
      <legend className="text-sm text-zinc-500">Question {n}</legend>
      <p className="text-sm">What should <Code>{q.call}</Code> do?</p>
      <div className="grid gap-2 sm:grid-cols-2">
        <OptionBox label="Option 1" o={q.option_1} picked={choice === "OPTION_1"} />
        <OptionBox label="Option 2" o={q.option_2} picked={choice === "OPTION_2"} />
      </div>
      <div className="flex flex-wrap gap-1.5" role="radiogroup">
        {CHOICES.map((c) => (
          <button key={c.value} role="radio" aria-checked={choice === c.value} onClick={() => onChoice(c.value)}
            title={c.hint}
            className={cx("rounded-md border px-2.5 py-1 text-sm",
              choice === c.value ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-50")}>
            {c.label}
          </button>
        ))}
      </div>
      {choice === "NEITHER" && (
        <label className="block text-sm">
          <span className="mb-1 block text-zinc-600">
            What should it do? A Python value (e.g. <Code>90</Code> or <Code>&apos;a-b&apos;</Code>) or <Code>raises:ValueError</Code>
          </span>
          <input value={expected} onChange={(e) => onExpected(e.target.value)} spellCheck={false}
            className="w-full rounded-md border border-zinc-300 px-2 py-1.5 font-mono text-sm" />
        </label>
      )}
      {q.cluster_size > 1 && (
        <p className="text-xs text-zinc-500">This input stands for {q.cluster_size} similar differences.</p>
      )}
    </fieldset>
  );
}

function OptionBox({ label, o, picked }: { label: string; o: Observation; picked: boolean }) {
  return (
    <div className={cx("rounded-md border p-3", picked ? "border-zinc-900 ring-1 ring-zinc-900" : "border-zinc-200")}>
      <div className="mb-1 text-xs font-medium text-zinc-500">{label}</div>
      <div className="break-words font-mono text-sm text-zinc-900">{describeObs(o)}</div>
      {o.stdout ? <div className="mt-1 font-mono text-xs text-zinc-500">prints {JSON.stringify(o.stdout)}</div> : null}
    </div>
  );
}

/** After answering: what each option was, and what the person chose. */
export function AnsweredQuestions({ state }: { state: CheckState }) {
  if (state.ledger.length === 0) return null;
  return (
    <Card title="Your decisions">
      <ul className="space-y-4">
        {state.ledger.map((e) => {
          const q = state.questions.find((x) => x.id === e.question_id);
          if (!q) return null;
          const picked = CHOICES.find((c) => c.value === e.answer.choice)?.label;
          return (
            <li key={e.id} className="space-y-1 text-sm">
              <p><Code>{q.call}</Code> <Badge className="ml-1">{picked}</Badge>
                {e.answer.expected && <span className="ml-1 font-mono text-xs">expected {e.answer.expected}</span>}</p>
              <p className="text-zinc-600">Option 1 ({describeObs(q.option_1)}) was {q.option_1_side ? sideName(q.option_1_side, state.alternatives) : "?"}.</p>
              <p className="text-zinc-600">Option 2 ({describeObs(q.option_2)}) was {q.option_2_side ? sideName(q.option_2_side, state.alternatives) : "?"}.</p>
              <p className="text-xs text-zinc-400">Decided by {e.actor}</p>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
