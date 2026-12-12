import { formatDateShort, formatTime, instantMs } from "../../utils/format";

const HOUR_MS = 3_600_000;

interface TimeAxis {
  ticks: number[];
  format: (t: number) => string;
}

const timeOf = (iso: string) => iso.slice(11, 16); // "HH:MM" of "YYYY-MM-DDTHH:MM:SS±hh:mm"

/**
 * Builds x-axis ticks for an hourly chart. Points are positioned by their true instant (so a
 * daylight-saving day is 23 or 25 hours wide), while tick labels come from the timestamps'
 * own wall-clock text, i.e. local time in North Macedonia rather than the viewer's.
 */
export function buildTimeAxis(isos: string[], maxTicks = 7): TimeAxis {
  let candidates = isos.filter((iso) => timeOf(iso) === "00:00");
  if (candidates.length < 3) {
    candidates = isos.filter((iso) => ["00:00", "06:00", "12:00", "18:00"].includes(timeOf(iso)));
  }
  const step = Math.max(1, Math.ceil(candidates.length / maxTicks));
  const labels = new Map<number, string>();
  candidates.forEach((iso, index) => {
    if (index % step === 0) {
      labels.set(instantMs(iso), timeOf(iso) === "00:00" ? formatDateShort(iso) : formatTime(iso));
    }
  });
  return { ticks: [...labels.keys()], format: (t: number) => labels.get(t) ?? "" };
}

/**
 * Inserts an empty point after every gap longer than one step, so lines break where data is
 * missing instead of drawing a straight segment across it.
 */
export function insertGaps<T extends { t: number }>(
  points: T[],
  makeGap: (t: number) => T,
  stepMs = HOUR_MS,
): T[] {
  const result: T[] = [];
  points.forEach((point, index) => {
    const previous = points[index - 1];
    if (previous && point.t - previous.t > stepMs * 1.5) result.push(makeGap(previous.t + stepMs));
    result.push(point);
  });
  return result;
}
