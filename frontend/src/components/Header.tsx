import { NavLink } from "react-router-dom";
import { api } from "../api/client";
import type { Status } from "../api/types";
import { useApi, type Loadable } from "../api/useApi";

import { useSite } from "../state/SiteContext";

export const PAGES = [
  { path: "/onboard", label: "Onboard" },
  { path: "/tariff", label: "Tariff" },
  { path: "/reality", label: "Reality" },
  { path: "/tomorrow", label: "Tomorrow" },
  { path: "/plan", label: "Plan" },
  { path: "/advisor", label: "Advisor" },
  { path: "/impact", label: "Impact" },
  { path: "/assumptions", label: "Assumptions" },
] as const;

export function useServiceStatus() {
  return useApi(() => api.get<Status>("/status"), []);
}

export function Header({ status }: { status: Loadable<Status> }) {
  const { siteId } = useSite();
  let dotColor = "#b5a07a";
  let text = "Checking service…";
  if (status.state === "ready") {
    dotColor = status.data.llm_available ? "#00cec8" : "#ff9c5f";
    text = status.data.llm_available ? "API connected" : "API connected · AI unavailable";
  } else if (status.state === "failed") {
    dotColor = "#eb4203";
    text = "Service unreachable";
  }

  return (
    <header className="ss-sidebar">
      <div className="ss-brand-row">
        <NavLink to="/" className="ss-brand">
          <span className="ss-brand-dot" aria-hidden="true" />
          <span>SolarSense</span>
        </NavLink>
      </div>

      <nav aria-label="Main" className="ss-nav">
        {PAGES.map((p) => (
          <NavLink
            key={p.path}
            to={p.path}
            className={({ isActive }) => `ss-nav-link ${isActive ? "ss-nav-link-active" : ""}`}
          >
            {p.label}
          </NavLink>
        ))}
      </nav>

      <div className="ss-sidebar-footer">
        <div className="space-y-1.5">
          <div className="hidden text-xs font-medium lg:block" style={{ color: "var(--ss-sidebar-muted)" }}>
            Site: <span style={{ color: "var(--ss-text)" }}>{siteId.replaceAll("_", " ")}</span>
          </div>
          <div className="ss-status-line" data-testid="service-status">
            <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: dotColor }} aria-hidden />
            <span className="ss-status-label">{text}</span>
          </div>
        </div>
      </div>
    </header>
  );
}
