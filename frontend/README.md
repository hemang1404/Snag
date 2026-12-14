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

- `/`: scenario gallery, a form for a custom diff against a bundled repository, recent checks.
- `/checks/[id]`: one check, live.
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
- All data is fetched in the browser; the check page is a client component inside a `Suspense`
  boundary, so the static shell renders a skeleton (required by Cache Components for runtime params).
- **Blinding:** until the questions are answered, the progress feed shows only how many behaviour
  differences were found, and hides agent tool results and notes, because those say which version
  produced which output. The API hides the same information in the question itself.
