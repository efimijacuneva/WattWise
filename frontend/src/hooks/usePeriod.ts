import { useState } from "react";

import { addDays } from "../utils/format";

export type PeriodPreset = "7d" | "30d" | "90d" | "1y" | "all" | "custom";

export interface PeriodSelection {
  preset: PeriodPreset;
  start?: string;
  end?: string;
}

/** First and last local day with data ("YYYY-MM-DD"). */
export interface DateBounds {
  first: string;
  last: string;
}

const PRESET_DAYS: Record<Exclude<PeriodPreset, "all" | "custom">, number> = {
  "7d": 7,
  "30d": 30,
  "90d": 90,
  "1y": 365,
};

/**
 * Turns a selection into explicit dates. Relative presets count back from the LAST DAY IN THE
 * DATA, not from today: the datasets are historical.
 */
export function resolvePeriod(selection: PeriodSelection, bounds: DateBounds | null): {
  start?: string;
  end?: string;
} {
  if (!bounds) return {};
  if (selection.preset === "all") return { start: bounds.first, end: bounds.last };
  if (selection.preset === "custom") {
    return { start: selection.start ?? bounds.first, end: selection.end ?? bounds.last };
  }
  const start = addDays(bounds.last, -(PRESET_DAYS[selection.preset] - 1));
  return { start: start < bounds.first ? bounds.first : start, end: bounds.last };
}

export function usePeriod(initial: PeriodPreset = "30d") {
  return useState<PeriodSelection>({ preset: initial });
}
