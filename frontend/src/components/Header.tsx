import { NavLink } from "react-router-dom";
import { api } from "../api/client";
import type { Status } from "../api/types";
import { useApi, type Loadable } from "../api/useApi";
import { useSite } from "../state/SiteContext";
import { useTheme } from "../state/ThemeContext";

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

function SunMark() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
    </svg>
  );
}

export function Header({ status }: { status: Loadable<Status> }) {
  const { siteId } = useSite();
  const { theme, toggleTheme } = useTheme();

  let dotColor = "var(--ss-text-muted)";
  let text = "Checking service…";
  if (status.state === "ready") {
    dotColor = status.data.llm_available ? "var(--ss-battery)" : "var(--ss-warning)";
    text = status.data.llm_available ? "API connected" : "API connected · AI unavailable";
  } else if (status.state === "failed") {
    dotColor = "var(--ss-danger)";
    text = "Service unreachable";
  }

  return (
    <header className="ss-sidebar">
      <div className="ss-brand-row">
        <NavLink to="/" className="ss-brand">
          <span className="ss-brand-mark"><SunMark /></span>
          <span>SolarSense</span>
        </NavLink>

        <div className="ss-mobile-controls flex items-center gap-2">
          <button
            type="button"
            onClick={toggleTheme}
            className="ss-theme-btn"
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            {theme === "dark" ? "Light" : "Dark"}
          </button>
          <div className="ss-status-chip" data-testid="service-status">
            <span className="inline-block h-2 w-2 rounded-full" style={{ background: dotColor }} aria-hidden />
            <span className="ss-status-label">{text}</span>
          </div>
        </div>
      </div>

      <div className="ss-site-pill">
        <span style={{ color: "var(--ss-text-muted)" }}>Active site</span>
        <span className="truncate font-semibold" style={{ color: "var(--ss-text)" }}>
          {siteId.replaceAll("_", " ")}
        </span>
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
        <button
          type="button"
          onClick={toggleTheme}
          className="ss-theme-btn w-full justify-between px-3 py-2"
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
        >
          <span>Theme</span>
          <span style={{ color: "var(--ss-solar)" }}>{theme === "dark" ? "Obsidian" : "Sandstone"}</span>
        </button>
        <div className="ss-status-chip w-full justify-start px-3 py-2">
          <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: dotColor }} aria-hidden />
          <span className="truncate">{text}</span>
        </div>
      </div>
    </header>
  );
}
