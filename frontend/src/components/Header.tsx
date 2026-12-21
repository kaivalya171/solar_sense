import { NavLink } from "react-router-dom";
import { api } from "../api/client";
import type { Status } from "../api/types";
import { useApi, type Loadable } from "../api/useApi";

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
  let dot = "bg-slate-300";
  let text = "Checking service…";
  if (status.state === "ready") {
    dot = status.data.llm_available ? "bg-emerald-500" : "bg-amber-400";
    text = status.data.llm_available ? "API connected" : "API connected · AI unavailable";
  } else if (status.state === "failed") {
    dot = "bg-red-500";
    text = "Service unreachable";
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-6 px-6 py-3">
        <NavLink to="/" className="text-lg font-bold text-amber-600">
          ☀ SolarSense
        </NavLink>
        <nav aria-label="Main" className="flex flex-wrap gap-1">
          {PAGES.map((p) => (
            <NavLink
              key={p.path}
              to={p.path}
              className={({ isActive }) =>
                `rounded px-3 py-1.5 text-sm font-medium ${isActive ? "bg-amber-100 text-amber-900" : "text-slate-600 hover:bg-slate-100"}`
              }
            >
              {p.label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2 text-sm text-slate-600" data-testid="service-status">
          <span className={`inline-block h-2.5 w-2.5 rounded-full ${dot}`} aria-hidden />
          {text}
        </div>
      </div>
    </header>
  );
}
