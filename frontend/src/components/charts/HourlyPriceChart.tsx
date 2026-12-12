import { CartesianGrid, ComposedChart, Line, ReferenceArea, Scatter, Tooltip, XAxis, YAxis } from "recharts";

import type { Severity } from "../../types/api";
import { formatDateTime, formatEur, instantMs } from "../../utils/format";
import { SEVERITY } from "../ui/Badge";
import { ChartCard, type LegendItem } from "./ChartCard";
import { TooltipBox, hoveredDatum } from "./ChartTooltip";
import { CHART, STATUS, activeDot, gridProps, xAxisProps, yAxisProps } from "./theme";
import { buildTimeAxis, insertGaps } from "./timeAxis";

export interface HourlyPricePoint {
  timestamp: string;
  price: number;
  expected?: number | null;
  severity?: Severity | null; // set when the hour belongs to an unusual event
}

interface Datum {
  t: number;
  iso: string;
  price: number | null;
  expected: number | null;
  severity: Severity | null;
}

const SEVERITY_COLOR: Record<Severity, string> = {
  high: STATUS.critical,
  medium: STATUS.serious,
  low: STATUS.warning,
};

/** Hourly prices on a true time axis, optionally with the usual price and unusual hours. */
export function HourlyPriceChart({
  title,
  subtitle,
  points,
  showExpected = false,
  highlight,
  height = 280,
  toolbar,
}: {
  title: string;
  subtitle?: string;
  points: HourlyPricePoint[];
  showExpected?: boolean;
  highlight?: { start: string; end: string } | null;
  height?: number;
  toolbar?: React.ReactNode;
}) {
  const base: Datum[] = points.map((p) => ({
    t: instantMs(p.timestamp),
    iso: p.timestamp,
    price: p.price,
    expected: p.expected ?? null,
    severity: p.severity ?? null,
  }));
  const data = insertGaps(base, (t) => ({ t, iso: "", price: null, expected: null, severity: null }));
  const flagged = base.filter((d) => d.severity);
  const axis = buildTimeAxis(points.map((p) => p.timestamp));
  const severities = [...new Set(flagged.map((d) => d.severity as Severity))];

  const legend: LegendItem[] = [{ label: "Hourly price", color: CHART.price, shape: "line" }];
  if (showExpected) legend.push({ label: "Usual price (baseline)", color: CHART.baseline, shape: "line" });
  for (const severity of (["high", "medium", "low"] as Severity[]).filter((s) => severities.includes(s))) {
    legend.push({ label: `Unusual hour · ${SEVERITY[severity].label}`, color: SEVERITY_COLOR[severity], shape: "dot" });
  }

  return (
    <ChartCard
      title={title}
      subtitle={subtitle}
      legend={legend}
      alwaysShowLegend={showExpected || flagged.length > 0}
      height={height}
      toolbar={toolbar}
      rows={points}
      rowKey={(p) => p.timestamp}
      columns={[
        { key: "t", header: "Hour (local)", render: (p) => formatDateTime(p.timestamp) },
        { key: "p", header: "Price (EUR/MWh)", align: "right", render: (p) => formatEur(p.price, 2, false) },
        ...(showExpected
          ? [{ key: "e", header: "Usual price", align: "right" as const, render: (p: HourlyPricePoint) => formatEur(p.expected, 2, false) }]
          : []),
        ...(flagged.length
          ? [{ key: "s", header: "Unusual", render: (p: HourlyPricePoint) => (p.severity ? SEVERITY[p.severity].label : "") }]
          : []),
      ]}
    >
      <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid {...gridProps} />
        <XAxis
          dataKey="t"
          type="number"
          scale="time"
          domain={["dataMin", "dataMax"]}
          ticks={axis.ticks}
          tickFormatter={axis.format}
          {...xAxisProps}
        />
        <YAxis {...yAxisProps} tickFormatter={(v: number) => formatEur(v, 0, false)} />
        {highlight && (
          <ReferenceArea
            x1={instantMs(highlight.start)}
            x2={instantMs(highlight.end)}
            fill={STATUS.warning}
            fillOpacity={0.08}
            stroke="none"
          />
        )}
        <Tooltip
          cursor={{ stroke: CHART.cursor }}
          content={(props) => {
            const d = hoveredDatum<Datum>(props);
            if (!d || d.price === null) return null;
            const rows: { label: string; value: string; color?: string }[] = [
              { label: "price", value: formatEur(d.price), color: CHART.price },
            ];
            if (showExpected) rows.push({ label: "usual price", value: formatEur(d.expected), color: CHART.baseline });
            return (
              <TooltipBox
                title={formatDateTime(d.iso)}
                rows={rows}
                note={d.severity ? `Unusual hour (${SEVERITY[d.severity].label.toLowerCase()} severity)` : undefined}
              />
            );
          }}
        />
        {showExpected && (
          <Line
            dataKey="expected"
            stroke={CHART.baseline}
            strokeWidth={1.5}
            strokeDasharray="4 3"
            dot={false}
            activeDot={false}
            isAnimationActive={false}
          />
        )}
        <Line
          dataKey="price"
          stroke={CHART.price}
          strokeWidth={2}
          dot={false}
          activeDot={activeDot(CHART.price)}
          isAnimationActive={false}
        />
        {flagged.length > 0 && (
          <Scatter
            data={flagged}
            dataKey="price"
            isAnimationActive={false}
            shape={(props: { cx?: number; cy?: number; payload?: Datum }) =>
              props.cx === undefined || props.cy === undefined || !props.payload?.severity ? (
                <g />
              ) : (
                <circle
                  cx={props.cx}
                  cy={props.cy}
                  r={4.5}
                  fill={SEVERITY_COLOR[props.payload.severity]}
                  stroke={CHART.surface}
                  strokeWidth={2}
                />
              )
            }
          />
        )}
      </ComposedChart>
    </ChartCard>
  );
}
