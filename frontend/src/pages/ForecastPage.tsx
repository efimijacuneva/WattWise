import { useState } from "react";

import { BarChartCard } from "../components/charts/BarChartCard";
import { ForecastChart } from "../components/charts/ForecastChart";
import { CHART } from "../components/charts/theme";
import { Badge, HistoricalBadge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { KpiCard, KpiGrid } from "../components/ui/KpiCard";
import { NoteList, Notice } from "../components/ui/Notice";
import { PageHeader } from "../components/ui/PageHeader";
import { SegmentedControl } from "../components/ui/SegmentedControl";
import { QueryView } from "../components/ui/States";
import { useForecast } from "../hooks/queries";
import { useMarket } from "../hooks/useMarket";
import type { PriceForecast } from "../types/api";
import { addDays, formatDate, formatDateTime, formatEur, formatRatio, localDate, pluralize } from "../utils/format";

type Mode = "after" | "check";

const MODES: { value: Mode; label: string }[] = [
  { value: "after", label: "After the data ends" },
  { value: "check", label: "Check a past week" },
];

const HORIZONS: { value: "1" | "3" | "7"; label: string }[] = [
  { value: "1", label: "1 day" },
  { value: "3", label: "3 days" },
  { value: "7", label: "7 days" },
];

// The model needs 28 days of history, and the backtest eight more weeks to estimate its error.
const MIN_HISTORY_DAYS = 28 + 8 * 7;

function Accuracy({ forecast }: { forecast: PriceForecast }) {
  const a = forecast.accuracy;
  const check = forecast.actual_check;
  return (
    <KpiGrid>
      <KpiCard
        label="Typical error (backtest MAE)"
        value={a ? formatEur(a.mae, 1) : "—"}
        context={a ? `Average absolute error over ${a.folds} past weeks (${pluralize(a.evaluated_hours, "hour")})` : "Not enough history for a backtest"}
        basis="calculated"
      />
      <KpiCard
        label="Benchmark: same hour last week"
        value={a ? formatEur(a.naive_mae, 1) : "—"}
        context="Error of simply repeating last week's prices"
        basis="calculated"
      />
      <KpiCard
        label="Improvement over the benchmark"
        value={a ? formatRatio(a.skill_vs_naive, 0) : "—"}
        context={
          a
            ? a.skill_vs_naive > 0
              ? "Lower error than the benchmark in the backtest"
              : "Not better than the benchmark here: treat with care"
            : undefined
        }
        basis="calculated"
      />
      {check ? (
        <KpiCard
          label="Error in this week"
          value={formatEur(check.mae, 1)}
          context={`vs ${formatEur(check.naive_mae, 1)} for the benchmark · ${pluralize(check.hours, "published hour")}`}
          basis="calculated"
        />
      ) : (
        <KpiCard
          label="Forecast horizon"
          value={pluralize(forecast.horizon_hours, "hour")}
          context={`From ${formatDateTime(forecast.issued_at)} local time`}
          basis="estimated"
        />
      )}
    </KpiGrid>
  );
}

export default function ForecastPage() {
  const { market, info } = useMarket();
  const [mode, setMode] = useState<Mode>("after");
  const [horizon, setHorizon] = useState<"1" | "3" | "7">("7");
  const lastDay = info ? localDate(info.last_hour) : null;
  const firstAllowed = info ? addDays(localDate(info.first_hour), MIN_HISTORY_DAYS) : undefined;
  const [checkDay, setCheckDay] = useState<string | null>(null);
  const defaultCheckDay = lastDay ? addDays(lastDay, -6) : undefined;
  const asOf = mode === "check" ? (checkDay ?? defaultCheckDay) : undefined;

  const forecast = useForecast(market, asOf, Number(horizon));

  return (
    <>
      <PageHeader
        title="Forecasting"
        description="A short-term forecast of hourly day-ahead prices from a transparent seasonal model, with its measured error and an empirical range. Check it against a past week to see how it behaves."
        meta={
          info && (
            <>
              <HistoricalBadge>Based on historical data · {info.label}</HistoricalBadge>
              <Badge tone="amber" title="Model output, not observed prices">
                Forecast = estimate
              </Badge>
            </>
          )
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <SegmentedControl label="Forecast view" options={MODES} value={mode} onChange={setMode} />
        {mode === "check" && lastDay && (
          <label className="flex items-center gap-2 text-xs text-slate-400">
            First forecast day
            <input
              type="date"
              className="rounded-md border border-ink-600 bg-ink-900 px-2 py-1 text-xs text-slate-100 [color-scheme:dark]"
              min={firstAllowed}
              max={lastDay}
              value={asOf ?? ""}
              onChange={(e) => e.target.value && setCheckDay(e.target.value)}
            />
          </label>
        )}
        <SegmentedControl label="Horizon" options={HORIZONS} value={horizon} onChange={setHorizon} />
      </div>

      {mode === "after" && lastDay && (
        <div className="mb-6">
          <Notice tone="warning" title="Not a live forecast">
            The dataset ends on {formatDate(lastDay)}, so this forecast covers the days right after that. Real prices for
            those days exist but are not in the dataset. Use “Check a past week” to compare the model with published prices.
          </Notice>
        </div>
      )}

      <QueryView query={forecast} loadingLabel="Running the forecast and its backtest…" minHeight={320}>
        {(data) => (
          <div className="space-y-6">
            <ForecastChart forecast={data} dimmed={forecast.isPlaceholderData} />
            <Accuracy forecast={data} />
            <div className="grid gap-6 lg:grid-cols-2">
              {data.accuracy && data.accuracy.mae_by_day_ahead.length > 0 && (
                <BarChartCard
                  title="Backtest error by day ahead"
                  subtitle="Average absolute error (EUR/MWh): forecasts further ahead are usually less accurate"
                  data={data.accuracy.mae_by_day_ahead.map((mae, i) => ({
                    key: String(i + 1),
                    label: `Day ${i + 1}`,
                    title: `${i + 1} ${i === 0 ? "day" : "days"} ahead`,
                    value: mae,
                  }))}
                  color={CHART.forecast}
                  valueLabel="average error"
                  format={(v) => formatEur(v, 1)}
                  axisFormat={(v) => formatEur(v, 0, false)}
                  interval={0}
                />
              )}
              <Card>
                <CardHeader title="How the forecast works" subtitle={data.model} />
                <CardBody className="space-y-4">
                  <p className="text-sm leading-relaxed text-slate-300">{data.method}</p>
                  <NoteList title="Limitations" items={data.limitations} />
                </CardBody>
              </Card>
            </div>
          </div>
        )}
      </QueryView>
    </>
  );
}
