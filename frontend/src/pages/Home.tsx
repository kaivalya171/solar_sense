import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type {
  ForecastResult,
  ImpactResult,
  Infeasible,
  PlanResult,
  RealityResult,
  SiteProfile,
  SiteSummary,
} from "../api/types";
import { useApi } from "../api/useApi";
import { ErrorBanner } from "../components/ErrorBanner";
import { hour, inr, kwh, num } from "../lib/format";
import { useSite } from "../state/SiteContext";

type Preview = PlanResult | Infeasible;

function Chevron() {
  return (
    <svg className="ss-home-chevron" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="m9 18 6-6-6-6" />
    </svg>
  );
}

function RowIcon({ bg, color, children }: { bg: string; color: string; children: ReactNode }) {
  return (
    <span className="ss-home-row-icon" style={{ background: bg, color }} aria-hidden="true">
      {children}
    </span>
  );
}

function Callout({
  xPct,
  yPct,
  direction,
  dotColor,
  value,
  label,
}: {
  xPct: number;
  yPct: number;
  direction: "up" | "down";
  dotColor: string;
  value: string;
  label: string;
}) {
  // Top callouts hang from top edge down to yPct; bottom callouts rise from bottom edge up to yPct.
  if (direction === "down") {
    return (
      <div
        style={{
          position: "absolute",
          left: `${xPct}%`,
          top: "3%",
          height: `${Math.max(8, yPct - 3)}%`,
          display: "flex",
          flexDirection: "column",
          alignItems: "flex-start",
          transform: "translateX(-8px)",
          pointerEvents: "none",
        }}
        className="ss-callout-node"
      >
        <div className="ss-callout-label">
          <div className="ss-callout-val">{value}</div>
          <div className="ss-callout-key">{label}</div>
        </div>
        <div className="ss-callout-line" style={{ flex: 1 }} />
        <span className="ss-callout-dot" style={{ background: dotColor }} />
      </div>
    );
  }
  return (
    <div
      style={{
        position: "absolute",
        left: `${xPct}%`,
        top: `${yPct}%`,
        bottom: "2%",
        display: "flex",
        flexDirection: "column",
        alignItems: "flex-start",
        transform: "translateX(-8px)",
        pointerEvents: "none",
      }}
      className="ss-callout-node"
    >
      <span className="ss-callout-dot" style={{ background: dotColor }} />
      <div className="ss-callout-line" style={{ flex: 1 }} />
      <div className="ss-callout-label">
        <div className="ss-callout-val">{value}</div>
        <div className="ss-callout-key">{label}</div>
      </div>
    </div>
  );
}

export function Home() {
  const { siteId, setSiteId } = useSite();
  const [selectedHour, setSelectedHour] = useState(11);

  const [sites] = useApi(() => api.get<SiteSummary[]>("/sites"), []);
  const [profile] = useApi(() => api.get<SiteProfile>(`/sites/${siteId}`), [siteId]);
  const [preview, retryPreview] = useApi(() => api.post<Preview>("/plan/preview", { site_id: siteId }), [siteId]);
  const [forecast] = useApi(() => api.get<ForecastResult>(`/forecast?site_id=${siteId}`), [siteId]);
  const [reality] = useApi(() => api.get<RealityResult>(`/reality?site_id=${siteId}`), [siteId]);
  const [impact] = useApi(() => api.get<ImpactResult>(`/impact?site_id=${siteId}`), [siteId]);

  const plan = preview.state === "ready" && preview.data.feasible ? preview.data : null;
  const pv = plan?.hourly.pv_kwh[selectedHour] ?? 0;
  const base = plan?.hourly.base_kwh[selectedHour] ?? 0;
  const jobs = plan?.hourly.jobs_kwh[selectedHour] ?? 0;
  const load = base + jobs;
  const imp = plan?.hourly.import_kwh[selectedHour] ?? 0;
  const exp = plan?.hourly.export_kwh[selectedHour] ?? 0;
  const soc = plan?.hourly.soc_kwh[selectedHour] ?? 0;
  const chg = plan?.hourly.charge_kwh[selectedHour] ?? 0;
  const dis = plan?.hourly.discharge_kwh[selectedHour] ?? 0;
  const batCap = profile.state === "ready" && profile.data.battery ? profile.data.battery.usable_kwh : 0;
  const batPct = batCap > 0 ? Math.round((soc / batCap) * 100) : 0;
  const batKw = dis > 0.05 ? dis : chg > 0.05 ? -chg : 0;

  const tomorrowKwh = forecast.state === "ready"
    ? forecast.data.hourly_kwh.reduce((a, b) => a + b, 0)
    : null;

  const statusText = preview.state === "failed"
    ? "Live data unavailable"
    : !plan
      ? "Loading site flow…"
      : pv > 0.05
        ? `Generating solar · ${hour(selectedHour)}`
        : exp > 0.05
          ? `Exporting to grid · ${hour(selectedHour)}`
          : `Standby · ${hour(selectedHour)}`;

  const currentSite = sites.state === "ready"
    ? sites.data.find((s) => s.site_id === siteId)
    : null;

  const siteTitle = currentSite?.name ?? (profile.state === "ready" ? profile.data.name : "My Site");

  return (
    <div className="ss-home-shell">
      {preview.state === "failed" && (
        <ErrorBanner
          kind={preview.kind}
          action="Loading live site flow"
          message={preview.message}
          onRetry={retryPreview}
        />
      )}
      <section className="ss-home-hero" aria-label="Home energy overview">
        {/* Top Site Title & Switcher */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <h1 className="ss-page-title">{siteTitle}</h1>
            <p className="mt-0.5 text-sm" style={{ color: "var(--ss-text-muted)" }}>
              {statusText}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {sites.state === "ready" && sites.data.length > 1 && (
              <select
                aria-label="Switch active site"
                value={siteId}
                onChange={(e) => setSiteId(e.target.value)}
                className="ss-input w-auto py-1.5 text-xs font-medium"
              >
                {sites.data.map((s) => (
                  <option key={s.site_id} value={s.site_id}>
                    {s.name}
                  </option>
                ))}
              </select>
            )}
            <Link to="/plan" className="ss-btn-primary">
              Open plan
            </Link>
          </div>
        </div>

        {/* 3D Isometric House with Live Vertical Architectural Callouts */}
        <div className="ss-home-canvas">
          <img
            src="/solar-home.jpg"
            alt="Isometric rooftop solar building showing solar array, home battery, wall charger, interior loads, and grid connection"
            className="ss-home-img"
            width={1408}
            height={792}
            fetchPriority="high"
          />

          {/* Top Callouts (aligned to exact parts of the 3D render) */}
          <Callout
            xPct={27.4}
            yPct={59}
            direction="down"
            dotColor="#ff9c5f"
            value={jobs > 0.05 ? `${num(jobs, 1)} kW` : "Idle"}
            label="Deferred Loads"
          />
          <Callout
            xPct={53.5}
            yPct={29}
            direction="down"
            dotColor="#eb4203"
            value={`${num(pv, 1)} kW`}
            label="Solar"
          />
          <Callout
            xPct={69.5}
            yPct={60}
            direction="down"
            dotColor="#00cec8"
            value={`${num(load, 1)} kW`}
            label="Site Load"
          />

          {/* Bottom Callouts */}
          <Callout
            xPct={34.4}
            yPct={69}
            direction="up"
            dotColor="#00cec8"
            value={batCap > 0 ? `${num(Math.abs(batKw), 1)} kW · ${batPct}%` : "None"}
            label="Battery"
          />
          <Callout
            xPct={59.5}
            yPct={86}
            direction="up"
            dotColor="#eb4203"
            value={exp > 0.05 ? `${num(exp, 1)} kW out` : `${num(imp, 1)} kW`}
            label="Grid"
          />
        </div>

        {/* Compact mobile readout grid (shown below 640px where callout lines hide) */}
        <div className="ss-home-mobile-readouts">
          <div className="ss-flow-tile ss-flow-tile-solar">
            <div className="text-xs font-medium" style={{ color: "var(--ss-solar)" }}>Solar</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{num(pv, 1)} kW</div>
          </div>
          <div className="ss-flow-tile ss-flow-tile-load">
            <div className="text-xs font-medium" style={{ color: "var(--ss-battery)" }}>Site load</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{num(load, 1)} kW</div>
          </div>
          <div className="ss-flow-tile ss-flow-tile-battery">
            <div className="text-xs font-medium" style={{ color: "var(--ss-text-secondary)" }}>Battery</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{batCap > 0 ? `${batPct}%` : "None"}</div>
          </div>
          <div className="ss-flow-tile ss-flow-tile-grid">
            <div className="text-xs font-medium" style={{ color: "var(--ss-text-secondary)" }}>Grid</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{exp > 0.05 ? `${num(exp, 1)} out` : `${num(imp, 1)} kW`}</div>
          </div>
        </div>

        {/* Subtle 24-hour time scrubber */}
        <div className="mx-auto mt-4 flex max-w-xl items-center gap-3">
          <label htmlFor="ss-home-hour" className="shrink-0 text-xs font-medium" style={{ color: "var(--ss-text-muted)" }}>
            Time of day
          </label>
          <input
            id="ss-home-hour"
            aria-label="Preview hour on house"
            type="range"
            min={0}
            max={23}
            step={1}
            value={selectedHour}
            onChange={(e) => setSelectedHour(Number(e.target.value))}
            className="ss-range flex-1"
          />
          <span className="ss-tabular w-12 shrink-0 text-right text-xs font-semibold" style={{ color: "var(--ss-accent)" }}>
            {hour(selectedHour)}
          </span>
        </div>
      </section>

      {/* Clean Navigation List Rows (matching reference pattern) */}
      <nav className="ss-home-menu" aria-label="Quick links">
        <Link to="/tomorrow" className="ss-home-row">
          <RowIcon bg="#fff2e8" color="#eb4203">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 17l6-6 4 4 8-8" />
            </svg>
          </RowIcon>
          <div className="min-w-0">
            <div className="ss-home-row-title">Energy &amp; Forecast</div>
            <div className="ss-home-row-sub">
              {tomorrowKwh !== null ? `${kwh(tomorrowKwh)} generated tomorrow` : "Solar forecast and cleaning advice"}
            </div>
          </div>
          <Chevron />
        </Link>

        <Link to="/reality" className="ss-home-row">
          <RowIcon bg="#e3faf9" color="#007a76">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 3v18h18" />
              <path d="M8 14v3M13 9v8M18 6v11" />
            </svg>
          </RowIcon>
          <div className="min-w-0">
            <div className="ss-home-row-title">Naive vs Reality</div>
            <div className="ss-home-row-sub">
              {reality.state === "ready" ? `${inr(reality.data.real_savings_inr)} real savings per year` : "See how dust, slabs & ToD affect savings"}
            </div>
          </div>
          <Chevron />
        </Link>

        <Link to="/impact" className="ss-home-row">
          <RowIcon bg="#e3faf9" color="#007a76">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z" />
              <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
            </svg>
          </RowIcon>
          <div className="min-w-0">
            <div className="ss-home-row-title">Impact</div>
            <div className="ss-home-row-sub">
              {impact.state === "ready" ? `${num(impact.data.co2_avoided_t)} t CO₂ avoided per year` : "Solar self-consumption and CO₂ avoided"}
            </div>
          </div>
          <Chevron />
        </Link>

        <Link to="/tariff" className="ss-home-row">
          <RowIcon bg="#fcefc3" color="#8f480a">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <path d="M14 2v6h6M8 13h8M8 17h5" />
            </svg>
          </RowIcon>
          <div className="min-w-0">
            <div className="ss-home-row-title">Tariff &amp; Bill</div>
            <div className="ss-home-row-sub">
              {currentSite ? `${currentSite.discom} · ${currentSite.category} rules with citations` : "Cited RERC rules and monthly bill"}
            </div>
          </div>
          <Chevron />
        </Link>

        <Link to="/onboard" className="ss-home-row">
          <RowIcon bg="#f1f4f3" color="#463a2e">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.604.852.997 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
            </svg>
          </RowIcon>
          <div className="min-w-0">
            <div className="ss-home-row-title">Site Settings &amp; Bill Upload</div>
            <div className="ss-home-row-sub">Edit sanctioned load, PV, battery and appliances</div>
          </div>
          <Chevron />
        </Link>

        <Link to="/assumptions" className="ss-home-row">
          <RowIcon bg="#fdece5" color="#c43502">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10" />
              <path d="M12 16v-4M12 8h.01" />
            </svg>
          </RowIcon>
          <div className="min-w-0">
            <div className="ss-home-row-title">Assumptions</div>
            <div className="ss-home-row-sub">Unverified inputs and official sources to check</div>
          </div>
          <Chevron />
        </Link>
      </nav>
    </div>
  );
}
