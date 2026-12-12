import { CircleAlert, Database, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import type { Basis, Severity } from "../../types/api";

type Tone = "neutral" | "teal" | "amber" | "red" | "blue";

const TONES: Record<Tone, string> = {
  neutral: "bg-slate-500/10 text-slate-300 ring-slate-500/30",
  teal: "bg-teal-400/10 text-teal-300 ring-teal-400/30",
  amber: "bg-amber-400/10 text-amber-300 ring-amber-400/30",
  red: "bg-red-400/10 text-red-300 ring-red-400/30",
  blue: "bg-sky-400/10 text-sky-300 ring-sky-400/30",
};

export function Badge({
  tone = "neutral",
  icon: Icon,
  children,
  title,
}: {
  tone?: Tone;
  icon?: LucideIcon;
  children: ReactNode;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}
    >
      {Icon && <Icon className="size-3.5" aria-hidden />}
      {children}
    </span>
  );
}

const BASIS: Record<Basis, { label: string; tone: Tone; title: string }> = {
  measured: {
    label: "Measured",
    tone: "teal",
    title: "A value from the dataset (real published data).",
  },
  calculated: {
    label: "Calculated",
    tone: "neutral",
    title: "Computed by the backend from the dataset (averages, extremes, shares).",
  },
  estimated: {
    label: "Estimated",
    tone: "amber",
    title: "Model output or a value that depends on a stated assumption; not an observed value.",
  },
};

export function BasisBadge({ basis }: { basis: Basis }) {
  const b = BASIS[basis];
  return (
    <Badge tone={b.tone} title={b.title}>
      {b.label}
    </Badge>
  );
}

/** Marks real historical data, so nobody mistakes it for a live feed. */
export function HistoricalBadge({ children = "Historical data" }: { children?: ReactNode }) {
  return (
    <Badge
      tone="blue"
      icon={Database}
      title="Real published data from the FINKI Energy Time Series. Not a live feed."
    >
      {children}
    </Badge>
  );
}

// Severity uses the reserved status colors, always together with an icon and a text label.
export const SEVERITY: Record<Severity, { label: string; color: string; icon: LucideIcon }> = {
  high: { label: "High", color: "var(--color-status-critical)", icon: OctagonAlert },
  medium: { label: "Medium", color: "var(--color-status-serious)", icon: TriangleAlert },
  low: { label: "Low", color: "var(--color-status-warning)", icon: CircleAlert },
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  const s = SEVERITY[severity];
  const Icon = s.icon;
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium text-slate-200">
      <Icon className="size-4" style={{ color: s.color }} aria-hidden />
      {s.label}
    </span>
  );
}
