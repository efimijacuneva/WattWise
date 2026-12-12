import { useQuery } from "@tanstack/react-query";

import { api, type DateRange } from "../services/api";

// The dataset is static, so results never go stale while the page is open.
const STATIC = { staleTime: Infinity } as const;

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => api.health(signal),
    refetchInterval: 30_000,
    retry: false,
  });
}

export function useMeta() {
  return useQuery({ queryKey: ["meta"], queryFn: ({ signal }) => api.meta(signal), ...STATIC });
}

export function useDashboard(market: string) {
  return useQuery({
    queryKey: ["dashboard", market],
    queryFn: ({ signal }) => api.dashboard(market, signal),
    ...STATIC,
  });
}

export function useInsight(market: string) {
  return useQuery({
    queryKey: ["insight", market],
    queryFn: ({ signal }) => api.insight(market, signal),
    staleTime: 5 * 60 * 1000,
  });
}

/** Keeps the previous result on screen (dimmed) while a new period of the same market loads. */
function keepIfSame<T extends { market: { code: string } }>(previous: T | undefined, market: string) {
  return previous && previous.market.code === market ? previous : undefined;
}

export function useAnalysis(market: string, range: DateRange, enabled = true) {
  return useQuery({
    queryKey: ["analysis", market, range.start, range.end],
    queryFn: ({ signal }) => api.analysis(market, range, signal),
    placeholderData: (previous) => keepIfSame(previous, market),
    enabled,
    ...STATIC,
  });
}

export function useComparison(markets: string[], reference: string, range: DateRange, enabled = true) {
  return useQuery({
    queryKey: ["compare", [...markets].sort().join(","), reference, range.start, range.end],
    queryFn: ({ signal }) => api.compare(markets, reference, range, signal),
    placeholderData: (previous) => previous,
    enabled: enabled && markets.length >= 2,
    ...STATIC,
  });
}

export function useAnomalies(market: string, range: DateRange, enabled = true) {
  return useQuery({
    queryKey: ["anomalies", market, range.start, range.end],
    queryFn: ({ signal }) => api.anomalies(market, range, signal),
    placeholderData: (previous) => keepIfSame(previous, market),
    enabled,
    ...STATIC,
  });
}

export function useForecast(market: string, asOf: string | undefined, horizonDays: number) {
  return useQuery({
    queryKey: ["forecast", market, asOf ?? "end", horizonDays],
    queryFn: ({ signal }) => api.forecast(market, { as_of: asOf, horizon_days: horizonDays }, signal),
    placeholderData: (previous) => keepIfSame(previous, market),
    ...STATIC,
  });
}

export function useSolar(plant: string | null, range: DateRange) {
  return useQuery({
    queryKey: ["solar", plant, range.start, range.end],
    queryFn: ({ signal }) => api.solar(plant, range, signal),
    placeholderData: (previous) => previous,
    ...STATIC,
  });
}

export function useSources() {
  return useQuery({ queryKey: ["sources"], queryFn: ({ signal }) => api.sources(signal), ...STATIC });
}
