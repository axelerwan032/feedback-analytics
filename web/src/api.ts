/**
 * Accès à l'API locale. Une seule origine en production (FastAPI sert le build),
 * un proxy Vite en développement : aucune URL à configurer.
 */

export type Sentiment = "positive" | "negative" | "neutral" | "mixed";

export interface Overview {
  period_days: number;
  totals: { feedback: number; analyzed: number; pending: number; failed: number };
  sentiment: Record<Sentiment, number>;
  satisfaction_score: number | null;
  other_ratio: number | null;
  top_negative_topics: TopicHit[];
  top_positive_topics: TopicHit[];
  routing: { llm: number; heuristic: number; fallbacks: number };
}

export interface TopicHit {
  key: string;
  label: string;
  count: number;
  negative_ratio: number;
}

export interface Point {
  day: string;
  volume: number;
  avg_score: number | null;
}

export interface Topic {
  key: string;
  label: string;
  family: string | null;
  description: string | null;
  count: number;
  avg_score: number | null;
  negative_ratio: number | null;
}

export interface FeedbackRow {
  id: number;
  external_id: string | null;
  source: string;
  content: string;
  language: string | null;
  rating: number | null;
  created_at: string;
  status: string;
  attempts: number;
  last_error: string | null;
  sentiment: Sentiment | null;
  sentiment_score: number | null;
  topic_key: string | null;
  topic_label: string | null;
  topic_confidence: number | null;
  urgency: string | null;
  summary: string | null;
  predicted_by: string | null;
  model: string | null;
  prompt_version: string | null;
  history?: AnalysisRow[];
}

export interface AnalysisRow {
  run_no: number;
  sentiment: Sentiment;
  sentiment_score: number;
  topic_key: string;
  urgency: string | null;
  summary: string | null;
  predicted_by: string;
  model: string;
  prompt_version: string;
  is_current: number;
  created_at: string;
}

export interface Provider {
  id: number;
  kind: string;
  label: string;
  base_url: string | null;
  model: string;
  masked_key: string | null;
  status: string;
  last_check_at: string | null;
  last_error: string | null;
  is_default: number;
  created_at: string;
}

export interface Health {
  api: string;
  version: string;
  db: string;
  queue: { pending: number; failed: number; total: number };
  worker: { alive: boolean; last_seen: string | null };
  catalog: { topics: number; providers: number };
}

export interface ProviderTest {
  id: number;
  status: string;
  latency_ms: number;
  error: string | null;
  sample: { sentiment: string; topic_key: string; urgency: string; summary: string } | null;
}

export interface ImportReport {
  read: number;
  accepted: number;
  deduplicated: number;
  rejected: number;
  errors: { line: number; reason: string }[];
  delimiter: string;
}

const KEY_STORAGE = "fa_api_key";

export function getApiKey(): string {
  return localStorage.getItem(KEY_STORAGE) ?? "dev-key";
}

export function setApiKey(value: string): void {
  localStorage.setItem(KEY_STORAGE, value);
}

async function fail(response: Response): Promise<never> {
  let message = `Erreur ${response.status}`;
  try {
    const body = (await response.json()) as { error?: { message?: string } };
    message = body.error?.message ?? message;
  } catch {
    /* réponse non JSON : on garde le code HTTP */
  }
  throw new Error(message);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("X-API-Key", getApiKey());
  if (init?.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) await fail(response);
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Health>("/v1/health"),
  overview: (days: number) => request<Overview>(`/v1/analytics/overview?days=${days}`),
  timeseries: (days: number) =>
    request<{ points: Point[] }>(`/v1/analytics/timeseries?days=${days}`),
  topics: () => request<{ items: Topic[] }>("/v1/topics"),
  feedback: (params: Record<string, string | number | undefined>) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== "") query.set(key, String(value));
    }
    return request<{ total: number; items: FeedbackRow[] }>(`/v1/feedback?${query}`);
  },
  detail: (id: number) => request<FeedbackRow>(`/v1/feedback/${id}`),
  reanalyze: (id: number) =>
    request<{ id: number; status: string }>(`/v1/feedback/${id}/reanalyze`, { method: "POST" }),
  providers: () => request<{ items: Provider[] }>("/v1/providers"),
  createProvider: (body: Record<string, unknown>) =>
    request<Provider>("/v1/providers", { method: "POST", body: JSON.stringify(body) }),
  testProvider: (id: number) =>
    request<ProviderTest>(`/v1/providers/${id}/test`, { method: "POST" }),
  setDefaultProvider: (id: number) =>
    request<{ id: number }>(`/v1/providers/${id}/default`, { method: "POST" }),
  deleteProvider: (id: number) =>
    request<{ id: number }>(`/v1/providers/${id}`, { method: "DELETE" }),

  /** Le fichier part tel quel en corps de requête : pas d'encodage multipart. */
  importCsv: async (file: File): Promise<ImportReport> => {
    const response = await fetch("/v1/import/csv", {
      method: "POST",
      headers: { "Content-Type": "text/csv", "X-API-Key": getApiKey() },
      body: file,
    });
    if (!response.ok) await fail(response);
    return (await response.json()) as ImportReport;
  },

  exportCsvUrl: () => "/v1/export/feedback.csv",
};

export const sentimentLabels: Record<Sentiment, string> = {
  positive: "Positif",
  neutral: "Neutre",
  negative: "Négatif",
  mixed: "Mitigé",
};

export const sentimentColors: Record<Sentiment, string> = {
  positive: "var(--color-teal)",
  neutral: "var(--color-paper-dim)",
  negative: "var(--color-flame)",
  mixed: "var(--color-amber)",
};

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("fr-FR", { day: "2-digit", month: "short" });
}

export function percent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "·";
  return `${Math.round(value * 100)} %`;
}
