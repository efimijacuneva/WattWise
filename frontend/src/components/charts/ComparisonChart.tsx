import { CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";

import type { MarketComparison } from "../../types/api";
import { formatDate, formatDateShort, formatEur, formatMonth } from "../../utils/format";
import { ChartCard, type LegendItem } from "./ChartCard";
import { TooltipBox, hoveredDatum } from "./ChartTooltip";
import { CHART, MARKET_COLORS, activeDot, gridProps, xAxisProps, yAxisProps } from "./theme";

type Datum = { period_start: string } & Record<string, number | null | string>;

/** Average price per day (or month) of several markets over their common hours. */
export function ComparisonChart({
  comparison,
  dimmed = false,
}: {
  comparison: MarketComparison;
  dimmed?: boolean;
}) {
  const codes = comparison.markets.map((m) => m.code);
  const labelOf = Object.fromEntries(comparison.markets.map((m) => [m.code, m.label]));
  const monthly = comparison.trend_resolution === "month";
  const data: Datum[] = comparison.trend.map((p) => ({ period_start: p.period_start, ...p.values }));
  const legend: LegendItem[] = codes.map((code) => ({
    label: labelOf[code],
    color: MARKET_COLORS[code] ?? CHART.baseline,
    shape: "line",
  }));
  const tick = (d: string) => (monthly ? formatMonth(d) : formatDateShort(d));

  return (
    <ChartCard
      title={monthly ? "Monthly average price by market" : "Daily average price by market"}
      subtitle="Same hours in every market (EUR/MWh)"
      legend={legend}
      height={300}
      dimmed={dimmed}
      rows={comparison.trend}
      rowKey={(p) => p.period_start}
      columns={[
        { key: "d", header: monthly ? "Month" : "Day", render: (p) => (monthly ? formatMonth(p.period_start) : formatDate(p.period_start)) },
        ...codes.map((code) => ({
          key: code,
          header: code,
          align: "right" as const,
          render: (p: MarketComparison["trend"][number]) => formatEur(p.values[code], 2, false),
        })),
      ]}
    >
      <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid {...gridProps} />
        <XAxis dataKey="period_start" {...xAxisProps} tickFormatter={tick} />
        <YAxis {...yAxisProps} tickFormatter={(v: number) => formatEur(v, 0, false)} />
        <Tooltip
          cursor={{ stroke: CHART.cursor }}
          content={(props) => {
            const d = hoveredDatum<Datum>(props);
            if (!d) return null;
            const rows = codes
              .map((code) => ({ code, value: d[code] as number | null }))
              .sort((a, b) => (b.value ?? -Infinity) - (a.value ?? -Infinity))
              .map(({ code, value }) => ({
                label: labelOf[code],
                value: formatEur(value),
                color: MARKET_COLORS[code] ?? CHART.baseline,
              }));
            return <TooltipBox title={monthly ? formatMonth(d.period_start) : formatDate(d.period_start)} rows={rows} />;
          }}
        />
        {codes.map((code) => (
          <Line
            key={code}
            dataKey={code}
            name={labelOf[code]}
            stroke={MARKET_COLORS[code] ?? CHART.baseline}
            strokeWidth={code === comparison.reference ? 2.5 : 1.75}
            dot={false}
            activeDot={activeDot(MARKET_COLORS[code] ?? CHART.baseline)}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ChartCard>
  );
}
