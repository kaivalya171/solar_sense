import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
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
import { inr, kwh, num } from "../lib/format";
import { useSite } from "../state/SiteContext";

type Preview = PlanResult | Infeasible;
type FlowNode = "solar" | "load" | "jobs" | "battery" | "grid";
type SkyCondition = "clear" | "cloudy" | "overcast";

const SKY_FACTOR: Record<SkyCondition, number> = {
  clear: 1,
  cloudy: 0.6,
  overcast: 0.25,
};

const SUNRISE = 6;
const SUNSET = 19.25;
const ARC_X0 = 84;
const ARC_X1 = 1260;
const ARC_HORIZON_Y = 305;
const ARC_HEIGHT = 179;

function sunPoint(h: number): { x: number; y: number; alt: number; isDay: boolean } {
  const norm = ((h % 24) + 24) % 24;
  if (norm < SUNRISE || norm > SUNSET) {
    return { x: ARC_X0, y: ARC_HORIZON_Y, alt: 0, isDay: false };
  }
  const t = (norm - SUNRISE) / (SUNSET - SUNRISE);
  const alt = Math.sin(t * Math.PI);
  return {
    x: ARC_X0 + t * (ARC_X1 - ARC_X0),
    y: ARC_HORIZON_Y - alt * ARC_HEIGHT,
    alt,
    isDay: true,
  };
}

const SUN_ARC_PATH = Array.from({ length: 27 }, (_, i) => {
  const t = i / 26;
  const x = ARC_X0 + t * (ARC_X1 - ARC_X0);
  const y = ARC_HORIZON_Y - Math.sin(t * Math.PI) * ARC_HEIGHT;
  return `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
}).join(" ");

function formatClock(h: number): string {
  const norm = ((h % 24) + 24) % 24;
  const hh = Math.floor(norm);
  const mm = Math.round((norm - hh) * 60);
  if (mm === 60) return `${String((hh + 1) % 24).padStart(2, "0")}:00`;
  return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
}

function sampleHourly(arr: number[] | undefined, h: number): number {
  if (!arr || arr.length === 0) return 0;
  const norm = ((h % 24) + 24) % 24;
  const i0 = Math.floor(norm) % 24;
  const i1 = (i0 + 1) % 24;
  const frac = norm - Math.floor(norm);
  const v0 = arr[i0] ?? 0;
  const v1 = arr[i1] ?? 0;
  return v0 * (1 - frac) + v1 * frac;
}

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
  const [sky, setSky] = useState<SkyCondition>("clear");
  const [draggingSun, setDraggingSun] = useState(false);
  const [focus, setFocus] = useState<FlowNode | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => {
      setSelectedHour((prev) => Number(((prev + 0.5) % 24).toFixed(2)));
    }, 350);
    return () => window.clearInterval(id);
  }, [playing]);

  const [sites] = useApi(() => api.get<SiteSummary[]>("/sites"), []);
  const [profile] = useApi(() => api.get<SiteProfile>(`/sites/${siteId}`), [siteId]);
  const [preview, retryPreview] = useApi(() => api.post<Preview>("/plan/preview", { site_id: siteId }), [siteId]);
  const [forecast] = useApi(() => api.get<ForecastResult>(`/forecast?site_id=${siteId}`), [siteId]);
  const [reality] = useApi(() => api.get<RealityResult>(`/reality?site_id=${siteId}`), [siteId]);
  const [impact] = useApi(() => api.get<ImpactResult>(`/impact?site_id=${siteId}`), [siteId]);

  const plan = preview.state === "ready" && preview.data.feasible ? preview.data : null;
  const sun = sunPoint(selectedHour);
  const skyFactor = SKY_FACTOR[sky];
  const solarAngleDeg = Math.round(sun.alt * 78);
  const sunDrive = sun.alt * skyFactor;

  const basePv = sampleHourly(plan?.hourly.pv_kwh, selectedHour);
  const base = sampleHourly(plan?.hourly.base_kwh, selectedHour);
  const jobs = sampleHourly(plan?.hourly.jobs_kwh, selectedHour);
  const load = base + jobs;
  const rawImp = sampleHourly(plan?.hourly.import_kwh, selectedHour);
  const rawExp = sampleHourly(plan?.hourly.export_kwh, selectedHour);
  const soc = sampleHourly(plan?.hourly.soc_kwh, selectedHour);
  const rawChg = sampleHourly(plan?.hourly.charge_kwh, selectedHour);
  const rawDis = sampleHourly(plan?.hourly.discharge_kwh, selectedHour);

  // Actual PV generation follows sun altitude along the sky arc and sky clarity,
  // and grid/battery flows rebalance to conserve energy at every step.
  const peakPlanPv = plan ? Math.max(...plan.hourly.pv_kwh, 0) : 0;
  const pv = sun.isDay && peakPlanPv > 0
    ? Number((peakPlanPv * Math.pow(sun.alt, 1.15) * skyFactor).toFixed(2))
    : 0;
  let chg = rawChg;
  let dis = rawDis;
  let imp = rawImp;
  let exp = rawExp;
  if (Math.abs(pv - basePv) > 0.01) {
    const net = pv - load;
    if (net >= 0) {
      chg = Math.min(rawChg, net);
      dis = 0;
      exp = Math.max(0, net - chg);
      imp = 0;
    } else {
      chg = 0;
      dis = Math.min(rawDis, -net);
      imp = Math.max(0, -net - dis);
      exp = 0;
    }
  }
  const batCap = profile.state === "ready" && profile.data.battery ? profile.data.battery.usable_kwh : 0;
  const batPct = batCap > 0 ? Math.round((soc / batCap) * 100) : 0;
  const batKw = dis > 0.05 ? dis : chg > 0.05 ? -chg : 0;

  const clockLabel = formatClock(selectedHour);

  const updateHourFromPointer = (clientX: number) => {
    const el = svgRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const viewX = ((clientX - rect.left) / rect.width) * 1344;
    const frac = Math.max(0, Math.min(1, (viewX - ARC_X0) / (ARC_X1 - ARC_X0)));
    const snapped = Math.round((SUNRISE + frac * (SUNSET - SUNRISE)) * 4) / 4;
    setPlaying(false);
    setSelectedHour(snapped);
  };

  const tomorrowKwh = forecast.state === "ready"
    ? forecast.data.hourly_kwh.reduce((a, b) => a + b, 0)
    : null;

  const statusText = preview.state === "failed"
    ? "Live data unavailable"
    : !plan
      ? "Loading site flow…"
      : pv > 0.05 && exp > 0.05
        ? `Sun at ${solarAngleDeg}° · Generating ${num(pv, 1)} kW & exporting ${num(exp, 1)} kW · ${clockLabel}`
        : pv > 0.05
          ? `Sun at ${solarAngleDeg}° · Generating ${num(pv, 1)} kW · ${clockLabel}`
          : dis > 0.05
            ? `Sun down · Battery supplying site · ${clockLabel}`
            : `Sun down · Drawing ${num(imp, 1)} kW from grid · ${clockLabel}`;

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
            src="/solar-home.jpg"
            alt="Isometric rooftop solar building connected to a utility grid transformer and pole, showing solar panels, battery, wall charger, and interior loads"
            className="ss-home-img"
            width={1344}
            height={756}
            fetchPriority="high"
          />

          {/* Live animated sun arc + electricity conduits */}
          {plan && (
            <svg
              ref={svgRef}
              viewBox="0 0 1344 756"
              className="ss-home-flow-svg"
              aria-hidden="true"
              onPointerMove={(e) => {
                if (draggingSun) updateHourFromPointer(e.clientX);
              }}
              onPointerUp={() => setDraggingSun(false)}
              onPointerLeave={() => setDraggingSun(false)}
            >
              <defs>
                <radialGradient id="ssSunHalo" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="#ff9c5f" stopOpacity={0.55 * skyFactor + 0.15} />
                  <stop offset="48%" stopColor="#fcefc3" stopOpacity={0.45 * skyFactor} />
                  <stop offset="100%" stopColor="#fcefc3" stopOpacity="0" />
                </radialGradient>
                <linearGradient id="ssSunBeam" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#ff9c5f" stopOpacity={0.42 * sunDrive} />
                  <stop offset="100%" stopColor="#fcefc3" stopOpacity="0.04" />
                </linearGradient>
              </defs>

              {/* Subtle sky horizon & celestial sun arc */}
              <line
                x1={ARC_X0 - 14}
                y1={ARC_HORIZON_Y}
                x2={ARC_X1 + 14}
                y2={ARC_HORIZON_Y}
                stroke="#d6cbb7"
                strokeWidth="1"
                strokeDasharray="4 5"
                opacity="0.65"
              />
              <path
                d={SUN_ARC_PATH}
                fill="none"
                stroke="#e0be86"
                strokeWidth="2"
                strokeDasharray="5 6"
                opacity={sun.isDay ? 0.8 : 0.35}
              />
              {/* Wide interactive click strip along sky arc */}
              <path
                d={SUN_ARC_PATH}
                fill="none"
                stroke="transparent"
                strokeWidth="38"
                style={{ pointerEvents: "stroke", cursor: "pointer" }}
                onPointerDown={(e) => {
                  setDraggingSun(true);
                  updateHourFromPointer(e.clientX);
                }}
              />
              <text x={ARC_X0 - 6} y={ARC_HORIZON_Y + 18} textAnchor="middle" fontSize="14" fontWeight="600" fill="#8f7d65">
                06:00 East
              </text>
              <text x={ARC_X1 + 6} y={ARC_HORIZON_Y + 18} textAnchor="middle" fontSize="14" fontWeight="600" fill="#8f7d65">
                19:00 West
              </text>

              {/* Daytime sun beams falling onto the rooftop panels */}
              {sun.isDay && sunDrive > 0.04 && (
                <g style={{ pointerEvents: "none" }}>
                  <polygon
                    points={`${sun.x},${sun.y} 580,220 845,270`}
                    fill="url(#ssSunBeam)"
                    opacity={Math.min(0.95, 0.25 + sunDrive * 0.75)}
                  />
                  {[635, 715, 795].map((tx, idx) => (
                    <line
                      key={tx}
                      x1={sun.x}
                      y1={sun.y}
                      x2={tx}
                      y2={236 + idx * 10}
                      stroke="#ff9c5f"
                      strokeWidth={1.2 + sunDrive * 1.4}
                      strokeDasharray="6 6"
                      opacity={0.18 + sunDrive * 0.45}
                    />
                  ))}
                  {/* Panel sunlit sheen synced with solar generation */}
                  <polygon
                    points="565,260 865,176 982,276 684,358"
                    fill="#ff9c5f"
                    opacity={0.04 + sunDrive * 0.16}
                  />
                </g>
              )}

              {/* Moving Sun (daytime) or Crescent Moon (night) */}
              {sun.isDay ? (
                <g
                  transform={`translate(${sun.x}, ${sun.y})`}
                  style={{ pointerEvents: "auto", cursor: draggingSun ? "grabbing" : "grab" }}
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    setDraggingSun(true);
                    updateHourFromPointer(e.clientX);
                  }}
                >
                  <circle r={42 + sunDrive * 24} fill="url(#ssSunHalo)" />
                  {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => (
                    <line
                      key={deg}
                      x1={Math.cos((deg * Math.PI) / 180) * 23}
                      y1={Math.sin((deg * Math.PI) / 180) * 23}
                      x2={Math.cos((deg * Math.PI) / 180) * (29 + sunDrive * 6)}
                      y2={Math.sin((deg * Math.PI) / 180) * (29 + sunDrive * 6)}
                      stroke={sky === "overcast" ? "#b99c72" : "#ff9c5f"}
                      strokeWidth="2.5"
                      strokeLinecap="round"
                      opacity={0.45 + skyFactor * 0.55}
                    />
                  ))}
                  <circle
                    r="18"
                    fill={sky === "overcast" ? "#e4c99b" : "#ff9c5f"}
                    stroke="#fffaf0"
                    strokeWidth="2.5"
                  />
                  {sky !== "clear" && (
                    <g transform="translate(8, 7)">
                      <path
                        d="M0,10 h18 a6,6 0 0,0 0,-12 a8,8 0 0,0 -15,-1 a5,5 0 0,0 -3,13 z"
                        fill={sky === "overcast" ? "#9ba6ad" : "#ffffff"}
                        stroke="#7a6650"
                        strokeWidth="1.2"
                      />
                    </g>
                  )}
                  <text
                    x="0"
                    y="-27"
                    textAnchor="middle"
                    fontSize="13"
                    fontWeight="700"
                    fill="#9a4306"
                  >
                    {solarAngleDeg}° · {num(pv, 1)} kW
                  </text>
                </g>
              ) : (
                <g transform="translate(210, 146)" opacity="0.72" style={{ pointerEvents: "none" }}>
                  <circle r="22" fill="#e9f2f7" opacity="0.6" />
                  <path
                    d="M 4 -12 A 13 13 0 1 0 15 7 A 10 10 0 1 1 4 -12 Z"
                    fill="#7a6650"
                  />
                  <circle cx="-24" cy="-14" r="2" fill="#b5a07a" />
                  <circle cx="28" cy="-8" r="1.8" fill="#b5a07a" />
                  <circle cx="16" cy="20" r="1.5" fill="#b5a07a" />
                </g>
              )}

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
                  color="#ff9c5f"
                  kw={pv}
                  dimmed={isDimmed("solar", "load") && isDimmed("solar", "grid")}
                />
              )}

              {/* 2. Meter Hub -> House Windows (Site Load) */}
              {load > 0.05 && (
                <EnergyPath
                  d={PATH_HUB_TO_LOAD}
                  color={pv > 0.05 || dis > 0.05 ? "#00cec8" : "#eb4203"}
                  kw={load}
                  dimmed={isDimmed("load", "solar")}
                />
              )}

              {/* 3. Meter Hub <-> Utility Grid Transformer/Pole */}
              {exp > 0.05 && (
                <EnergyPath
                  d={PATH_HUB_TO_GRID}
                  color="#00cec8"
                  kw={exp}
                  dimmed={isDimmed("grid", "solar")}
                />
              )}
              {imp > 0.05 && (
                <EnergyPath
                  d={PATH_HUB_TO_GRID}
                  color="#eb4203"
                  kw={imp}
                  reverse
                  dimmed={isDimmed("grid", "load")}
                />
              )}

              {/* 4. Meter Hub <-> Battery */}
              {chg > 0.05 && (
                <EnergyPath d={PATH_HUB_TO_BAT} color="#00cec8" kw={chg} dimmed={isDimmed("battery", "solar")} />
              )}
              {dis > 0.05 && (
                <EnergyPath d={PATH_HUB_TO_BAT} color="#00cec8" kw={dis} reverse dimmed={isDimmed("battery", "load")} />
              )}

              {/* 5. Meter Hub -> Deferred Appliances */}
              {jobs > 0.05 && (
                <EnergyPath d={PATH_HUB_TO_JOBS} color="#ff9c5f" kw={jobs} dimmed={isDimmed("jobs", "solar")} />
              )}
            </svg>
          )}

          {/* Top Callouts (clickable to isolate flow) */}
          <Callout
            id="jobs"
            xPct={29.2}
            yPct={60}
            direction="down"
            dotColor="#ff9c5f"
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
            dotColor="#ff9c5f"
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
            dotColor="#00cec8"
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
            dotColor="#00cec8"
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
            dotColor={exp > 0.05 ? "#00cec8" : "#eb4203"}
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
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: "#ff9c5f" }} />Solar power</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: "#00cec8" }} />Clean load / Grid export</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: "#eb4203" }} />Grid import</span>
          {focusSummary && (
            <span className="font-medium" style={{ color: "var(--ss-text)" }}>
              {focusSummary}{" "}
              <button type="button" className="underline" style={{ color: "var(--ss-accent)" }} onClick={() => setFocus(null)}>
                Reset
              </button>
            </span>
          )}
        </div>

        {/* 24-hour Timeline Scrubber + Sky condition affecting sun generation */}
        <div className="mx-auto mt-3 flex max-w-2xl flex-wrap items-center gap-3">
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
            step={0.25}
            value={selectedHour}
            onChange={(e) => {
              setPlaying(false);
              setSelectedHour(Number(e.target.value));
            }}
            className="ss-range min-w-[140px] flex-1"
          />
          <span className="ss-tabular w-12 shrink-0 text-right text-xs font-semibold" style={{ color: "var(--ss-accent)" }}>
            {clockLabel}
          </span>
          <div className="inline-flex rounded-full border p-0.5 text-xs" style={{ borderColor: "var(--ss-border)", background: "var(--th-cream)" }} role="group" aria-label="Sky sunlight intensity">
            {([
              ["clear", "Clear 100%"],
              ["cloudy", "Cloudy 60%"],
              ["overcast", "Overcast 25%"],
            ] as const).map(([key, label]) => {
              const active = sky === key;
              return (
                <button
                  key={key}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSky(key)}
                  className="rounded-full px-2.5 py-1 font-medium transition"
                  style={
                    active
                      ? { background: "var(--ss-surface)", color: "var(--ss-accent)", boxShadow: "0 1px 2px rgba(28,22,16,0.08)" }
                      : { color: "var(--ss-text-secondary)" }
                  }
                >
                  {label}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* Clean Navigation List Rows */}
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
