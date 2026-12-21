import { useState } from "react";
import type { PlanHourly } from "../api/types";
import { hour, num } from "../lib/format";

type NodeId = "solar" | "battery" | "load" | "grid";

interface EnergyFlowProps {
  hourly: PlanHourly;
  contractDemand?: number;
  title?: string;
}

/**
 * Interactive Helios Energy Flow centerpiece with animated power-transfer lines,
 * a 24-hour time scrubber, and click-to-isolate node inspection.
 */
export function EnergyFlow({ hourly, contractDemand, title = "Live energy flow" }: EnergyFlowProps) {
  const [selectedHour, setSelectedHour] = useState(11);
  const [focus, setFocus] = useState<NodeId | null>(null);

  const pv = hourly.pv_kwh[selectedHour] ?? 0;
  const base = hourly.base_kwh[selectedHour] ?? 0;
  const jobs = hourly.jobs_kwh[selectedHour] ?? 0;
  const totalLoad = base + jobs;
  const imp = hourly.import_kwh[selectedHour] ?? 0;
  const exp = hourly.export_kwh[selectedHour] ?? 0;
  const chg = hourly.charge_kwh[selectedHour] ?? 0;
  const dis = hourly.discharge_kwh[selectedHour] ?? 0;
  const soc = hourly.soc_kwh[selectedHour] ?? 0;
  const kva = hourly.apparent_kva[selectedHour] ?? 0;

  const isSolarToLoad = pv > 0.05 && totalLoad > 0.05;
  const isSolarToBattery = chg > 0.05;
  const isBatteryToLoad = dis > 0.05;
  const isGridImport = imp > 0.05;
  const isGridExport = exp > 0.05;
  const nearLimit = contractDemand ? kva >= contractDemand * 0.9 : false;

  const isSolarWindow = selectedHour >= 9 && selectedHour < 17;
  const isPeakWindow = selectedHour >= 18 && selectedHour < 22;

  const toggle = (id: NodeId) => setFocus((prev) => (prev === id ? null : id));
  const active = (a: NodeId, b?: NodeId) => !focus || focus === a || focus === b;

  return (
    <section className="ss-card" aria-label={title}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="ss-card-title mb-0">{title}</h2>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ss-text-muted)" }}>
            Scrub across 24 hours or click any node to trace energy paths.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isSolarWindow && <span className="ss-badge ss-badge-success">Solar window −20%</span>}
          {isPeakWindow && <span className="ss-badge ss-badge-danger">Evening peak +20%</span>}
          {!isSolarWindow && !isPeakWindow && <span className="ss-badge ss-badge-neutral">Normal rate</span>}
          <span className="ss-badge ss-badge-info ss-tabular">{hour(selectedHour)}–{hour((selectedHour + 1) % 24)}</span>
        </div>
      </div>

      {/* Stylized rooftop flow schematic */}
      <div
        className="relative overflow-hidden rounded-xl border p-2 sm:p-3"
        style={{
          background: "var(--ss-surface-muted)",
          borderColor: "var(--ss-border)",
        }}
      >
        <svg viewBox="0 0 640 220" className="h-auto w-full" role="img" aria-label={`Power flow at ${hour(selectedHour)}`}>
          {/* Base inactive guide tracks */}
          <path d="M 320 46 L 320 112" stroke="var(--ss-border-strong)" strokeWidth="2" fill="none" />
          <path d="M 320 112 L 152 156" stroke="var(--ss-border-strong)" strokeWidth="2" fill="none" />
          <path d="M 320 112 L 488 156" stroke="var(--ss-border-strong)" strokeWidth="2" fill="none" />
          <path d="M 320 112 L 320 176" stroke="var(--ss-border-strong)" strokeWidth="2" fill="none" />

          {/* Solar → Hub */}
          {isSolarToLoad && (
            <path
              d="M 320 46 L 320 112"
              className="ss-flow-line"
              style={{ stroke: "var(--ss-solar)", opacity: active("solar", "load") ? 1 : 0.16 }}
            />
          )}

          {/* Hub ↔ Battery */}
          {(isSolarToBattery || isBatteryToLoad) && (
            <path
              d="M 320 112 L 152 156"
              className={isSolarToBattery ? "ss-flow-line" : "ss-flow-line-rev"}
              style={{ stroke: "var(--ss-battery)", opacity: active("battery", "solar") ? 1 : 0.16 }}
            />
          )}

          {/* Hub → Load */}
          {totalLoad > 0.05 && (
            <path
              d="M 320 112 L 320 176"
              className="ss-flow-line"
              style={{ stroke: "var(--ss-load)", opacity: active("load") ? 1 : 0.16 }}
            />
          )}

          {/* Grid ↔ Hub */}
          {(isGridImport || isGridExport) && (
            <path
              d="M 488 156 L 320 112"
              className={isGridImport ? "ss-flow-line" : "ss-flow-line-rev"}
              style={{
                stroke: nearLimit ? "var(--ss-danger)" : isGridExport ? "var(--ss-battery)" : "var(--ss-grid)",
                opacity: active("grid", "load") ? 1 : 0.16,
              }}
            />
          )}

          {/* Minimalist rooftop silhouette hub */}
          <g transform="translate(262, 84)">
            <polygon points="58,0 112,26 4,26" fill="var(--ss-surface-raised)" stroke="var(--ss-border-strong)" strokeWidth="1.5" />
            <rect x="18" y="26" width="80" height="28" rx="4" fill="var(--ss-surface)" stroke="var(--ss-border-strong)" strokeWidth="1.5" />
            <line x1="26" y1="18" x2="90" y2="18" stroke={pv > 0.05 ? "var(--ss-solar)" : "var(--ss-border-strong)"} strokeWidth="3" strokeLinecap="round" />
          </g>

          {/* Node: Solar */}
          <g transform="translate(320, 30)" style={{ cursor: "pointer", opacity: active("solar") ? 1 : 0.35 }} onClick={() => toggle("solar")}>
            <rect x="-72" y="-20" width="144" height="36" rx="18" fill="var(--ss-surface)" stroke={pv > 0.05 ? "var(--ss-solar)" : "var(--ss-border-strong)"} strokeWidth="1.5" />
            <text x="0" y="3" textAnchor="middle" fill="var(--ss-text)" fontSize="12" fontWeight="600">
              ☀ Solar · {num(pv, 1)} kW
            </text>
          </g>

          {/* Node: Battery */}
          <g transform="translate(106, 158)" style={{ cursor: "pointer", opacity: active("battery") ? 1 : 0.35 }} onClick={() => toggle("battery")}>
            <rect x="-82" y="-24" width="164" height="46" rx="12" fill="var(--ss-surface)" stroke={isSolarToBattery || isBatteryToLoad ? "var(--ss-battery)" : "var(--ss-border-strong)"} strokeWidth="1.5" />
            <text x="0" y="-4" textAnchor="middle" fill="var(--ss-text)" fontSize="12" fontWeight="600">
              Battery · {num(soc, 1)} kWh
            </text>
            <text x="0" y="13" textAnchor="middle" fill="var(--ss-text-muted)" fontSize="12">
              {isSolarToBattery ? `Charging ${num(chg, 1)} kW` : isBatteryToLoad ? `Supplying ${num(dis, 1)} kW` : "Standby"}
            </text>
          </g>

          {/* Node: Site Load */}
          <g transform="translate(320, 186)" style={{ cursor: "pointer", opacity: active("load") ? 1 : 0.35 }} onClick={() => toggle("load")}>
            <rect x="-82" y="-22" width="164" height="44" rx="12" fill="var(--ss-surface)" stroke="var(--ss-load)" strokeWidth="1.5" />
            <text x="0" y="-3" textAnchor="middle" fill="var(--ss-text)" fontSize="12" fontWeight="600">
              Site Load · {num(totalLoad, 1)} kW
            </text>
            <text x="0" y="13" textAnchor="middle" fill="var(--ss-text-muted)" fontSize="12">
              {jobs > 0 ? `Includes ${num(jobs, 1)} kW jobs` : "Base load only"}
            </text>
          </g>

          {/* Node: Grid */}
          <g transform="translate(534, 158)" style={{ cursor: "pointer", opacity: active("grid") ? 1 : 0.35 }} onClick={() => toggle("grid")}>
            <rect x="-82" y="-24" width="164" height="46" rx="12" fill="var(--ss-surface)" stroke={nearLimit ? "var(--ss-danger)" : isGridExport ? "var(--ss-battery)" : "var(--ss-border-strong)"} strokeWidth="1.5" />
            <text x="0" y="-4" textAnchor="middle" fill="var(--ss-text)" fontSize="12" fontWeight="600">
              Grid · {isGridExport ? `−${num(exp, 1)}` : num(imp, 1)} kW
            </text>
            <text x="0" y="13" textAnchor="middle" fill={nearLimit ? "var(--ss-danger)" : "var(--ss-text-muted)"} fontSize="12">
              {isGridExport ? "Exporting" : contractDemand ? `${num(kva, 1)} / ${num(contractDemand, 0)} kVA` : "Importing"}
            </text>
          </g>
        </svg>
      </div>

      {/* 24-hour scrubber */}
      <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-4">
        <label htmlFor="ss-flow-hour" className="shrink-0 text-xs font-semibold" style={{ color: "var(--ss-text-secondary)" }}>
          Time of day: <span className="ss-tabular" style={{ color: "var(--ss-solar)" }}>{hour(selectedHour)}</span>
        </label>
        <input
          id="ss-flow-hour"
          aria-label="Inspect hour"
          type="range"
          min={0}
          max={23}
          step={1}
          value={selectedHour}
          onChange={(e) => setSelectedHour(Number(e.target.value))}
          className="ss-range w-full flex-1"
        />
        {focus && (
          <button type="button" className="ss-btn-ghost shrink-0" onClick={() => setFocus(null)}>
            Show all
          </button>
        )}
      </div>

      {/* Compact metric pills for narrow screens */}
      <div className="ss-flow-grid mt-3">
        <div className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}>
          <div className="text-xs" style={{ color: "var(--ss-text-muted)" }}>Solar</div>
          <div className="ss-tabular text-sm font-semibold" style={{ color: "var(--ss-solar)" }}>{num(pv, 1)} kW</div>
        </div>
        <div className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}>
          <div className="text-xs" style={{ color: "var(--ss-text-muted)" }}>Load</div>
          <div className="ss-tabular text-sm font-semibold" style={{ color: "var(--ss-load)" }}>{num(totalLoad, 1)} kW</div>
        </div>
        <div className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}>
          <div className="text-xs" style={{ color: "var(--ss-text-muted)" }}>Battery</div>
          <div className="ss-tabular text-sm font-semibold" style={{ color: "var(--ss-battery)" }}>{num(soc, 1)} kWh</div>
        </div>
        <div className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}>
          <div className="text-xs" style={{ color: "var(--ss-text-muted)" }}>Demand</div>
          <div className="ss-tabular text-sm font-semibold" style={{ color: nearLimit ? "var(--ss-danger)" : "var(--ss-text)" }}>{num(kva, 1)} kVA</div>
        </div>
      </div>
    </section>
  );
}
