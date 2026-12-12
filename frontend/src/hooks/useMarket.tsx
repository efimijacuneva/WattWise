import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import type { MarketInfo } from "../types/api";
import { useMeta } from "./queries";

const STORAGE_KEY = "wattwise.market";
const DEFAULT_MARKET = "MK";

interface MarketState {
  market: string;
  setMarket: (code: string) => void;
  info: MarketInfo | undefined;
  markets: MarketInfo[];
}

const MarketContext = createContext<MarketState | null>(null);

function readStored(): string {
  try {
    return window.localStorage.getItem(STORAGE_KEY) ?? DEFAULT_MARKET;
  } catch {
    return DEFAULT_MARKET;
  }
}

/** The market the pages focus on (global selector in the top bar, remembered locally). */
export function MarketProvider({ children }: { children: ReactNode }) {
  const meta = useMeta();
  const [stored, setStored] = useState<string>(readStored);
  const markets = meta.data?.markets ?? [];
  // Fall back to the default when a remembered market is no longer available.
  const market = markets.length === 0 || markets.some((m) => m.code === stored) ? stored : DEFAULT_MARKET;

  const setMarket = useCallback((code: string) => {
    setStored(code);
    try {
      window.localStorage.setItem(STORAGE_KEY, code);
    } catch {
      // Storage can be unavailable (private mode); the choice then lasts for the session.
    }
  }, []);

  const value = useMemo(
    () => ({ market, setMarket, info: markets.find((m) => m.code === market), markets }),
    [market, setMarket, markets],
  );
  return <MarketContext.Provider value={value}>{children}</MarketContext.Provider>;
}

export function useMarket(): MarketState {
  const context = useContext(MarketContext);
  if (!context) throw new Error("useMarket must be used inside MarketProvider");
  return context;
}
