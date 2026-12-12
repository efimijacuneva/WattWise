import { ArrowRight, ArrowDownRight, ArrowUpRight, Globe2, MapPin, Sparkles, Sun } from "lucide-react";
import { Link } from "react-router-dom";

import { BarChartCard } from "../components/charts/BarChartCard";
import { HourlyPriceChart } from "../components/charts/HourlyPriceChart";
import { HourlyProfileChart } from "../components/charts/HourlyProfileChart";
import { TrendChart } from "../components/charts/TrendChart";
import { CHART } from "../components/charts/theme";
import { Badge, BasisBadge, HistoricalBadge, SeverityBadge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { KpiCard, KpiGrid } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, LoadingState, QueryView } from "../components/ui/States";
import { useDashboard, useInsight, useSolar } from "../hooks/queries";
import { useMarket } from "../hooks/useMarket";
import type { AnomalyEvent, Dashboard, SolarSnapshot } from "../types/api";
import {
  addDays,
  formatDate,
  formatDateShort,
  formatEur,
  formatRatio,
  formatNumber,
  formatSignedPercent,
  formatTime,
  formatYield,
  localDate,
  weekdayOf,
} from "../utils/format";

function Change({ value, label }: { value: number | null; label: string }) {
  if (value === null) return <span>No comparison available</span>;
  const Icon = value >= 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span className="inline-flex items-center gap-1">
      <Icon className="size-3.5 text-slate-300" aria-hidden />
      <span className="font-medium text-slate-200">{formatSignedPercent(value)}</span> {label}
    </span>
  );
}

function InsightCard({ market }: { market: string }) {
  const insight = useInsight(market);
  return (
    <Card className="border-teal-400/25 bg-gradient-to-br from-ink-850 to-ink-900">
      <CardHeader
        title={
          <span className="inline-flex items-center gap-2">
            <Sparkles className="size-4 text-teal-300" aria-hidden /> AI market briefing
          </span>
        }
        subtitle="Written from the backend's calculated facts, never from the model's own numbers"
        actions={
          insight.data && (
            <Badge tone={insight.data.mode === "llm" ? "teal" : "neutral"}>
              {insight.data.mode === "llm" ? `Phrased by ${insight.data.model}` : "Deterministic summary"}
            </Badge>
          )
        }
      />
      <CardBody>
        {insight.isError ? (
          <ErrorState error={insight.error} onRetry={() => void insight.refetch()} />
        ) : insight.data ? (
          <p className="whitespace-pre-line text-sm leading-relaxed text-slate-200">{insight.data.text}</p>
        ) : (
          <LoadingState label="Writing the briefing…" minHeight={80} />
        )}
        <Link
          to="/assistant"
          className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-teal-300 hover:text-teal-200"
        >
          Ask the AI Energy Assistant <ArrowRight className="size-3.5" aria-hidden />
        </Link>
      </CardBody>
    </Card>
  );
}

function EventItem({ event }: { event: AnomalyEvent }) {
  const day = localDate(event.start);
  return (
    <li className="rounded-lg border border-ink-700 bg-ink-900/60 px-3 py-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-medium text-slate-100">
          {weekdayOf(event.start)} {formatDate(event.start)}, {formatTime(event.start)}–{formatTime(event.end)}
        </span>
        <SeverityBadge severity={event.severity} />
      </div>
      <p className="mt-1 text-xs text-slate-400">
        {event.direction === "spike" ? "Spike" : "Drop"}: {formatEur(event.peak_price, 0)} at{" "}
        {formatTime(event.peak_timestamp)} vs usual {formatEur(event.expected_price, 0)}
        {event.deviation_pct !== null && ` (${formatSignedPercent(event.deviation_pct, 0)})`}
      </p>
      <div className="mt-1.5 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 text-xs text-slate-400">
          {event.scope === "regional" ? <Globe2 className="size-3.5" aria-hidden /> : <MapPin className="size-3.5" aria-hidden />}
          {event.scope === "regional" ? "Regional move" : event.scope === "local" ? "Local move" : "Scope unknown"}
        </span>
        <Link
          to={`/prices?tab=events&day=${day}`}
          className="inline-flex items-center gap-1 text-xs font-medium text-teal-300 hover:text-teal-200"
        >
          Inspect <ArrowRight className="size-3.5" aria-hidden />
        </Link>
      </div>
    </li>
  );
}

function SolarSection({ solar }: { solar: SolarSnapshot }) {
  const plant = solar.plant;
  const days = solar.days.map((d) => ({
    key: d.date,
    label: formatDateShort(d.date),
    title: `${weekdayOf(d.date)} ${formatDate(d.date)}`,
    value: d.yield_kwh_per_kwp,
    note: `Capacity factor ${formatNumber(d.capacity_factor * 100, 1)}%`,
  }));
  const yearChange =
    solar.last_30_days_average !== null && solar.same_30_days_last_year_average
      ? ((solar.last_30_days_average - solar.same_30_days_last_year_average) / solar.same_30_days_last_year_average) * 100
      : null;

  return (
    <section aria-labelledby="solar-heading" className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 id="solar-heading" className="inline-flex items-center gap-2 text-base font-semibold text-slate-50">
            <Sun className="size-4 text-amber-300" aria-hidden /> Solar production
          </h2>
          <p className="text-xs text-slate-400">
            Real PV plants in North Macedonia (SolarMagix, names masked), in kWh per kW of configured inverter
            capacity · data to {formatDate(plant.last_hour)}
          </p>
        </div>
      </div>
      <KpiGrid>
        <KpiCard
          label={`${plant.plant_id} · ${solar.latest_day ? formatDate(solar.latest_day.date) : "latest day"}`}
          value={formatYield(solar.latest_day?.yield_kwh_per_kwp)}
          context={`${formatNumber(plant.capacity_kw, 0)} kW inverter capacity · capacity factor ${formatNumber((solar.latest_day?.capacity_factor ?? 0) * 100, 1)}%`}
          basis="calculated"
        />
        <KpiCard
          label="Average, last 7 days"
          value={formatYield(solar.last_7_days_average)}
          context="Complete days only"
          basis="calculated"
        />
        <KpiCard
          label="Average, last 30 days"
          value={formatYield(solar.last_30_days_average)}
          context={
            yearChange !== null ? (
              <Change value={yearChange} label={`vs same days last year (${formatYield(solar.same_30_days_last_year_average)})`} />
            ) : (
              "No full year-earlier period to compare"
            )
          }
          basis="calculated"
        />
        <div className="rounded-xl border border-ink-700 bg-ink-850 px-4 py-3.5">
          <p className="text-xs font-medium text-slate-400">Latest complete day per plant</p>
          <ul className="mt-2 space-y-1.5 text-xs tabular-nums">
            {solar.plants_latest.map((p) => (
              <li key={p.plant_id}>
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-slate-300">{p.plant_id}</span>
                  <span className="whitespace-nowrap text-slate-100">{formatYield(p.yield_kwh_per_kwp)}</span>
                </div>
                <div className="text-[11px] text-slate-500">
                  {formatNumber(p.capacity_kw, 0)} kW inverter capacity{p.date ? ` · ${formatDateShort(p.date)}` : ""}
                </div>
              </li>
            ))}
          </ul>
        </div>
      </KpiGrid>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <BarChartCard
            title={`Daily yield of ${plant.plant_id}, last 30 days of data`}
            subtitle="kWh per kW of configured inverter capacity; low days usually mean clouds, not faults"
            data={days}
            color={CHART.solar}
            valueLabel="kWh/kW"
            format={(v) => formatYield(v)}
            axisFormat={(v) => formatNumber(v, 1)}
            height={220}
          />
        </div>
        <SolarValue plantId={plant.plant_id} lastDay={solar.latest_day?.date ?? null} />
      </div>
    </section>
  );
}

/**
 * What the plant's output was worth at day-ahead prices (estimate). Requests the 12 months up to the
 * latest solar day; the backend uses only the days on which production and prices are both complete,
 * and the period shown is the one it reports.
 */
function SolarValue({ plantId, lastDay }: { plantId: string; lastDay: string | null }) {
  const range = lastDay ? { start: addDays(lastDay, -364), end: lastDay } : {};
  const query = useSolar(plantId, range);
  const capture = query.data?.capture ?? null;
  return (
    <Card>
      <CardHeader
        title="Value of solar output"
        subtitle={`${plantId}, at North Macedonia (MEMO) day-ahead prices`}
        actions={<BasisBadge basis="estimated" />}
      />
      <CardBody>
        {query.isError ? (
          <ErrorState error={query.error} />
        ) : !query.data ? (
          <LoadingState minHeight={140} />
        ) : !capture ? (
          <EmptyState title="Not enough overlapping data" description="Prices and production do not overlap in this period." />
        ) : (
          <div className="space-y-3">
            <div>
              <p className="text-xs text-slate-400">Production-weighted price (capture price)</p>
              <p className="text-2xl font-semibold tabular-nums text-slate-50">{formatEur(capture.capture_price)}</p>
            </div>
            <p className="text-sm text-slate-300">
              {formatRatio(capture.capture_rate, 0)} of the average price of {formatEur(capture.baseload_average)}:{" "}
              {capture.capture_rate < 1
                ? "solar produces mostly in the cheaper midday hours."
                : "solar produced mostly in hours priced above the average."}
            </p>
            <p className="text-xs text-slate-400">
              Calculated over {formatDate(capture.first_day)} – {formatDate(capture.last_day)}:{" "}
              {formatNumber(capture.days, 0)} days ({formatNumber(capture.hours, 0)} hours) with complete production
              and prices
              {query.data.period.days > capture.days
                ? `, out of the ${formatNumber(query.data.period.days, 0)} days requested (${formatDate(query.data.period.start)} – ${formatDate(query.data.period.end)}).`
                : "."}
            </p>
            <p className="text-xs text-slate-500">{capture.note}</p>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

function DashboardContent({ data }: { data: Dashboard }) {
  const latest = data.latest_day;
  const market = data.market;
  const neighbours = data.markets_latest_day.map((m) => ({
    key: m.code,
    label: m.code,
    title: m.label,
    value: m.average,
    highlight: m.code === market.code,
  }));

  return (
    <div className="space-y-6">
      <KpiGrid>
        <KpiCard
          label={`Average price · ${weekdayOf(latest.date)} ${formatDate(latest.date)}`}
          value={formatEur(latest.average)}
          context={<Change value={latest.change_vs_previous_day_pct} label="vs previous day" />}
          basis="calculated"
        />
        <KpiCard
          label="vs previous 7 days"
          value={formatSignedPercent(latest.change_vs_previous_7_days_pct)}
          context={`7-day average ${formatEur(latest.previous_7_days_average)}`}
          basis="calculated"
        />
        <KpiCard
          label="Cheapest hour"
          value={formatEur(latest.min.price)}
          context={`Hour starting ${formatTime(latest.min.timestamp)} on ${formatDateShort(latest.date)}`}
          basis="measured"
        />
        <KpiCard
          label="Most expensive hour"
          value={formatEur(latest.max.price)}
          context={`Hour starting ${formatTime(latest.max.timestamp)} on ${formatDateShort(latest.date)}`}
          basis="measured"
        />
      </KpiGrid>

      <InsightCard market={market.code} />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <HourlyPriceChart
            title={`Hourly prices on ${weekdayOf(latest.date)} ${formatDate(latest.date)}`}
            subtitle={`${market.label} day-ahead, EUR/MWh · latest day in the data`}
            points={latest.hourly}
            height={260}
          />
        </div>
        <BarChartCard
          title="Regional prices, same day"
          subtitle="Daily average, EUR/MWh"
          data={neighbours}
          valueLabel="average"
          format={(v) => formatEur(v)}
          axisFormat={(v) => formatEur(v, 0, false)}
          height={260}
          interval={0}
        />
      </div>

      <TrendChart
        title="Daily average price, last 90 days of data"
        subtitle={`${market.label} · ${formatDate(data.trend_period.start)} – ${formatDate(data.trend_period.end)}`}
        points={data.trend}
        resolution="day"
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <HourlyProfileChart
            title="Typical day: price by hour"
            subtitle={`Last 30 days of data (${formatDate(data.recent_period.start)} – ${formatDate(data.recent_period.end)}), local time`}
            points={data.recent_hourly_profile}
          />
        </div>
        <Card>
          <CardHeader
            title="Unusual price events"
            subtitle={`${data.recent_event_count} in the last 30 days of data · vs the usual weekday-hour pattern`}
          />
          <CardBody>
            {data.recent_events.length === 0 ? (
              <EmptyState title="No unusual events" description="Prices stayed within their usual pattern." />
            ) : (
              <ul className="space-y-2.5">
                {data.recent_events.map((event) => (
                  <EventItem key={event.id} event={event} />
                ))}
              </ul>
            )}
            <p className="mt-3 text-xs text-slate-500">Unusual is not necessarily a problem: the data does not show the cause.</p>
          </CardBody>
        </Card>
      </div>

      {data.solar && <SolarSection solar={data.solar} />}

      <p className="text-xs text-slate-500">
        Prices: Ember (CC BY 4.0), based on ENTSO-E Transparency Platform data, via the FINKI Energy Time Series. Solar:
        SolarMagix (FINKI / Magix.AI).{" "}
        <Link to="/sources" className="text-teal-300 hover:text-teal-200">
          Data sources and methods
        </Link>
      </p>
    </div>
  );
}

export default function DashboardPage() {
  const { market, info } = useMarket();
  const dashboard = useDashboard(market);
  return (
    <>
      <PageHeader
        title="Dashboard"
        description={`Day-ahead electricity prices for ${info?.label ?? "the selected market"} and its region, solar production and what stands out, from published historical data.`}
        meta={
          info && (
            <>
              <HistoricalBadge>
                Historical data · last price {formatDate(info.last_hour)}, {formatTime(info.last_hour)}
              </HistoricalBadge>
              <Badge tone="neutral">Source: Ember / ENTSO-E via FINKI</Badge>
            </>
          )
        }
      />
      <QueryView query={dashboard} loadingLabel="Loading market data…" minHeight={320}>
        {(data) => <DashboardContent data={data} />}
      </QueryView>
    </>
  );
}
