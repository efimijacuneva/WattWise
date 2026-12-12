// Chart color roles for the dark navy surface (#0f1e33). Validated with the dataviz palette
// validator in dark mode: the six market hues pass CVD separation (worst adjacent ΔE 10.1)
// and the normal-vision floor (worst ΔE 21.1) in the order below; price vs forecast passes
// too (CVD ΔE 12.8). Every chart also has a legend or a title naming its series, and a table.
//
// Colors follow the entity:
//   price of the selected market (single-market charts)  -> teal
//   forecast                                             -> orange
//   solar production                                     -> amber
//   usual / expected values, other markets for context   -> neutral gray (not a series slot)
//   markets in the comparison chart                      -> one fixed hue per market

export const CHART = {
  price: "#00a888",
  forecast: "#e76624",
  solar: "#d28e05",
  baseline: "#94a3b8",
  context: "#475d7d",
  surface: "#0f1e33",
  grid: "#1d3150",
  axis: "#2a4266",
  tickText: "#8aa0bd",
  cursor: "#3a5578",
  hoverWash: "rgba(148, 163, 184, 0.08)",
} as const;

/** Fixed hue per market in the comparison chart (validated order). */
export const MARKET_COLORS: Record<string, string> = {
  MK: "#00a888",
  RS: "#d28e05",
  BG: "#338ced",
  GR: "#e24d8b",
  HU: "#0aac23",
  RO: "#9887ef",
};

export const STATUS = {
  critical: "#dc3c3d",
  serious: "#f18a59",
  warning: "#fbb315",
} as const;

const AXIS_TICK = { fill: CHART.tickText, fontSize: 11 };

export const xAxisProps = {
  stroke: CHART.axis,
  tick: AXIS_TICK,
  tickLine: false,
  minTickGap: 16,
} as const;

export const yAxisProps = {
  stroke: CHART.axis,
  tick: AXIS_TICK,
  tickLine: false,
  axisLine: false,
  width: 52,
} as const;

export const gridProps = { stroke: CHART.grid, vertical: false } as const;

export const BAR_RADIUS: [number, number, number, number] = [4, 4, 0, 0];
export const MAX_BAR_SIZE = 24;

/** Active (hovered) point on a line: 8px dot with a 2px surface ring. */
export const activeDot = (color: string) => ({
  r: 4,
  fill: color,
  stroke: CHART.surface,
  strokeWidth: 2,
});
