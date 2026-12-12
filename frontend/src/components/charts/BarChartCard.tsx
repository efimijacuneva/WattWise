import { Bar, BarChart, CartesianGrid, Cell, Tooltip, XAxis, YAxis } from "recharts";

import { ChartCard } from "./ChartCard";
import { TooltipBox, hoveredDatum } from "./ChartTooltip";
import { BAR_RADIUS, CHART, MAX_BAR_SIZE, gridProps, xAxisProps, yAxisProps } from "./theme";

interface BarDatum {
  key: string;
  label: string; // axis label
  title: string; // tooltip title
  value: number | null;
  highlight?: boolean;
  note?: string;
}

/**
 * Simple one-series bar chart. With ``highlight`` the highlighted bar takes the series color and
 * the others recede to the context gray (e.g. the selected market among its neighbours).
 */
export function BarChartCard({
  title,
  subtitle,
  data,
  color = CHART.price,
  valueLabel,
  format,
  axisFormat,
  height = 240,
  dimmed = false,
  interval,
}: {
  title: string;
  subtitle?: string;
  data: BarDatum[];
  color?: string;
  valueLabel: string;
  format: (value: number | null) => string;
  axisFormat?: (value: number) => string;
  height?: number;
  dimmed?: boolean;
  interval?: number | "preserveStartEnd";
}) {
  const anyHighlight = data.some((d) => d.highlight);
  const fillOf = (d: BarDatum) => (!anyHighlight || d.highlight ? color : CHART.context);
  return (
    <ChartCard
      title={title}
      subtitle={subtitle}
      height={height}
      dimmed={dimmed}
      rows={data}
      rowKey={(d) => d.key}
      columns={[
        { key: "l", header: "", render: (d) => d.title },
        { key: "v", header: valueLabel, align: "right", render: (d) => format(d.value) },
      ]}
    >
      <BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid {...gridProps} />
        <XAxis dataKey="label" {...xAxisProps} interval={interval ?? "preserveStartEnd"} />
        <YAxis {...yAxisProps} tickFormatter={axisFormat ?? ((v: number) => String(v))} />
        <Tooltip
          cursor={{ fill: CHART.hoverWash }}
          content={(props) => {
            const d = hoveredDatum<BarDatum>(props);
            if (!d) return null;
            return (
              <TooltipBox
                title={d.title}
                rows={[{ label: valueLabel, value: format(d.value), color: fillOf(d), shape: "rect" }]}
                note={d.note}
              />
            );
          }}
        />
        <Bar dataKey="value" radius={BAR_RADIUS} maxBarSize={MAX_BAR_SIZE} isAnimationActive={false}>
          {data.map((d) => (
            <Cell key={d.key} fill={fillOf(d)} />
          ))}
        </Bar>
      </BarChart>
    </ChartCard>
  );
}
