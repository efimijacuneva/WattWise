import { ChartColumn, Table2 } from "lucide-react";
import { useState, type ReactElement, type ReactNode } from "react";
import { ResponsiveContainer } from "recharts";

import { DataTable, type Column } from "./DataTable";

export interface LegendItem {
  label: string;
  color: string;
  shape: "line" | "rect" | "dot" | "band";
}

/** Legend keys mirror the mark: a stroke for lines, a block for bars, a dot for markers. */
function LegendKey({ item }: { item: LegendItem }) {
  if (item.shape === "line") {
    return <span className="h-0.5 w-4 rounded-full" style={{ background: item.color }} aria-hidden />;
  }
  if (item.shape === "dot") {
    return <span className="size-2.5 rounded-full" style={{ background: item.color }} aria-hidden />;
  }
  if (item.shape === "band") {
    return (
      <span
        className="h-2.5 w-4 rounded-sm"
        style={{ background: item.color, opacity: 0.3 }}
        aria-hidden
      />
    );
  }
  return <span className="size-2.5 rounded-sm" style={{ background: item.color }} aria-hidden />;
}

function Legend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-300">
      {items.map((item) => (
        <li key={item.label} className="inline-flex items-center gap-1.5">
          <LegendKey item={item} />
          {item.label}
        </li>
      ))}
    </ul>
  );
}

/**
 * A chart with a title, legend, and a table view of the same data, so no value is reachable
 * only by hovering. While new data loads, the previous render stays in place, dimmed.
 */
export function ChartCard<T>({
  title,
  subtitle,
  legend,
  alwaysShowLegend = false,
  toolbar,
  columns,
  rows,
  rowKey,
  height = 280,
  dimmed = false,
  children,
}: {
  title: string;
  subtitle?: ReactNode;
  legend?: LegendItem[];
  /** Show the legend even with a single series (e.g. to name a band or a marker). */
  alwaysShowLegend?: boolean;
  toolbar?: ReactNode;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T, index: number) => string;
  height?: number;
  dimmed?: boolean;
  children: ReactElement;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");

  return (
    <section className="rounded-xl border border-ink-700 bg-ink-850">
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {toolbar}
          <div className="inline-flex rounded-lg border border-ink-700 bg-ink-900 p-0.5">
            <button
              type="button"
              onClick={() => setView("chart")}
              aria-pressed={view === "chart"}
              title="Chart view"
              className={`rounded-md p-1 ${view === "chart" ? "bg-ink-700 text-teal-300" : "text-slate-400 hover:text-slate-100"}`}
            >
              <ChartColumn className="size-4" aria-hidden />
              <span className="sr-only">Chart view</span>
            </button>
            <button
              type="button"
              onClick={() => setView("table")}
              aria-pressed={view === "table"}
              title="Table view"
              className={`rounded-md p-1 ${view === "table" ? "bg-ink-700 text-teal-300" : "text-slate-400 hover:text-slate-100"}`}
            >
              <Table2 className="size-4" aria-hidden />
              <span className="sr-only">Table view</span>
            </button>
          </div>
        </div>
      </div>

      {legend && (legend.length > 1 || alwaysShowLegend) && view === "chart" && (
        <div className="px-5 pt-3">
          <Legend items={legend} />
        </div>
      )}

      <div className={`px-3 pb-4 pt-3 transition-opacity ${dimmed ? "opacity-50" : ""}`}>
        {view === "chart" ? (
          <div style={{ height }}>
            <ResponsiveContainer width="100%" height="100%">
              {children}
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="px-2">
            <DataTable columns={columns} rows={rows} rowKey={rowKey} caption={title} maxHeight={height + 40} />
          </div>
        )}
      </div>

    </section>
  );
}
