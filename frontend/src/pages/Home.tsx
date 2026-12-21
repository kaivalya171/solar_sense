import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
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
type FlowNode = "solar" | "load" | "jobs" | "battery" | "grid";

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
  id,
  xPct,
  yPct,
  direction,
  dotColor,
  value,
  label,
  active,
  dimmed,
  onSelect,
}: {
  id: FlowNode;
  xPct: number;
  yPct: number;
  direction: "up" | "down";
  dotColor: string;
  value: string;
  label: string;
  active: boolean;
  dimmed: boolean;
  onSelect: (id: FlowNode) => void;
}) {
  const shared: CSSProperties = {
    position: "absolute",
    left: `${xPct}%`,
    display: "flex",
    flexDirection: "column",
    alignItems: "flex-start",
    transform: "translateX(-8px)",
    pointerEvents: "none",
    opacity: dimmed ? 0.45 : 1,
    transition: "opacity 160ms ease",
  };

  if (direction === "down") {
    return (
      <div style={{ ...shared, top: "2%", height: `${Math.max(8, yPct - 2)}%` }} className="ss-callout-node">
        <button
          type="button"
          onClick={() => onSelect(id)}
          className={`ss-callout-btn ${active ? "ss-callout-btn-active" : ""}`}
        >
          <div className="ss-callout-val">{value}</div>
          <div className="ss-callout-key">{label}</div>
        </button>
        <div className="ss-callout-line" style={{ flex: 1 }} />
        <span className="ss-callout-dot" style={{ background: dotColor }} />
      </div>
    );
  }
  return (
    <div style={{ ...shared, top: `${yPct}%`, bottom: "2%" }} className="ss-callout-node">
      <span className="ss-callout-dot" style={{ background: dotColor }} />
      <div className="ss-callout-line" style={{ flex: 1 }} />
      <button
        type="button"
        onClick={() => onSelect(id)}
        className={`ss-callout-btn ${active ? "ss-callout-btn-active" : ""}`}
      >
        <div className="ss-callout-val">{value}</div>
        <div className="ss-callout-key">{label}</div>
      </button>
    </div>
  );
}

function flowDur(kw: number): { css: CSSProperties; sec: string } {
  const secNum = Math.max(0.55, Math.min(2.2, 2.0 - Math.abs(kw) * 0.08));
  const sec = `${secNum.toFixed(2)}s`;
  return { css: { "--ss-flow-dur": sec } as CSSProperties, sec };
}

function EnergyPath({
  d,
  color,
  kw,
  reverse = false,
  dimmed = false,
}: {
  d: string;
  color: string;
  kw: number;
  reverse?: boolean;
  dimmed?: boolean;
}) {
  const { css, sec } = flowDur(kw);
  const dur = `${Math.max(1.1, parseFloat(sec) * 1.45).toFixed(2)}s`;
  return (
    <g style={{ opacity: dimmed ? 0.14 : 1, transition: "opacity 160ms ease" }}>
      <path d={d} fill="none" stroke={color} strokeOpacity="0.28" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
      <path
        d={d}
        className={reverse ? "ss-energy-stream-rev" : "ss-energy-stream"}
        style={{ ...css, stroke: color }}
      />
      <circle r="5" fill="#ffffff" stroke={color} strokeWidth="2.5">
        <animateMotion
          dur={dur}
          repeatCount="indefinite"
          keyPoints={reverse ? "1;0" : "0;1"}
          keyTimes="0;1"
          calcMode="linear"
          path={d}
        />
      </circle>
    </g>
  );
}

export function Home() {
  const { siteId, setSiteId } = useSite();
  const [selectedHour, setSelectedHour] = useState(11);
  const [playing, setPlaying] = useState(false);
  const [focus, setFocus] = useState<FlowNode | null>(null);

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => {
      setSelectedHour((prev) => (prev + 1) % 24);
    }, 700);
    return () => window.clearInterval(id);
  }, [playing]);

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
      : pv > 0.05 && exp > 0.05
        ? `Solar powering site & exporting ${num(exp, 1)} kW to grid · ${hour(selectedHour)}`
        : pv > 0.05
          ? `Generating solar (${num(pv, 1)} kW) · ${hour(selectedHour)}`
          : dis > 0.05
            ? `Battery supplying site · ${hour(selectedHour)}`
            : `Drawing ${num(imp, 1)} kW from grid · ${hour(selectedHour)}`;

  const currentSite = sites.state === "ready"
    ? sites.data.find((s) => s.site_id === siteId)
    : null;

  const siteTitle = currentSite?.name ?? (profile.state === "ready" ? profile.data.name : "My Site");
  const toggleFocus = (node: FlowNode) => setFocus((prev) => (prev === node ? null : node));
  const isDimmed = (a: FlowNode, b?: FlowNode) => Boolean(focus && focus !== a && focus !== b);

  // SVG paths mapped onto 1344×756 solar-home.jpg coordinates:
  // Solar array (715,245) -> roof edge (742,348) -> Wall meter hub (740,562)
  const PATH_SOLAR_TO_HUB = "M 715 245 L 742 348 L 740 562";
  // Meter hub (740,562) -> House windows / site load (932,480)
  const PATH_HUB_TO_LOAD = "M 740 562 L 826 526 L 932 480";
  // Meter hub (740,562) -> Ground conduit corner (740,650) -> (852,686) -> Transformer (1082,580)
  const PATH_HUB_TO_GRID = "M 740 578 L 740 650 L 852 686 L 1082 580";
  // Meter hub (740,562) -> Alcove battery (462,520)
  const PATH_HUB_TO_BAT = "M 730 562 L 575 595 L 462 520";
  // Meter hub (740,562) -> Alcove deferred loads (392,472)
  const PATH_HUB_TO_JOBS = "M 730 562 L 575 595 L 392 472";

  const focusSummary = (() => {
    if (!focus) return null;
    if (focus === "solar") return pv > 0.05 ? `Solar is generating ${num(pv, 1)} kW (${exp > 0.05 ? `${num(exp, 1)} kW exported to grid` : "used on site"}).` : "No solar generation at this hour.";
    if (focus === "load") return `House base load is ${num(base, 1)} kW${jobs > 0.05 ? ` plus ${num(jobs, 1)} kW deferred appliances` : ""}.`;
    if (focus === "jobs") return jobs > 0.05 ? `Deferred appliances running at ${num(jobs, 1)} kW.` : "Deferred appliances are idle at this hour.";
    if (focus === "battery") return batCap > 0 ? `Battery at ${batPct}% (${num(soc, 1)} kWh)${chg > 0.05 ? `, charging ${num(chg, 1)} kW` : dis > 0.05 ? `, discharging ${num(dis, 1)} kW` : ", standby"}.` : "No battery configured for this site.";
    return exp > 0.05 ? `Exporting ${num(exp, 1)} kW from solar out to the utility grid.` : imp > 0.05 ? `Importing ${num(imp, 1)} kW from the utility grid to the house.` : "No grid import or export at this hour.";
  })();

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
          <div className="flex shrink-0 items-center gap-2">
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

        {/* Interactive 3D House + Grid with Live Moving Electricity Pulses */}
        <div className="ss-home-canvas">
          <img
            src="/solar-home.png"
            alt="Isometric rooftop solar building connected to a utility grid transformer and pole, showing solar panels, battery, wall charger, and interior loads"
            className="ss-home-img"
            width={1344}
            height={756}
            fetchPriority="high"
          />

          {/* Live animated electricity conduits */}
          {plan && (
            <svg viewBox="0 0 1344 756" className="ss-home-flow-svg" aria-hidden="true">
              {/* Subtle clickable hit targets on house & grid parts */}
              <circle cx="715" cy="230" r="75" fill="transparent" style={{ pointerEvents: "auto", cursor: "pointer" }} onClick={() => toggleFocus("solar")} />
              <circle cx="932" cy="480" r="65" fill="transparent" style={{ pointerEvents: "auto", cursor: "pointer" }} onClick={() => toggleFocus("load")} />
              <circle cx="462" cy="520" r="55" fill="transparent" style={{ pointerEvents: "auto", cursor: "pointer" }} onClick={() => toggleFocus("battery")} />
              <circle cx="392" cy="472" r="45" fill="transparent" style={{ pointerEvents: "auto", cursor: "pointer" }} onClick={() => toggleFocus("jobs")} />
              <circle cx="1125" cy="555" r="85" fill="transparent" style={{ pointerEvents: "auto", cursor: "pointer" }} onClick={() => toggleFocus("grid")} />

              {/* 1. Solar Roof -> Wall Meter Hub */}
              {pv > 0.05 && (
                <EnergyPath
                  d={PATH_SOLAR_TO_HUB}
                  color="#E89B3C"
                  kw={pv}
                  dimmed={isDimmed("solar", "load") && isDimmed("solar", "grid")}
                />
              )}

              {/* 2. Meter Hub -> House Windows (Site Load) */}
              {load > 0.05 && (
                <EnergyPath
                  d={PATH_HUB_TO_LOAD}
                  color={pv > 0.05 || dis > 0.05 ? "#19D272" : "#5BA5F7"}
                  kw={load}
                  dimmed={isDimmed("load", "solar")}
                />
              )}

              {/* 3. Meter Hub <-> Utility Grid Transformer/Pole */}
              {exp > 0.05 && (
                <EnergyPath
                  d={PATH_HUB_TO_GRID}
                  color="#19D272"
                  kw={exp}
                  dimmed={isDimmed("grid", "solar")}
                />
              )}
              {imp > 0.05 && (
                <EnergyPath
                  d={PATH_HUB_TO_GRID}
                  color="#5BA5F7"
                  kw={imp}
                  reverse
                  dimmed={isDimmed("grid", "load")}
                />
              )}

              {/* 4. Meter Hub <-> Battery */}
              {chg > 0.05 && (
                <EnergyPath d={PATH_HUB_TO_BAT} color="#19D272" kw={chg} dimmed={isDimmed("battery", "solar")} />
              )}
              {dis > 0.05 && (
                <EnergyPath d={PATH_HUB_TO_BAT} color="#19D272" kw={dis} reverse dimmed={isDimmed("battery", "load")} />
              )}

              {/* 5. Meter Hub -> Deferred Appliances */}
              {jobs > 0.05 && (
                <EnergyPath d={PATH_HUB_TO_JOBS} color="#E89B3C" kw={jobs} dimmed={isDimmed("jobs", "solar")} />
              )}
            </svg>
          )}

          {/* Top Callouts (clickable to isolate flow) */}
          <Callout
            id="jobs"
            xPct={29.2}
            yPct={60}
            direction="down"
            dotColor="#E89B3C"
            value={jobs > 0.05 ? `${num(jobs, 1)} kW` : "Idle"}
            label="Deferred Loads"
            active={focus === "jobs"}
            dimmed={Boolean(focus && focus !== "jobs")}
            onSelect={toggleFocus}
          />
          <Callout
            id="solar"
            xPct={53.2}
            yPct={28}
            direction="down"
            dotColor="#E89B3C"
            value={`${num(pv, 1)} kW`}
            label="Solar"
            active={focus === "solar"}
            dimmed={Boolean(focus && focus !== "solar")}
            onSelect={toggleFocus}
          />
          <Callout
            id="load"
            xPct={69.3}
            yPct={58}
            direction="down"
            dotColor="#19D272"
            value={`${num(load, 1)} kW`}
            label="Site Load"
            active={focus === "load"}
            dimmed={Boolean(focus && focus !== "load")}
            onSelect={toggleFocus}
          />

          {/* Bottom Callouts */}
          <Callout
            id="battery"
            xPct={34.4}
            yPct={68.5}
            direction="up"
            dotColor="#19D272"
            value={batCap > 0 ? `${num(Math.abs(batKw), 1)} kW · ${batPct}%` : "None"}
            label="Battery"
            active={focus === "battery"}
            dimmed={Boolean(focus && focus !== "battery")}
            onSelect={toggleFocus}
          />
          <Callout
            id="grid"
            xPct={82.2}
            yPct={77}
            direction="up"
            dotColor={exp > 0.05 ? "#19D272" : "#5BA5F7"}
            value={exp > 0.05 ? `${num(exp, 1)} kW out` : `${num(imp, 1)} kW in`}
            label="Grid"
            active={focus === "grid"}
            dimmed={Boolean(focus && focus !== "grid")}
            onSelect={toggleFocus}
          />
        </div>

        {/* Compact mobile readout grid (clickable to filter flow) */}
        <div className="ss-home-mobile-readouts">
          <button type="button" onClick={() => toggleFocus("solar")} className="ss-flow-tile ss-flow-tile-solar text-left">
            <div className="text-xs font-medium" style={{ color: "var(--ss-solar)" }}>Solar</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{num(pv, 1)} kW</div>
          </button>
          <button type="button" onClick={() => toggleFocus("load")} className="ss-flow-tile ss-flow-tile-load text-left">
            <div className="text-xs font-medium" style={{ color: "var(--ss-battery)" }}>Site load</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{num(load, 1)} kW</div>
          </button>
          <button type="button" onClick={() => toggleFocus("battery")} className="ss-flow-tile ss-flow-tile-battery text-left">
            <div className="text-xs font-medium" style={{ color: "var(--ss-text-secondary)" }}>Battery</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{batCap > 0 ? `${batPct}%` : "None"}</div>
          </button>
          <button type="button" onClick={() => toggleFocus("grid")} className="ss-flow-tile ss-flow-tile-grid text-left">
            <div className="text-xs font-medium" style={{ color: "var(--ss-text-secondary)" }}>Grid</div>
            <div className="ss-tabular text-base font-bold" style={{ color: "var(--ss-text)" }}>{exp > 0.05 ? `${num(exp, 1)} out` : `${num(imp, 1)} in`}</div>
          </button>
        </div>

        {/* Flow legend & interactive focus note */}
        <div className="mt-3 flex flex-wrap items-center justify-center gap-x-5 gap-y-1.5 text-xs" style={{ color: "var(--ss-text-muted)" }}>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: "#E89B3C" }} />Solar power</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: "#19D272" }} />Clean load / Grid export</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: "#5BA5F7" }} />Grid import</span>
          {focusSummary && (
            <span className="font-medium" style={{ color: "var(--ss-text)" }}>
              {focusSummary}{" "}
              <button type="button" className="underline" style={{ color: "var(--ss-accent)" }} onClick={() => setFocus(null)}>
                Reset
              </button>
            </span>
          )}
        </div>

        {/* 24-hour Timeline Scrubber with Play / Pause button */}
        <div className="mx-auto mt-3 flex max-w-xl flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            aria-label={playing ? "Pause timeline" : "Play timeline"}
            className="ss-btn-primary shrink-0 px-3.5 py-1.5 text-xs"
          >
            {playing ? (
              <>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="4" width="4" height="16" /><rect x="14" y="4" width="4" height="16" /></svg>
                Pause
              </>
            ) : (
              <>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="6 4 20 12 6 20 6 4" /></svg>
                Play
              </>
            )}
          </button>
          <label htmlFor="ss-home-hour" className="sr-only">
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
            onChange={(e) => {
              setPlaying(false);
              setSelectedHour(Number(e.target.value));
            }}
            className="ss-range flex-1"
          />
          <span className="ss-tabular w-12 shrink-0 text-right text-xs font-semibold" style={{ color: "var(--ss-accent)" }}>
            {hour(selectedHour)}
          </span>
        </div>
      </section>

      {/* Clean Navigation List Rows */}
      <nav className="ss-home-menu" aria-label="Quick links">
        <Link to="/tomorrow" className="ss-home-row">
          <RowIcon bg="var(--ss-row-forecast-bg)" color="var(--ss-solar)">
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
          <RowIcon bg="var(--ss-row-reality-bg)" color="var(--ss-battery)">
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
          <RowIcon bg="var(--ss-row-impact-bg)" color="var(--ss-battery)">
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
          <RowIcon bg="var(--ss-row-tariff-bg)" color="var(--ss-load)">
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
          <RowIcon bg="var(--ss-row-settings-bg)" color="var(--ss-row-settings-ink)">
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
          <RowIcon bg="var(--ss-row-assump-bg)" color="var(--ss-danger)">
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
