import {
  ChartLine,
  ChartSpline,
  Database,
  LayoutDashboard,
  Sparkles,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

import { useHealth, useMeta } from "../hooks/queries";
import { useMarket } from "../hooks/useMarket";
import { formatDate, localDate } from "../utils/format";

const NAV: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/prices", label: "Price Analysis", icon: ChartLine },
  { to: "/forecast", label: "Forecasting", icon: ChartSpline },
  { to: "/assistant", label: "AI Energy Assistant", icon: Sparkles },
  { to: "/sources", label: "Data Sources", icon: Database },
];

function MarketSelect() {
  const { market, setMarket, markets } = useMarket();
  if (markets.length === 0) return null;
  return (
    <label className="flex items-center gap-2 text-xs text-slate-400">
      <span className="hidden sm:inline">Market</span>
      <select
        value={market}
        onChange={(e) => setMarket(e.target.value)}
        className="rounded-md border border-ink-600 bg-ink-850 px-2 py-1.5 text-sm font-medium text-slate-100 [color-scheme:dark] hover:border-teal-400/50"
      >
        {markets.map((m) => (
          <option key={m.code} value={m.code}>
            {m.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function DataStatus() {
  const { info } = useMarket();
  if (!info) return null;
  return (
    <span
      className="hidden items-center gap-1.5 rounded-md bg-sky-400/10 px-2 py-1 text-xs text-sky-200 ring-1 ring-inset ring-sky-400/25 md:inline-flex"
      title="Real published day-ahead prices from the FINKI Energy Time Series (Ember / ENTSO-E). Not a live feed."
    >
      <Database className="size-3.5" aria-hidden />
      Historical data · {info.exchange} prices to {formatDate(localDate(info.last_hour))}
    </span>
  );
}

function ServiceStatus() {
  const health = useHealth();
  const meta = useMeta();
  const apiOk = health.data?.status === "ok";
  const apiLabel = health.isError ? "API offline" : apiOk ? "API online" : health.data ? "Data unavailable" : "Connecting…";
  const ai = meta.data?.llm_configured
    ? `AI: ${meta.data.llm_model ?? "LLM"}`
    : "AI: deterministic mode";
  return (
    <div className="flex items-center gap-3 text-xs text-slate-400">
      <span className="inline-flex items-center gap-1.5" title={health.data?.data_message ?? undefined}>
        <span
          className={`size-2 rounded-full ${apiOk ? "bg-emerald-400" : health.isError || health.data ? "bg-red-400" : "bg-slate-500"}`}
          aria-hidden
        />
        {apiLabel}
      </span>
      <span
        className="hidden lg:inline"
        title={
          meta.data?.llm_configured
            ? "Answers are phrased by the configured model (VEZILKA LiteLLM) from backend facts."
            : "No LLM configured: the assistant answers deterministically from backend facts."
        }
      >
        {ai}
      </span>
    </div>
  );
}

export default function AppLayout() {
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-ink-700 bg-ink-900 lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <div className="flex size-8 items-center justify-center rounded-lg bg-teal-400/15 text-teal-300 ring-1 ring-teal-400/30">
            <Zap className="size-4.5" aria-hidden />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-50">WattWise</p>
            <p className="text-[11px] text-slate-400">Energy market intelligence</p>
          </div>
        </div>
        <nav className="flex-1 space-y-1 px-3" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-teal-400/10 text-teal-200 ring-1 ring-inset ring-teal-400/25"
                    : "text-slate-400 hover:bg-ink-800 hover:text-slate-100"
                }`
              }
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-ink-700 px-5 py-4 text-[11px] leading-relaxed text-slate-500">
          Data: FINKI Energy Time Series: Ember / ENTSO-E day-ahead prices, SolarMagix PV. North
          Macedonia and neighbours.
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-ink-700 bg-ink-950/90 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-2 lg:hidden">
              <Zap className="size-4 text-teal-300" aria-hidden />
              <span className="text-sm font-semibold text-slate-50">WattWise</span>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <MarketSelect />
              <DataStatus />
            </div>
            <ServiceStatus />
          </div>
          <nav className="flex gap-1 overflow-x-auto px-3 pb-2 lg:hidden" aria-label="Main (mobile)">
            {NAV.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `inline-flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium ${
                    isActive ? "bg-teal-400/10 text-teal-200" : "text-slate-400"
                  }`
                }
              >
                <Icon className="size-3.5" aria-hidden />
                {label}
              </NavLink>
            ))}
          </nav>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
