import { Globe2, MapPin, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { BarChartCard } from "../components/charts/BarChartCard";
import { ComparisonChart } from "../components/charts/ComparisonChart";
import { DataTable } from "../components/charts/DataTable";
import { HourlyPriceChart, type HourlyPricePoint } from "../components/charts/HourlyPriceChart";
import { HourlyProfileChart } from "../components/charts/HourlyProfileChart";
import { TrendChart } from "../components/charts/TrendChart";
import { MARKET_COLORS } from "../components/charts/theme";
import { Badge, HistoricalBadge, SeverityBadge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { KpiCard, KpiGrid } from "../components/ui/KpiCard";
import { NoteList, Notice } from "../components/ui/Notice";
import { PageHeader } from "../components/ui/PageHeader";
import { PeriodFilter } from "../components/ui/PeriodFilter";
import { SegmentedControl } from "../components/ui/SegmentedControl";
import { EmptyState, QueryView } from "../components/ui/States";
import { useAnalysis, useAnomalies, useComparison } from "../hooks/queries";
import { useMarket } from "../hooks/useMarket";
import { resolvePeriod, usePeriod, type DateBounds } from "../hooks/usePeriod";
import type { AnomalyEvent, AnomalyReport, MarketComparison, PriceAnalysis } from "../types/api";
import {
  addDays,
  formatDate,
  formatDateTime,
  formatEur,
  formatHour,
  formatNumber,
  formatRatio,
  formatSignedEur,
  formatSignedPercent,
  formatTime,
  localDate,
  pluralize,
  weekdayOf,
} from "../utils/format";

type Tab = "overview" | "patterns" | "compare" | "events";

const TABS: { value: Tab; label: string }[] = [
  { value: "overview", label: "Overview" },
  { value: "patterns", label: "Patterns" },
  { value: "compare", label: "Compare markets" },
  { value: "events", label: "Unusual events" },
];

// ---------------------------------------------------------------------------------------------
// Overview

function Overview({ data, dimmed }: { data: PriceAnalysis; dimmed: boolean }) {
  const s = data.summary;
  return (
    <div className="space-y-6">
      <KpiGrid>
        <KpiCard
          label="Average price"
          value={formatEur(s.average)}
          context={`Median ${formatEur(s.median)} · ${pluralize(s.hours, "hour")}`}
          basis="calculated"
          dimmed={dimmed}
        />
        <KpiCard
          label="Highest hour"
          value={formatEur(s.max.price)}
          context={formatDateTime(s.max.timestamp)}
          basis="measured"
          dimmed={dimmed}
        />
        <KpiCard
          label="Lowest hour"
          value={formatEur(s.min.price)}
          context={formatDateTime(s.min.timestamp)}
          basis="measured"
          dimmed={dimmed}
        />
        <KpiCard
          label="Peak vs off-peak"
          value={
            s.peak_average !== null && s.offpeak_average !== null
              ? formatSignedEur(s.peak_average - s.offpeak_average, 1)
              : "—"
          }
          context={`Peak (Mon–Fri 08–20) ${formatEur(s.peak_average, 1)} · off-peak ${formatEur(s.offpeak_average, 1)}`}
          basis="calculated"
          dimmed={dimmed}
        />
      </KpiGrid>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MiniStat label="Volatility (std. deviation)" value={formatEur(s.std, 1)} />
        <MiniStat label="10th – 90th percentile" value={`${formatEur(s.p10, 0, false)} – ${formatEur(s.p90, 0)}`} />
        <MiniStat label="Hours at or below zero" value={`${s.negative_hours} negative · ${s.zero_hours} at 0`} />
        <MiniStat label="Hours without a price" value={s.missing_hours === 0 ? "None" : `${s.missing_hours} (excluded)`} />
      </div>

      <TrendChart
        title={data.trend_resolution === "month" ? "Monthly average price" : "Daily average price"}
        subtitle={`${data.market.label} · ${formatDate(data.period.start)} – ${formatDate(data.period.end)}`}
        points={data.trend}
        resolution={data.trend_resolution}
        dimmed={dimmed}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Highest-price periods" subtitle="Most expensive hours and days in the period" />
          <CardBody className="space-y-4">
            <ExtremeHours rows={data.most_expensive_hours} />
            <ExtremeDays rows={data.most_expensive_days} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Lowest-price periods" subtitle="Cheapest hours and days in the period" />
          <CardBody className="space-y-4">
            <ExtremeHours rows={data.cheapest_hours} />
            <ExtremeDays rows={data.cheapest_days} />
          </CardBody>
        </Card>
      </div>
      <NoteList title="Notes" items={data.notes} />
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-ink-700 bg-ink-900/60 px-3 py-2.5">
      <p className="text-[11px] font-medium text-slate-400">{label}</p>
      <p className="mt-0.5 text-sm font-semibold tabular-nums text-slate-100">{value}</p>
    </div>
  );
}

function SubHeading({ children }: { children: string }) {
  return <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">{children}</h3>;
}

function ExtremeHours({ rows }: { rows: PriceAnalysis["cheapest_hours"] }) {
  return (
    <div>
      <SubHeading>Hours</SubHeading>
      <DataTable
      caption="Hours"
      rows={rows}
      rowKey={(r) => r.timestamp}
      columns={[
        { key: "t", header: "Hour (local)", render: (r) => `${weekdayOf(r.timestamp)} ${formatDateTime(r.timestamp)}` },
        { key: "p", header: "Price (EUR/MWh)", align: "right", render: (r) => formatEur(r.price, 2, false) },
      ]}
      />
    </div>
  );
}

function ExtremeDays({ rows }: { rows: PriceAnalysis["cheapest_days"] }) {
  return (
    <div>
      <SubHeading>Days</SubHeading>
      <DataTable
      caption="Days"
      rows={rows}
      rowKey={(r) => r.date}
      columns={[
        { key: "d", header: "Day", render: (r) => `${weekdayOf(r.date)} ${formatDate(r.date)}` },
        { key: "a", header: "Daily average", align: "right", render: (r) => formatEur(r.average, 2, false) },
        { key: "r", header: "Range", align: "right", render: (r) => `${formatEur(r.min, 0, false)}–${formatEur(r.max, 0, false)}` },
      ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------------------------
// Patterns

function Patterns({ data, dimmed }: { data: PriceAnalysis; dimmed: boolean }) {
  const byHour = [...data.hourly_profile].sort((a, b) => a.average - b.average);
  const cheapest = byHour.slice(0, 3);
  const dearest = byHour.slice(-3).reverse();
  const weekdays = data.weekday_profile;
  const workdays = weekdays.filter((w) => w.weekday < 5);
  const weekend = weekdays.filter((w) => w.weekday >= 5);
  const avg = (xs: typeof weekdays) => xs.reduce((sum, w) => sum + w.average, 0) / (xs.length || 1);

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-3">
        <KpiCard
          label="Cheapest hours on average"
          value={cheapest.map((p) => formatHour(p.hour)).join(" · ")}
          context={`${formatEur(cheapest[0]?.average)} at ${formatHour(cheapest[0]?.hour ?? 0)}`}
          basis="calculated"
          dimmed={dimmed}
        />
        <KpiCard
          label="Most expensive hours on average"
          value={dearest.map((p) => formatHour(p.hour)).join(" · ")}
          context={`${formatEur(dearest[0]?.average)} at ${formatHour(dearest[0]?.hour ?? 0)}`}
          basis="calculated"
          dimmed={dimmed}
        />
        <KpiCard
          label="Weekdays vs weekends"
          value={workdays.length && weekend.length ? formatSignedEur(avg(workdays) - avg(weekend), 1) : "—"}
          context={`Mon–Fri ${formatEur(avg(workdays), 1)} · Sat–Sun ${formatEur(avg(weekend), 1)}`}
          basis="calculated"
          dimmed={dimmed}
        />
      </div>
      <HourlyProfileChart
        title="Price by hour of the day"
        subtitle={`${data.market.label} · ${formatDate(data.period.start)} – ${formatDate(data.period.end)} · local time`}
        points={data.hourly_profile}
        height={300}
        dimmed={dimmed}
      />
      <BarChartCard
        title="Average price by day of the week"
        subtitle="EUR/MWh"
        data={weekdays.map((w) => ({
          key: String(w.weekday),
          label: w.name.slice(0, 3),
          title: w.name,
          value: w.average,
          note: `${w.hours} hours`,
        }))}
        valueLabel="average"
        format={(v) => formatEur(v)}
        axisFormat={(v) => formatEur(v, 0, false)}
        dimmed={dimmed}
        interval={0}
      />
      <p className="text-xs text-slate-500">
        A flexible load (heat pumps, storage, EV charging, industrial batches) moved from the most expensive into the cheapest
        hours would pay the difference less at day-ahead prices. Network charges, taxes and supplier margins are not included.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------------------------
// Compare

function CompareView({
  reference,
  range,
}: {
  reference: string;
  range: { start?: string; end?: string };
}) {
  const { markets } = useMarket();
  const [selected, setSelected] = useState<string[]>(() => markets.map((m) => m.code));
  const chosen = useMemo(
    () => [reference, ...selected.filter((code) => code !== reference)],
    [reference, selected],
  );
  const comparison = useComparison(chosen, reference, range, Boolean(range.start));

  const toggle = (code: string) =>
    setSelected((current) => (current.includes(code) ? current.filter((c) => c !== code) : [...current, code]));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-slate-400">Markets:</span>
        {markets.map((m) => {
          const active = m.code === reference || selected.includes(m.code);
          return (
            <button
              key={m.code}
              type="button"
              disabled={m.code === reference}
              onClick={() => toggle(m.code)}
              aria-pressed={active}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs font-medium transition-colors ${
                active ? "border-ink-600 bg-ink-800 text-slate-100" : "border-ink-700 text-slate-500 hover:text-slate-300"
              } ${m.code === reference ? "cursor-default" : ""}`}
              title={m.code === reference ? "Reference market (selected in the top bar)" : undefined}
            >
              <span className="h-0.5 w-3 rounded-full" style={{ background: active ? MARKET_COLORS[m.code] : "#475d7d" }} aria-hidden />
              {m.label}
              {m.code === reference && <span className="text-slate-400">· reference</span>}
            </button>
          );
        })}
      </div>
      {chosen.length < 2 ? (
        <Card>
          <EmptyState title="Select another market" description="Pick at least one market to compare with the reference." />
        </Card>
      ) : (
        <QueryView query={comparison} loadingLabel="Comparing markets…">
          {(data) => <ComparisonContent data={data} dimmed={comparison.isPlaceholderData} />}
        </QueryView>
      )}
    </div>
  );
}

function ComparisonContent({ data, dimmed }: { data: MarketComparison; dimmed: boolean }) {
  const ref = data.markets.find((m) => m.code === data.reference);
  const correlations = data.correlations.filter((c) => c.a === data.reference || c.b === data.reference);
  return (
    <div className="space-y-6">
      <ComparisonChart comparison={data} dimmed={dimmed} />
      <Card>
        <CardHeader
          title="Market statistics over the common hours"
          subtitle={`${pluralize(data.common_hours, "hour")} in which every selected market has a price · differences vs ${ref?.label ?? data.reference}`}
        />
        <CardBody>
          <DataTable
            caption="Market statistics"
            rows={[...data.stats].sort((a, b) => a.average - b.average)}
            rowKey={(r) => r.code}
            columns={[
              {
                key: "m",
                header: "Market",
                render: (r) => (
                  <span className="inline-flex items-center gap-2">
                    <span className="h-0.5 w-3 rounded-full" style={{ background: MARKET_COLORS[r.code] }} aria-hidden />
                    {r.label}
                  </span>
                ),
              },
              { key: "a", header: "Average", align: "right", render: (r) => formatEur(r.average, 2, false) },
              {
                key: "d",
                header: `vs ${data.reference}`,
                align: "right",
                render: (r) => (r.difference_vs_reference === null ? "reference" : formatSignedEur(r.difference_vs_reference, 2, false)),
              },
              {
                key: "s",
                header: `Cheaper than ${data.reference}`,
                align: "right",
                render: (r) => (r.share_hours_below_reference === null ? "—" : `${formatRatio(r.share_hours_below_reference, 0)} of hours`),
              },
              { key: "min", header: "Min", align: "right", render: (r) => formatEur(r.min, 2, false) },
              { key: "max", header: "Max", align: "right", render: (r) => formatEur(r.max, 2, false) },
              { key: "std", header: "Std. dev.", align: "right", render: (r) => formatEur(r.std, 1, false) },
              { key: "n", header: "Negative hours", align: "right", render: (r) => r.negative_hours },
            ]}
          />
          {correlations.length > 0 && (
            <div className="mt-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                How closely hourly prices move with {data.reference} (Pearson r)
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {[...correlations]
                  .sort((x, y) => y.r - x.r)
                  .map((c) => {
                    const other = c.a === data.reference ? c.b : c.a;
                    return (
                      <Badge key={other} tone="neutral">
                        {other}: {formatNumber(c.r, 2, 2)}
                      </Badge>
                    );
                  })}
              </div>
            </div>
          )}
        </CardBody>
      </Card>
      <NoteList title="How to read this" items={data.notes} />
    </div>
  );
}

// ---------------------------------------------------------------------------------------------
// Unusual events

function EventsView({
  market,
  range,
  focusDay,
  setFocusDay,
}: {
  market: string;
  range: { start?: string; end?: string };
  focusDay: string | null;
  setFocusDay: (day: string | null) => void;
}) {
  const report = useAnomalies(market, range, Boolean(range.start));
  const focusRange = focusDay ? { start: addDays(focusDay, -3), end: addDays(focusDay, 3) } : {};
  const focus = useAnomalies(market, focusRange, Boolean(focusDay));

  return (
    <QueryView query={report} loadingLabel="Scanning for unusual prices…">
      {(data) => (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <MiniStat label="Unusual events" value={formatNumber(data.events.length, 0)} />
            <MiniStat label="Unusual hours" value={`${data.unusual_hours} of ${formatNumber(data.evaluated_hours, 0)}`} />
            <MiniStat label="Spikes / drops" value={`${data.events.filter((e) => e.direction === "spike").length} / ${data.events.filter((e) => e.direction === "drop").length}`} />
            <MiniStat label="Regional / local moves" value={`${data.events.filter((e) => e.scope === "regional").length} / ${data.events.filter((e) => e.scope === "local").length}`} />
          </div>

          {focusDay ? (
            <FocusPanel market={market} day={focusDay} query={focus} onClose={() => setFocusDay(null)} />
          ) : data.series ? (
            <HourlyPriceChart
              title="Hourly prices and the usual pattern"
              subtitle="Dots mark unusual hours. Click an event below to zoom in."
              points={toChartPoints(data)}
              showExpected
            />
          ) : (
            <Notice title="Choose an event to see it hour by hour">
              The period is longer than two months, so the hourly chart is not drawn. Click an event below to zoom in on it.
            </Notice>
          )}

          <Card>
            <CardHeader title="Events in the period" subtitle="Newest first · click to inspect" />
            <CardBody>
              {data.events.length === 0 ? (
                <EmptyState title="No unusual events in this period" description="Prices stayed within their usual weekday-and-hour pattern." />
              ) : (
                <ul className="grid gap-2 md:grid-cols-2">
                  {data.events.map((event) => (
                    <EventButton
                      key={event.id}
                      event={event}
                      active={focusDay === localDate(event.start)}
                      onClick={() => setFocusDay(localDate(event.start))}
                    />
                  ))}
                </ul>
              )}
            </CardBody>
          </Card>
          <NoteList title="Method" items={[data.methodology, data.disclaimer]} />
        </div>
      )}
    </QueryView>
  );
}

function toChartPoints(report: AnomalyReport): HourlyPricePoint[] {
  const severityAt = new Map<string, AnomalyEvent["severity"]>();
  const bySeverity = { low: 0, medium: 1, high: 2 } as const;
  for (const point of report.series ?? []) {
    if (!point.flagged) continue;
    const event = report.events.find((e) => localDate(e.start) === localDate(point.timestamp));
    if (event) {
      const current = severityAt.get(point.timestamp);
      if (!current || bySeverity[event.severity] > bySeverity[current]) severityAt.set(point.timestamp, event.severity);
    } else {
      severityAt.set(point.timestamp, "low");
    }
  }
  return (report.series ?? []).map((p) => ({
    timestamp: p.timestamp,
    price: p.price,
    expected: p.expected,
    severity: p.flagged ? (severityAt.get(p.timestamp) ?? "low") : null,
  }));
}

function EventButton({ event, active, onClick }: { event: AnomalyEvent; active: boolean; onClick: () => void }) {
  return (
    <li>
      <button
        type="button"
        onClick={onClick}
        aria-pressed={active}
        className={`w-full rounded-lg border px-3 py-2.5 text-left transition-colors ${
          active ? "border-teal-400/50 bg-teal-400/5" : "border-ink-700 bg-ink-900/60 hover:border-ink-600"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-medium text-slate-100">
            {weekdayOf(event.start)} {formatDate(event.start)}, {formatTime(event.start)}–{formatTime(event.end)}
          </span>
          <SeverityBadge severity={event.severity} />
        </div>
        <p className="mt-1 text-xs text-slate-400">
          {event.direction === "spike" ? "Spike" : "Drop"} · peak {formatEur(event.peak_price, 0)} vs usual{" "}
          {formatEur(event.expected_price, 0)}
          {event.deviation_pct !== null && ` (${formatSignedPercent(event.deviation_pct, 0)})`} · {pluralize(event.hours, "hour")}
        </p>
        <p className="mt-1 inline-flex items-center gap-1 text-xs text-slate-400">
          {event.scope === "regional" ? <Globe2 className="size-3.5" aria-hidden /> : <MapPin className="size-3.5" aria-hidden />}
          {event.scope === "regional" ? "Regional move" : event.scope === "local" ? "Local move" : "Scope unknown"}
        </p>
      </button>
    </li>
  );
}

function FocusPanel({
  market,
  day,
  query,
  onClose,
}: {
  market: string;
  day: string;
  query: ReturnType<typeof useAnomalies>;
  onClose: () => void;
}) {
  return (
    <QueryView query={query} loadingLabel="Loading the event…">
      {(data) => {
        const events = data.events.filter((e) => localDate(e.start) === day);
        const event = events.sort((a, b) => Math.abs(b.z_score) - Math.abs(a.z_score))[0];
        return (
          <div className="space-y-4">
            <HourlyPriceChart
              title={`Around ${weekdayOf(day)} ${formatDate(day)}`}
              subtitle={`${market} hourly prices ±3 days with the usual weekday-hour price; the shaded area is the event`}
              points={toChartPoints(data)}
              showExpected
              highlight={event ? { start: event.start, end: event.end } : null}
              toolbar={
                <button
                  type="button"
                  onClick={onClose}
                  className="inline-flex items-center gap-1 rounded-md border border-ink-700 px-2 py-1 text-xs text-slate-300 hover:bg-ink-800"
                >
                  <X className="size-3.5" aria-hidden /> Close
                </button>
              }
            />
            {event ? (
              <Card>
                <CardHeader
                  title={`What happened on ${weekdayOf(day)} ${formatDate(day)}`}
                  subtitle={`${event.direction === "spike" ? "Price spike" : "Price drop"} · ${pluralize(event.hours, "unusual hour")}`}
                  actions={<SeverityBadge severity={event.severity} />}
                />
                <CardBody className="space-y-4">
                  <p className="text-sm leading-relaxed text-slate-200">{event.explanation}</p>
                  <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                    <MiniStat label={`Price at ${formatTime(event.peak_timestamp)}`} value={formatEur(event.peak_price)} />
                    <MiniStat label="Usual price for that hour" value={formatEur(event.expected_price)} />
                    <MiniStat
                      label="Difference"
                      value={`${formatSignedEur(event.deviation, 1)}${event.deviation_pct !== null ? ` (${formatSignedPercent(event.deviation_pct, 0)})` : ""}`}
                    />
                    <MiniStat label="How unusual (z-score)" value={`${formatNumber(Math.abs(event.z_score), 1)}× typical variation`} />
                  </div>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Other markets over the same hours (vs their own usual level)
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {event.regional_moves.map((m) => (
                        <Badge key={m.code} tone="neutral" title={m.label}>
                          {m.code}: {m.deviation_pct === null ? "n/a" : formatSignedPercent(m.deviation_pct, 0)}
                        </Badge>
                      ))}
                    </div>
                  </div>
                </CardBody>
              </Card>
            ) : (
              <Notice>No unusual event starts on this day for this market.</Notice>
            )}
          </div>
        );
      }}
    </QueryView>
  );
}

// ---------------------------------------------------------------------------------------------

export default function PriceAnalysisPage() {
  const { market, info } = useMarket();
  const [params, setParams] = useSearchParams();
  const tab = (TABS.some((t) => t.value === params.get("tab")) ? params.get("tab") : "overview") as Tab;
  const focusDay = params.get("day");
  const [period, setPeriod] = usePeriod("30d");

  const bounds: DateBounds | null = info ? { first: localDate(info.first_hour), last: localDate(info.last_hour) } : null;
  // A deep link to an event widens the period so the event's day is included.
  const selection =
    focusDay && bounds && period.preset !== "custom" && focusDay < (resolvePeriod(period, bounds).start ?? "")
      ? { preset: "custom" as const, start: addDays(focusDay, -14), end: addDays(focusDay, 14) }
      : period;
  const range = resolvePeriod(selection, bounds);

  const analysis = useAnalysis(market, range, Boolean(range.start) && (tab === "overview" || tab === "patterns"));

  const setTab = (next: Tab) => {
    const nextParams = new URLSearchParams(params);
    nextParams.set("tab", next);
    if (next !== "events") nextParams.delete("day");
    setParams(nextParams, { replace: true });
  };
  const setFocusDay = (day: string | null) => {
    const nextParams = new URLSearchParams(params);
    nextParams.set("tab", "events");
    if (day) nextParams.set("day", day);
    else nextParams.delete("day");
    setParams(nextParams, { replace: true });
  };

  return (
    <>
      <PageHeader
        title="Price Analysis"
        description="Trends, extremes, daily and weekly patterns, market comparison and unusual events. Every statistic is computed by the backend from published hourly day-ahead prices."
        meta={
          info && (
            <>
              <HistoricalBadge>Historical data · {info.label}</HistoricalBadge>
              <Badge tone="neutral">
                Available {formatDate(info.first_hour)} – {formatDate(info.last_hour)}
              </Badge>
            </>
          )
        }
      />
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <SegmentedControl label="Analysis" options={TABS} value={tab} onChange={setTab} />
        <PeriodFilter
          value={selection}
          onChange={(next) => {
            setPeriod(next);
            if (focusDay) setFocusDay(null);
          }}
          bounds={bounds}
        />
      </div>

      {tab === "overview" && (
        <QueryView query={analysis} loadingLabel="Calculating statistics…">
          {(data) => <Overview data={data} dimmed={analysis.isPlaceholderData} />}
        </QueryView>
      )}
      {tab === "patterns" && (
        <QueryView query={analysis} loadingLabel="Calculating patterns…">
          {(data) => <Patterns data={data} dimmed={analysis.isPlaceholderData} />}
        </QueryView>
      )}
      {tab === "compare" && <CompareView reference={market} range={range} />}
      {tab === "events" && <EventsView market={market} range={range} focusDay={focusDay} setFocusDay={setFocusDay} />}
    </>
  );
}
