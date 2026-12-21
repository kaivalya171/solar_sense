import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

interface SiteState {
  siteId: string;
  setSiteId: (id: string) => void;
}

const SiteContext = createContext<SiteState | null>(null);

export const DEFAULT_SITE_ID = "ajmer_school";

export function SiteProvider({ children, initialSiteId = DEFAULT_SITE_ID }: { children: ReactNode; initialSiteId?: string }) {
  const [siteId, setSiteId] = useState(initialSiteId);
  const value = useMemo(() => ({ siteId, setSiteId }), [siteId]);
  return <SiteContext.Provider value={value}>{children}</SiteContext.Provider>;
}

export function useSite(): SiteState {
  const ctx = useContext(SiteContext);
  if (!ctx) throw new Error("useSite must be used inside SiteProvider");
  return ctx;
}
