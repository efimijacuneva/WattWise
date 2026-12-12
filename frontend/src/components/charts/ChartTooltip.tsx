import type { ReactNode } from "react";

interface TooltipRow {
  label: string;
  value: string;
  color?: string;
  shape?: "line" | "dot" | "rect";
}

/** The part of Recharts' tooltip props the custom tooltips use. */
interface TooltipState {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: unknown }>;
}

/** Returns the hovered data point, or null when the tooltip is inactive. */
export function hoveredDatum<T>(props: TooltipState): T | null {
  if (!props.active || !props.payload || props.payload.length === 0) return null;
  return (props.payload[0].payload as T | undefined) ?? null;
}

/**
 * Tooltip readout: values lead (strong), series names follow (secondary), each keyed with a
 * short stroke of the series color.
 */
export function TooltipBox({
  title,
  rows,
  note,
}: {
  title: string;
  rows: TooltipRow[];
  note?: ReactNode;
}) {
  return (
    <div className="min-w-44 rounded-lg border border-ink-600 bg-ink-950/95 px-3 py-2 text-xs shadow-xl">
      <p className="font-medium text-slate-400">{title}</p>
      <ul className="mt-1.5 space-y-1">
        {rows.map((row) => (
          <li key={row.label} className="flex items-center gap-2">
            {row.color ? (
              <span
                className={row.shape === "dot" ? "size-2 rounded-full" : row.shape === "rect" ? "size-2 rounded-sm" : "h-0.5 w-3 rounded-full"}
                style={{ background: row.color }}
                aria-hidden
              />
            ) : (
              <span className="w-3" aria-hidden />
            )}
            <span className="font-semibold tabular-nums text-slate-50">{row.value}</span>
            <span className="text-slate-400">{row.label}</span>
          </li>
        ))}
      </ul>
      {note && <p className="mt-1.5 max-w-60 text-slate-400">{note}</p>}
    </div>
  );
}
