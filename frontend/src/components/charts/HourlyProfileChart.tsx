import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, Tooltip, XAxis, YAxis } from "recharts";

import type { HourlyProfilePoint } from "../../types/api";
import { formatEur, formatHour } from "../../utils/format";
import { SegmentedControl } from "../ui/SegmentedControl";
import { ChartCard, type LegendItem } from "./ChartCard";
import { TooltipBox, hoveredDatum } from "./ChartTooltip";
import { CHART, activeDot, gridProps, xAxisProps, yAxisProps } from "./theme";

const WEEKEND = "#338ced";

interface Datum extends HourlyProfilePoint {
  band: [number, number];
}

/** Average price per hour of the day, with the 10–90 % range, or weekdays vs weekends. */
export function HourlyProfileChart({
  title,
  subtitle,
  points,
  height = 260,
  dimmed = false,
}: {
  title: string;
  subtitle?: string;
  points: HourlyProfilePoint[];
  height?: number;
  dimmed?: boolean;
}) {
  const [mode, setMode] = useState<"all" | "split">("all");
  const data: Datum[] = points.map((p) => ({ ...p, band: [p.p10, p.p90] }));
  const legend: LegendItem[] =
    mode === "all"
      ? [
          { label: "Average", color: CHART.price, shape: "line" },
          { label: "10–90 % of hours", color: CHART.price, shape: "band" },
        ]
      : [
          { label: "Weekdays", color: CHART.price, shape: "line" },
          { label: "Weekends", color: WEEKEND, shape: "line" },
        ];

  return (
    <ChartCard
      title={title}
      subtitle={subtitle}
      legend={legend}
      height={height}
      dimmed={dimmed}
      toolbar={
        <SegmentedControl
          label="Profile view"
          value={mode}
          onChange={setMode}
          options={[
            { value: "all", label: "All days" },
            { value: "split", label: "Weekday vs weekend" },
          ]}
        />
      }
      rows={points}
      rowKey={(p) => String(p.hour)}
      columns={[
        { key: "h", header: "Hour", render: (p) => formatHour(p.hour) },
        { key: "avg", header: "Average (EUR/MWh)", align: "right", render: (p) => formatEur(p.average, 2, false) },
        { key: "p10", header: "10th pct.", align: "right", render: (p) => formatEur(p.p10, 2, false) },
        { key: "p90", header: "90th pct.", align: "right", render: (p) => formatEur(p.p90, 2, false) },
        { key: "wd", header: "Weekdays", align: "right", render: (p) => formatEur(p.weekday_average, 2, false) },
        { key: "we", header: "Weekends", align: "right", render: (p) => formatEur(p.weekend_average, 2, false) },
      ]}
    >
      <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid {...gridProps} />
        <XAxis dataKey="hour" {...xAxisProps} tickFormatter={(h: number) => formatHour(h)} interval={2} />
        <YAxis {...yAxisProps} tickFormatter={(v: number) => formatEur(v, 0, false)} />
        <Tooltip
          cursor={{ stroke: CHART.cursor }}
          content={(props) => {
            const d = hoveredDatum<Datum>(props);
            if (!d) return null;
            const rows =
              mode === "all"
                ? [
                    { label: "average", value: formatEur(d.average), color: CHART.price },
                    { label: "10th–90th percentile", value: `${formatEur(d.p10, 0, false)}–${formatEur(d.p90, 0)}` },
                  ]
                : [
                    { label: "weekdays", value: formatEur(d.weekday_average), color: CHART.price },
                    { label: "weekends", value: formatEur(d.weekend_average), color: WEEKEND },
                  ];
            return <TooltipBox title={`${formatHour(d.hour)}–${formatHour((d.hour + 1) % 24)}`} rows={rows} />;
          }}
        />
        {mode === "all" ? (
          <>
            <Area dataKey="band" stroke="none" fill={CHART.price} fillOpacity={0.12} isAnimationActive={false} activeDot={false} />
            <Line dataKey="average" stroke={CHART.price} strokeWidth={2} dot={false} activeDot={activeDot(CHART.price)} isAnimationActive={false} />
          </>
        ) : (
          <>
            <Line dataKey="weekday_average" stroke={CHART.price} strokeWidth={2} dot={false} activeDot={activeDot(CHART.price)} isAnimationActive={false} connectNulls />
            <Line dataKey="weekend_average" stroke={WEEKEND} strokeWidth={2} dot={false} activeDot={activeDot(WEEKEND)} isAnimationActive={false} connectNulls />
          </>
        )}
      </ComposedChart>
    </ChartCard>
  );
}
