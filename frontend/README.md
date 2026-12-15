# Snag web UI

Next.js 16 (App Router, TypeScript, Tailwind) front end for the Snag API.

```bash
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_URL, default http://127.0.0.1:8000
npm run dev                  # http://localhost:3000
```

The API must be running (`backend/`, `uvicorn snag.api.main:app --port 8000`) and allow this origin
in `SNAG_CORS_ORIGINS` (default `http://localhost:3000`).

## Pages

The site is a static export (`output: "export"`), so it can be served from any static host. Every
page talks to the API from the browser.

- `/`: the landing page. What Snag does, a clickable replay of one real question (scenario 03),
  how it works, the verdicts and what each one doesn't mean, and buttons that start a scenario.
- `/app`: scenario gallery, a form for a custom diff against a bundled repository, recent checks.
- `/check?id=…`: one check, live.
  - **Progress:** the pipeline stages, with every event under the stage it happened in: test runs,
    integrity findings, alternatives tried, and each agent step (thinking, tool call with its
    arguments and result, budget notices, final summary).
  - **Questions:** each question shows two outcomes as "Option 1" and "Option 2", with the choices
    the backend accepts. "Neither" asks for the expected value. Findings that need a person's
    confirmation are answered in the same form.
  - **Report:** the verdict with what it means and does not mean, the integrity findings, the
    decisions with each option's source revealed, the verified tests, the approval dialog, and
    the budget used.
  - **Controls:** Stop while running; Retry or Run again when finished.

## How it works

- `src/lib/useCheck.ts` opens an `EventSource` on `/api/checks/{id}/events`. The server replays the
  whole log, and the browser resumes with `Last-Event-ID` after a dropped connection. Key events
  trigger a refetch of the projected state (`GET /api/checks/{id}`).
- All data is fetched in the browser. The check page reads its id with `useSearchParams` inside a
  `Suspense` boundary, so the exported HTML renders a skeleton until the browser has the id.

## Design

Colours and fonts are Tailwind theme tokens in `src/app/globals.css`: warm paper backgrounds
(`bg-paper`, `bg-surface`), near-black ink (`text-ink`, `text-muted`), hairlines (`border-line`) and
one accent (`text-accent`). Headlines use Instrument Serif (`font-serif`), body text Geist and code
Geist Mono. The landing page (`src/components/landing/`) and the app pages share the components in
`src/components/ui.tsx`, so both follow the same tokens.

Dark mode: each token has a light and a dark value, switched by a `dark` class on `<html>`. The
toggle in the header (`src/components/theme-toggle.tsx`) saves the choice in `localStorage`; with no
saved choice the OS setting decides. A small inline script in the root layout applies the class
before the page paints, so a dark page never flashes light. In dark mode the Tailwind status
shades (emerald, red, amber, violet, sky) are remapped to dark tints in `globals.css`, so badges
and verdict banners adapt without per-component `dark:` classes. Terminal blocks and the closing
band use the `night` tokens, which stay dark in both themes.
- **Blinding:** until the questions are answered, the progress feed shows only how many behaviour
  differences were found, and hides agent tool results and notes, because those say which version
  produced which output. The API hides the same information in the question itself.
