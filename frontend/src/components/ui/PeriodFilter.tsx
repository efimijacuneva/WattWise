import { CalendarRange } from "lucide-react";

import type { DateBounds, PeriodPreset, PeriodSelection } from "../../hooks/usePeriod";
import { resolvePeriod } from "../../hooks/usePeriod";
import { daysBetween, formatDate } from "../../utils/format";
import { SegmentedControl } from "./SegmentedControl";

const PRESETS: { value: PeriodPreset; label: string }[] = [
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
  { value: "90d", label: "90 days" },
  { value: "1y", label: "1 year" },
  { value: "all", label: "All" },
  { value: "custom", label: "Custom" },
];

const inputClass =
  "rounded-md border border-ink-600 bg-ink-900 px-2 py-1 text-xs text-slate-100 [color-scheme:dark]";

/**
 * Date-range filter. Relative presets count back from the last day in the dataset (not from
 * today), because the data is historical.
 */
export function PeriodFilter({
  value,
  onChange,
  bounds,
}: {
  value: PeriodSelection;
  onChange: (value: PeriodSelection) => void;
  bounds: DateBounds | null;
}) {
  const resolved = resolvePeriod(value, bounds);

  const choosePreset = (preset: PeriodPreset) => {
    if (preset === "custom") onChange({ preset, start: resolved.start, end: resolved.end });
    else onChange({ preset });
  };

  return (
    <div className="flex flex-wrap items-center gap-3">
      <SegmentedControl label="Period" options={PRESETS} value={value.preset} onChange={choosePreset} />
      {value.preset === "custom" && bounds && (
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <label className="sr-only" htmlFor="period-start">
            Start date
          </label>
          <input
            id="period-start"
            type="date"
            className={inputClass}
            min={bounds.first}
            max={value.end ?? bounds.last}
            value={value.start ?? bounds.first}
            onChange={(e) => e.target.value && onChange({ ...value, start: e.target.value })}
          />
          <span aria-hidden>–</span>
          <label className="sr-only" htmlFor="period-end">
            End date
          </label>
          <input
            id="period-end"
            type="date"
            className={inputClass}
            min={value.start ?? bounds.first}
            max={bounds.last}
            value={value.end ?? bounds.last}
            onChange={(e) => e.target.value && onChange({ ...value, end: e.target.value })}
          />
        </div>
      )}
      {resolved.start && resolved.end && (
        <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
          <CalendarRange className="size-3.5" aria-hidden />
          {formatDate(resolved.start)} – {formatDate(resolved.end)} ({daysBetween(resolved.start, resolved.end)} days)
        </span>
      )}
    </div>
  );
}
