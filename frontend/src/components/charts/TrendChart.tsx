import { Area, CartesianGrid, ComposedChart, Line, Tooltip, XAxis, YAxis } from "recharts";

import type { TrendPoint, TrendResolution } from "../../types/api";
import { formatDate, formatDateShort, formatEur, formatMonth, weekdayOf } from "../../utils/format";
import { ChartCard, type LegendItem } from "./ChartCard";
import { TooltipBox, hoveredDatum } from "./ChartTooltip";
import { CHART, activeDot, gridProps, xAxisProps, yAxisProps } from "./theme";

interface Datum extends TrendPoint {
  range: [number, number];
}

/** Average price per day (or month) with the min–max range of the hours as a band. */
export function TrendChart({
  title,
  subtitle,
  points,
  resolution,
  height = 280,
  dimmed = false,
}: {
  title: string;
  subtitle?: string;
  points: TrendPoint[];
  resolution: TrendResolution;
  height?: number;
  dimmed?: boolean;
}) {
  const data: Datum[] = points.map((p) => ({ ...p, range: [p.min, p.max] }));
  const label = (d: string) => (resolution === "month" ? formatMonth(d) : formatDateShort(d));
  const fullLabel = (d: string) =>
    resolution === "month" ? formatMonth(d) : `${weekdayOf(d)} ${formatDate(d)}`;
  const legend: LegendItem[] = [
    { label: resolution === "month" ? "Monthly average" : "Daily average", color: CHART.price, shape: "line" },
    { label: "Lowest–highest hour", color: CHART.price, shape: "band" },
  ];

  return (
    <ChartCard
      title={title}
      subtitle={subtitle}
      legend={legend}
      height={height}
      dimmed={dimmed}
      rows={points}
      rowKey={(p) => p.period_start}
      columns={[
        { key: "d", header: resolution === "month" ? "Month" : "Day", render: (p) => fullLabel(p.period_start) },
        { key: "avg", header: "Average (EUR/MWh)", align: "right", render: (p) => formatEur(p.average, 2, false) },
        { key: "min", header: "Lowest hour", align: "right", render: (p) => formatEur(p.min, 2, false) },
        { key: "max", header: "Highest hour", align: "right", render: (p) => formatEur(p.max, 2, false) },
        { key: "h", header: "Hours", align: "right", render: (p) => p.hours },
      ]}
    >
      <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid {...gridProps} />
        <XAxis dataKey="period_start" {...xAxisProps} tickFormatter={label} />
        <YAxis {...yAxisProps} tickFormatter={(v: number) => formatEur(v, 0, false)} />
        <Tooltip
          cursor={{ stroke: CHART.cursor }}
          content={(props) => {
            const d = hoveredDatum<Datum>(props);
            if (!d) return null;
            return (
              <TooltipBox
                title={fullLabel(d.period_start)}
                rows={[
                  { label: "average", value: formatEur(d.average), color: CHART.price },
                  { label: "lowest hour", value: formatEur(d.min) },
                  { label: "highest hour", value: formatEur(d.max) },
                ]}
                note={`${d.hours} priced hours`}
              />
            );
          }}
        />
        <Area
          dataKey="range"
          stroke="none"
          fill={CHART.price}
          fillOpacity={0.12}
          isAnimationActive={false}
          activeDot={false}
        />
        <Line
          dataKey="average"
          stroke={CHART.price}
          strokeWidth={2}
          dot={false}
          activeDot={activeDot(CHART.price)}
          isAnimationActive={false}
        />
      </ComposedChart>
    </ChartCard>
  );
}
