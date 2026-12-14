import type { Answer, CheckRequest, CheckView, Health, Scenario } from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, `Can't reach the Snag server at ${API_URL}. Is it running?`);
  }
  const text = await res.text();
  const body = text ? JSON.parse(text) : null;
  if (!res.ok) {
    throw new ApiError(res.status, errorMessage(res.status, body));
  }
  return body as T;
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d: { msg?: string; loc?: unknown[] }) => d.msg ?? JSON.stringify(d)).join("; ");
  }
  return `Request failed (HTTP ${status})`;
}

const post = <T>(path: string, body: unknown = {}) => call<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => call<Health>("/api/health"),
  scenarios: () => call<Scenario[]>("/api/scenarios"),
  repos: () => call<string[]>("/api/repos"),
  recent: () => call<{ id: string; request: CheckRequest; status: string; created_at: string }[]>("/api/checks"),
  start: (req: CheckRequest) => post<{ check_id: string; review_url: string }>("/api/checks", req),
  get: (id: string) => call<CheckView>(`/api/checks/${encodeURIComponent(id)}`),
  answer: (id: string, answers: Answer[], acknowledgements: Record<string, boolean>, actor: string) =>
    post<{ status: string }>(`/api/checks/${encodeURIComponent(id)}/answers`, { answers, acknowledgements, actor }),
  cancel: (id: string) => post<{ status: string }>(`/api/checks/${encodeURIComponent(id)}/cancel`),
  retry: (id: string) => post<{ check_id: string }>(`/api/checks/${encodeURIComponent(id)}/retry`),
  approve: (id: string, actor: string) =>
    post<{ tests_patch: string; approval: { actor: string; at: string } }>(
      `/api/checks/${encodeURIComponent(id)}/approve-tests`, { actor }),
  eventsUrl: (id: string) => `${API_URL}/api/checks/${encodeURIComponent(id)}/events`,
};
