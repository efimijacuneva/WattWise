import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, Tooltip, XAxis, YAxis } from "recharts";

import type { PriceForecast } from "../../types/api";
import { formatDateTime, formatEur, instantMs } from "../../utils/format";
import { ChartCard, type LegendItem } from "./ChartCard";
import { TooltipBox, hoveredDatum } from "./ChartTooltip";
import { CHART, activeDot, gridProps, xAxisProps, yAxisProps } from "./theme";
import { buildTimeAxis, insertGaps } from "./timeAxis";

interface Datum {
  t: number;
  iso: string;
  history: number | null;
  actual: number | null;
  forecast: number | null;
  band: [number, number] | null;
}

/** Recent prices, the forecast with its empirical range, and (backtest view) the actual prices. */
export function ForecastChart({ forecast, dimmed = false }: { forecast: PriceForecast; dimmed?: boolean }) {
  const history: Datum[] = forecast.history.map((p) => ({
    t: instantMs(p.timestamp),
    iso: p.timestamp,
    history: p.price,
    actual: null,
    forecast: null,
    band: null,
  }));
  const future: Datum[] = forecast.points.map((p) => ({
    t: instantMs(p.timestamp),
    iso: p.timestamp,
    history: null,
    actual: p.actual,
    forecast: p.forecast,
    band: p.lower !== null && p.upper !== null ? [p.lower, p.upper] : null,
  }));
  const data = insertGaps([...history, ...future], (t) => ({
    t,
    iso: "",
    history: null,
    actual: null,
    forecast: null,
    band: null,
  }));
  const axis = buildTimeAxis([...forecast.history, ...forecast.points].map((p) => p.timestamp));
  const origin = instantMs(forecast.issued_at);
  const hasBand = forecast.interval_level !== null;
  const level = forecast.interval_level ? `${Math.round(forecast.interval_level * 100)} %` : "";

  const legend: LegendItem[] = [
    { label: "Published price", color: CHART.price, shape: "line" },
    { label: "Forecast", color: CHART.forecast, shape: "line" },
  ];
  if (hasBand) legend.push({ label: `${level} range (from backtest errors)`, color: CHART.forecast, shape: "band" });

  return (
    <ChartCard
      title={forecast.is_backtest ? "Forecast vs published prices" : "Price forecast after the end of the data"}
      subtitle={`${forecast.market.label}, hourly, EUR/MWh · model fitted on prices before ${formatDateTime(forecast.issued_at)}`}
      legend={legend}
      height={320}
      dimmed={dimmed}
      rows={forecast.points}
      rowKey={(p) => p.timestamp}
      columns={[
        { key: "t", header: "Hour (local)", render: (p) => formatDateTime(p.timestamp) },
        { key: "f", header: "Forecast", align: "right", render: (p) => formatEur(p.forecast, 2, false) },
        { key: "l", header: "Range low", align: "right", render: (p) => formatEur(p.lower, 2, false) },
        { key: "u", header: "Range high", align: "right", render: (p) => formatEur(p.upper, 2, false) },
        { key: "a", header: "Published", align: "right", render: (p) => formatEur(p.actual, 2, false) },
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
        <ReferenceLine
          x={origin}
          stroke={CHART.baseline}
          strokeDasharray="3 3"
          label={{ value: "Forecast start", position: "insideTopLeft", fill: CHART.tickText, fontSize: 11 }}
        />
        <Tooltip
          cursor={{ stroke: CHART.cursor }}
          content={(props) => {
            const d = hoveredDatum<Datum>(props);
            if (!d || !d.iso) return null;
            const rows = [];
            if (d.history !== null) rows.push({ label: "published", value: formatEur(d.history), color: CHART.price });
            if (d.forecast !== null) rows.push({ label: "forecast", value: formatEur(d.forecast), color: CHART.forecast });
            if (d.band) rows.push({ label: `${level} range`, value: `${formatEur(d.band[0], 0, false)}–${formatEur(d.band[1], 0)}` });
            if (d.actual !== null) rows.push({ label: "published", value: formatEur(d.actual), color: CHART.price });
            return <TooltipBox title={formatDateTime(d.iso)} rows={rows} />;
          }}
        />
        {hasBand && (
          <Area dataKey="band" stroke="none" fill={CHART.forecast} fillOpacity={0.12} isAnimationActive={false} activeDot={false} />
        )}
        <Line dataKey="history" stroke={CHART.price} strokeWidth={2} dot={false} activeDot={activeDot(CHART.price)} isAnimationActive={false} />
        <Line dataKey="actual" stroke={CHART.price} strokeWidth={2} dot={false} activeDot={activeDot(CHART.price)} isAnimationActive={false} />
        <Line
          dataKey="forecast"
          stroke={CHART.forecast}
          strokeWidth={2}
          strokeDasharray="6 3"
          dot={false}
          activeDot={activeDot(CHART.forecast)}
          isAnimationActive={false}
        />
      </ComposedChart>
    </ChartCard>
  );
}
