import type { ReactNode } from "react";

import type { Basis } from "../../types/api";
import { BasisBadge } from "./Badge";

/** Stat tile: label, value, optional context line, and where the number comes from. */
export function KpiCard({
  label,
  value,
  context,
  basis,
  dimmed = false,
}: {
  label: string;
  value: ReactNode;
  context?: ReactNode;
  basis?: Basis;
  dimmed?: boolean;
}) {
  return (
    <div
      className={`rounded-xl border border-ink-700 bg-ink-850 px-4 py-3.5 transition-opacity ${dimmed ? "opacity-60" : ""}`}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium text-slate-400">{label}</p>
        {basis && <BasisBadge basis={basis} />}
      </div>
      <p className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-50 tabular-nums">{value}</p>
      {context && <div className="mt-1 text-xs text-slate-400">{context}</div>}
    </div>
  );
}

export function KpiGrid({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">{children}</div>;
}
