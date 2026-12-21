import { useEffect, useState } from "react";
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
  const [dark, setDark] = useState(() => {
    try {
      return localStorage.getItem("solarsense_appearance") === "dark";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    document.documentElement.classList.toggle("ss-dark", dark);
    try {
      localStorage.setItem("solarsense_appearance", dark ? "dark" : "light");
    } catch {
      // Ignore storage failures in restricted contexts
    }
  }, [dark]);

  let dotColor = "#8E8A82";
  let text = "Checking service…";
  if (status.state === "ready") {
    dotColor = status.data.llm_available ? "var(--ss-battery)" : "var(--ss-solar)";
    text = status.data.llm_available ? "API connected" : "API connected · AI unavailable";
  } else if (status.state === "failed") {
    dotColor = "var(--ss-danger)";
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
        <div className="flex items-center gap-2.5 lg:w-full lg:flex-col lg:items-start lg:gap-2">
          <div className="hidden text-xs font-medium lg:block" style={{ color: "var(--ss-sidebar-muted)" }}>
            Site: <span style={{ color: "var(--ss-text)" }}>{siteId.replaceAll("_", " ")}</span>
          </div>
          <div className="ss-status-line" data-testid="service-status">
            <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: dotColor }} aria-hidden />
            <span className="ss-status-label">{text}</span>
          </div>
          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            aria-pressed={dark}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            className="ss-mode-toggle"
          >
            {dark ? (
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
              </svg>
            ) : (
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
              </svg>
            )}
            <span>{dark ? "Light" : "Dark"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
