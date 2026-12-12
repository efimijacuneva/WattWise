import { Info, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

type NoticeTone = "info" | "warning";

const STYLES: Record<NoticeTone, { box: string; icon: LucideIcon; iconColor: string }> = {
  info: { box: "border-ink-700 bg-ink-900/60", icon: Info, iconColor: "text-sky-300" },
  warning: { box: "border-amber-400/30 bg-amber-400/5", icon: TriangleAlert, iconColor: "text-amber-300" },
};

export function Notice({
  tone = "info",
  title,
  children,
}: {
  tone?: NoticeTone;
  title?: string;
  children: ReactNode;
}) {
  const style = STYLES[tone];
  const Icon = style.icon;
  return (
    <div className={`flex gap-3 rounded-lg border px-4 py-3 text-sm text-slate-300 ${style.box}`}>
      <Icon className={`mt-0.5 size-4 shrink-0 ${style.iconColor}`} aria-hidden />
      <div className="min-w-0">
        {title && <p className="font-medium text-slate-100">{title}</p>}
        <div className={title ? "mt-0.5" : ""}>{children}</div>
      </div>
    </div>
  );
}

/** A compact list of caveats (limitations, assumptions, disclaimers) under a result. */
export function NoteList({ title, items }: { title?: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      {title && <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h3>}
      <ul className={`${title ? "mt-2" : ""} space-y-1.5 text-sm text-slate-400`}>
        {items.map((item) => (
          <li key={item} className="flex gap-2">
            <span className="mt-2 size-1 shrink-0 rounded-full bg-slate-500" aria-hidden />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
