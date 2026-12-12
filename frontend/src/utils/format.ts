// Formatting helpers. Timestamps arrive as ISO 8601 strings carrying the Europe/Skopje offset
// (e.g. "2026-11-19T15:00:00+01:00"); the wall-clock part of such a string is local time in
// North Macedonia, so it is displayed as written, whatever the viewer's own timezone.

const LOCALE = "en-GB";
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

interface WallClock {
  year: number;
  month: number; // 1-12
  day: number;
  hour: number;
  minute: number;
}

const ISO_PATTERN = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/;

function wallClock(iso: string): WallClock {
  const match = ISO_PATTERN.exec(iso);
  if (!match) throw new Error(`Unexpected timestamp format: ${iso}`);
  return {
    year: Number(match[1]),
    month: Number(match[2]),
    day: Number(match[3]),
    hour: match[4] ? Number(match[4]) : 0,
    minute: match[5] ? Number(match[5]) : 0,
  };
}

const pad = (value: number) => String(value).padStart(2, "0");

/** Local calendar date ("YYYY-MM-DD") of a timestamp with offset, or of a plain date string. */
export function localDate(iso: string): string {
  const w = wallClock(iso);
  return `${w.year}-${pad(w.month)}-${pad(w.day)}`;
}

export function addDays(date: string, days: number): string {
  const w = wallClock(date);
  const shifted = new Date(Date.UTC(w.year, w.month - 1, w.day + days));
  return shifted.toISOString().slice(0, 10);
}

/** Inclusive number of calendar days between two "YYYY-MM-DD" dates. */
export function daysBetween(start: string, end: string): number {
  const a = wallClock(start);
  const b = wallClock(end);
  const ms = Date.UTC(b.year, b.month - 1, b.day) - Date.UTC(a.year, a.month - 1, a.day);
  return Math.round(ms / 86_400_000) + 1;
}

export function formatDate(iso: string): string {
  const w = wallClock(iso);
  return `${w.day} ${MONTHS[w.month - 1]} ${w.year}`;
}

export function formatDateShort(iso: string): string {
  const w = wallClock(iso);
  return `${w.day} ${MONTHS[w.month - 1]}`;
}

export function formatMonth(iso: string): string {
  const w = wallClock(iso);
  return `${MONTHS[w.month - 1]} ${w.year}`;
}

export function formatTime(iso: string): string {
  const w = wallClock(iso);
  return `${pad(w.hour)}:${pad(w.minute)}`;
}

export function formatDateTime(iso: string): string {
  return `${formatDate(iso)}, ${formatTime(iso)}`;
}

export function weekdayOf(iso: string): string {
  const w = wallClock(iso);
  const jsDay = new Date(Date.UTC(w.year, w.month - 1, w.day)).getUTCDay(); // 0 = Sunday
  return WEEKDAYS_SHORT[(jsDay + 6) % 7];
}

export function formatHour(hour: number): string {
  return `${pad(hour)}:00`;
}

/** Milliseconds since the epoch: the true instant, used to position points on time axes. */
export function instantMs(iso: string): number {
  return Date.parse(iso);
}

const numberFormats = new Map<string, Intl.NumberFormat>();

function numberFormat(minDigits: number, maxDigits: number): Intl.NumberFormat {
  const key = `${minDigits}-${maxDigits}`;
  let format = numberFormats.get(key);
  if (!format) {
    format = new Intl.NumberFormat(LOCALE, {
      minimumFractionDigits: minDigits,
      maximumFractionDigits: maxDigits,
    });
    numberFormats.set(key, format);
  }
  return format;
}

const EMPTY = "—";

export function formatNumber(value: number | null | undefined, maxDigits = 1, minDigits = 0) {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  return numberFormat(Math.min(minDigits, maxDigits), maxDigits).format(value);
}

/** Price in EUR/MWh with a fixed number of decimals, so values line up in tables. */
export function formatEur(value: number | null | undefined, digits = 2, unit = true): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  const text = formatNumber(value, digits, digits);
  return unit ? `${text} EUR/MWh` : text;
}

export function formatSignedEur(value: number | null | undefined, digits = 2, unit = true): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${formatEur(Math.abs(value), digits, unit)}`;
}

/** Solar yield in kWh per kW of configured inverter capacity. */
export function formatYield(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  return `${formatNumber(value, digits, digits)} kWh/kW`;
}

/** Formats a ratio (0.273) as a percentage (27.3%). */
export function formatRatio(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  return `${formatNumber(value * 100, digits)}%`;
}

/** Formats a value that is already a percentage (-0.5) with an explicit sign. */
export function formatSignedPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${formatNumber(Math.abs(value), digits)}%`;
}

export function pluralize(count: number, singular: string, plural = `${singular}s`): string {
  return `${formatNumber(count, 0)} ${count === 1 ? singular : plural}`;
}
