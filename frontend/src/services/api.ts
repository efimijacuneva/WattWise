// Thin typed client for the WattWise REST API. All requests go to the same origin under /api:
// the Vite dev server and the production nginx both proxy that path to FastAPI.

import type {
  ApiErrorBody,
  AnomalyReport,
  AssistantAnswer,
  Dashboard,
  Health,
  Insight,
  MarketComparison,
  Meta,
  PriceAnalysis,
  PriceForecast,
  SolarAnalysis,
  Sources,
} from "../types/api";

const BASE_URL = "/api";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>[];

  constructor(status: number, code: string, message: string, details: Record<string, unknown>[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type QueryValue = string | number | boolean | null | undefined;
type Query = Record<string, QueryValue>;

function buildUrl(path: string, query?: Query): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const qs = params.toString();
  return `${BASE_URL}${path}${qs ? `?${qs}` : ""}`;
}

interface RequestOptions {
  method?: "GET" | "POST";
  query?: Query;
  json?: unknown;
  signal?: AbortSignal;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method: options.method ?? "GET",
      headers,
      body,
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "network_error", "Cannot reach the WattWise API. Is the backend running?");
  }

  const text = await response.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const error = (payload as Partial<ApiErrorBody> | null)?.error;
    throw new ApiError(
      response.status,
      error?.code ?? "http_error",
      error?.message ??
        (response.status >= 500
          ? "The API is unavailable or returned an unexpected error."
          : `Request failed with status ${response.status}.`),
      error?.details ?? [],
    );
  }
  return payload as T;
}

export interface DateRange {
  start?: string;
  end?: string;
}

export const api = {
  health: (signal?: AbortSignal) => request<Health>("/health", { signal }),
  meta: (signal?: AbortSignal) => request<Meta>("/meta", { signal }),
  dashboard: (market: string, signal?: AbortSignal) =>
    request<Dashboard>("/dashboard", { query: { market }, signal }),
  insight: (market: string, signal?: AbortSignal) =>
    request<Insight>("/insight", { query: { market }, signal }),
  analysis: (market: string, range: DateRange, signal?: AbortSignal) =>
    request<PriceAnalysis>("/prices/analysis", { query: { market, ...range }, signal }),
  compare: (markets: string[], reference: string, range: DateRange, signal?: AbortSignal) =>
    request<MarketComparison>("/prices/compare", {
      query: { markets: markets.join(","), reference, ...range },
      signal,
    }),
  anomalies: (market: string, range: DateRange, signal?: AbortSignal) =>
    request<AnomalyReport>("/anomalies", { query: { market, ...range }, signal }),
  forecast: (
    market: string,
    q: { as_of?: string; horizon_days?: number },
    signal?: AbortSignal,
  ) => request<PriceForecast>("/forecast", { query: { market, ...q }, signal }),
  solar: (plant: string | null, range: DateRange, signal?: AbortSignal) =>
    request<SolarAnalysis>("/solar", { query: { plant, ...range }, signal }),
  sources: (signal?: AbortSignal) => request<Sources>("/sources", { signal }),
  ask: (body: { question: string; market?: string }) =>
    request<AssistantAnswer>("/assistant/ask", { method: "POST", json: body }),
};
