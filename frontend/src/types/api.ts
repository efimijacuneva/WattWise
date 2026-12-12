// Types of the WattWise REST API (mirrors backend/app/schemas). Timestamps are ISO 8601 strings
// with the Europe/Skopje offset; dates are "YYYY-MM-DD" local calendar days.

export type Basis = "measured" | "calculated" | "estimated";
export type Severity = "low" | "medium" | "high";

export interface ApiErrorBody {
  error: { code: string; message: string; details: Record<string, unknown>[] };
}

export interface Health {
  status: "ok" | "degraded";
  version: string;
  data: "loaded" | "unavailable";
  data_message: string | null;
  llm_configured: boolean;
}

export interface MarketInfo {
  code: string;
  country: string;
  exchange: string;
  label: string;
  unit: string;
  first_hour: string;
  last_hour: string;
  hours_with_price: number;
  missing_hours: number;
}

export interface PeriodInfo {
  start: string;
  end: string;
  days: number;
  is_full_history: boolean;
}

export interface PriceAt {
  timestamp: string;
  price: number;
}

export interface MetaPlant {
  plant_id: string;
  capacity_kw: number;
  first_hour: string;
  last_hour: string;
  complete_days: number;
}

export interface Meta {
  timezone: string;
  default_market: string;
  markets: MarketInfo[];
  plants: MetaPlant[];
  default_plant: string | null;
  llm_configured: boolean;
  llm_model: string | null;
}

export interface PriceSummary {
  hours: number;
  missing_hours: number;
  average: number;
  median: number;
  std: number;
  p10: number;
  p90: number;
  min: PriceAt;
  max: PriceAt;
  peak_average: number | null;
  offpeak_average: number | null;
  negative_hours: number;
  zero_hours: number;
}

export interface TrendPoint {
  period_start: string;
  average: number;
  min: number;
  max: number;
  hours: number;
}

export interface HourlyProfilePoint {
  hour: number;
  average: number;
  p10: number;
  p90: number;
  weekday_average: number | null;
  weekend_average: number | null;
}

export interface WeekdayProfilePoint {
  weekday: number;
  name: string;
  average: number;
  hours: number;
}

export interface DayExtreme {
  date: string;
  average: number;
  min: number;
  max: number;
}

export type TrendResolution = "day" | "month";

export interface PriceAnalysis {
  market: MarketInfo;
  period: PeriodInfo;
  summary: PriceSummary;
  trend_resolution: TrendResolution;
  trend: TrendPoint[];
  hourly_profile: HourlyProfilePoint[];
  weekday_profile: WeekdayProfilePoint[];
  most_expensive_hours: PriceAt[];
  cheapest_hours: PriceAt[];
  most_expensive_days: DayExtreme[];
  cheapest_days: DayExtreme[];
  notes: string[];
}

export interface MarketStats {
  code: string;
  label: string;
  average: number;
  min: number;
  max: number;
  std: number;
  negative_hours: number;
  difference_vs_reference: number | null;
  share_hours_below_reference: number | null;
}

export interface MarketComparison {
  markets: MarketInfo[];
  reference: string;
  period: PeriodInfo;
  common_hours: number;
  stats: MarketStats[];
  correlations: { a: string; b: string; r: number }[];
  trend_resolution: TrendResolution;
  trend: { period_start: string; values: Record<string, number | null> }[];
  hourly_profile: { hour: number; values: Record<string, number | null> }[];
  notes: string[];
}

export interface LatestDay {
  date: string;
  hours: number;
  average: number;
  min: PriceAt;
  max: PriceAt;
  previous_day_average: number | null;
  change_vs_previous_day_pct: number | null;
  previous_7_days_average: number | null;
  change_vs_previous_7_days_pct: number | null;
  hourly: PriceAt[];
}

export interface RegionalMove {
  code: string;
  label: string;
  deviation_pct: number | null;
}

export interface AnomalyEvent {
  id: string;
  market: string;
  start: string;
  end: string;
  hours: number;
  direction: "spike" | "drop";
  severity: Severity;
  peak_timestamp: string;
  peak_price: number;
  expected_price: number;
  deviation: number;
  deviation_pct: number | null;
  z_score: number;
  scope: "regional" | "local" | "unknown";
  regional_moves: RegionalMove[];
  explanation: string;
}

export interface AnomalyPoint {
  timestamp: string;
  price: number;
  expected: number | null;
  flagged: boolean;
}

export interface AnomalyReport {
  market: MarketInfo;
  period: PeriodInfo;
  evaluated_hours: number;
  unusual_hours: number;
  events: AnomalyEvent[];
  series: AnomalyPoint[] | null;
  methodology: string;
  disclaimer: string;
}

export interface ForecastPoint {
  timestamp: string;
  forecast: number;
  lower: number | null;
  upper: number | null;
  actual: number | null;
}

export interface ForecastAccuracy {
  folds: number;
  evaluated_hours: number;
  mae: number;
  rmse: number;
  naive_mae: number;
  skill_vs_naive: number;
  mae_by_day_ahead: number[];
}

export interface PriceForecast {
  market: MarketInfo;
  issued_at: string;
  as_of: string;
  horizon_hours: number;
  is_backtest: boolean;
  model: string;
  method: string;
  interval_level: number | null;
  history: PriceAt[];
  points: ForecastPoint[];
  accuracy: ForecastAccuracy | null;
  actual_check: { hours: number; mae: number; naive_mae: number | null } | null;
  limitations: string[];
}

export interface PlantSummary {
  plant_id: string;
  capacity_kw: number;
  first_hour: string;
  last_hour: string;
  complete_days: number;
  analysed: boolean;
}

export interface SolarDay {
  date: string;
  yield_kwh_per_kwp: number;
  capacity_factor: number;
}

export interface SolarSnapshot {
  plant: PlantSummary;
  latest_day: SolarDay | null;
  last_7_days_average: number | null;
  last_30_days_average: number | null;
  same_30_days_last_year_average: number | null;
  days: SolarDay[];
  plants_latest: {
    plant_id: string;
    capacity_kw: number;
    date: string | null;
    yield_kwh_per_kwp: number | null;
  }[];
}

export interface CapturePrice {
  market: string;
  hours: number;
  /** Local days used: production and prices both complete. */
  first_day: string;
  last_day: string;
  days: number;
  baseload_average: number;
  capture_price: number;
  capture_rate: number;
  note: string;
}

export interface SolarAnalysis {
  plant: PlantSummary;
  period: PeriodInfo;
  complete_days: number;
  average_daily_yield: number | null;
  capacity_factor: number | null;
  total_kwh_per_kwp: number | null;
  best_day: SolarDay | null;
  worst_day: SolarDay | null;
  same_period_last_year_average: number | null;
  days: SolarDay[];
  monthly: { month: string; average_daily_yield: number; complete_days: number }[];
  hourly_profile: { hour: number; average_kwh_per_kwp: number }[];
  capture: CapturePrice | null;
  notes: string[];
}

export interface Dashboard {
  market: MarketInfo;
  prices_end: string;
  latest_day: LatestDay;
  markets_latest_day: { code: string; label: string; average: number | null }[];
  recent_period: PeriodInfo;
  recent_summary: PriceSummary;
  recent_hourly_profile: HourlyProfilePoint[];
  trend_period: PeriodInfo;
  trend: TrendPoint[];
  recent_events: AnomalyEvent[];
  recent_event_count: number;
  solar: SolarSnapshot | null;
}

export interface AssistantFact {
  label: string;
  value: string;
  basis: Basis;
  source: string;
}

export interface AssistantAnswer {
  question: string;
  intent: string;
  market: string;
  mode: "llm" | "fallback";
  model: string | null;
  answer: string;
  facts: AssistantFact[];
  limitations: string[];
  suggestions: string[];
}

export interface Insight {
  market: string;
  mode: "llm" | "fallback";
  model: string | null;
  text: string;
  facts: AssistantFact[];
  generated_at: string;
}

export interface CoverageRow {
  series: string;
  label: string;
  first_hour: string;
  last_hour: string;
  hours_with_value: number;
  missing_hours: number;
  note: string | null;
}

export interface DataSource {
  id: string;
  name: string;
  data_type: "real" | "synthetic" | "estimated";
  provider: string;
  distributed_by: string;
  dataset_url: string;
  original_source_url: string;
  license: string;
  attribution: string;
  citation: string | null;
  unit: string;
  resolution: string;
  time_zone: string;
  used_for: string[];
  files: string[];
  coverage: CoverageRow[];
  notes: string[];
}

export interface Sources {
  sources: DataSource[];
  not_used: { name: string; url: string; reason: string }[];
  cleaning: { dataset: string; series: string; rule: string; affected_hours: number }[];
  provenance: { repository: string | null; commit: string | null; prepared_at: string | null };
  conventions: string[];
  derived_values: string[];
}
