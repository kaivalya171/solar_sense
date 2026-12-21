import { useState } from "react";
import type { PlanHourly } from "../api/types";
import { hour, num } from "../lib/format";

interface EnergyFlowProps {
  hourly: PlanHourly;
  contractDemand?: number;
  title?: string;
}

/** Hourly power balance with color-coded tiles and a simple hour slider. */
export function EnergyFlow({ hourly, contractDemand, title = "Hourly power breakdown" }: EnergyFlowProps) {
  const [h, setH] = useState(11);

  const pv = hourly.pv_kwh[h] ?? 0;
  const base = hourly.base_kwh[h] ?? 0;
  const jobs = hourly.jobs_kwh[h] ?? 0;
  const load = base + jobs;
  const imp = hourly.import_kwh[h] ?? 0;
  const exp = hourly.export_kwh[h] ?? 0;
  const chg = hourly.charge_kwh[h] ?? 0;
  const dis = hourly.discharge_kwh[h] ?? 0;
  const soc = hourly.soc_kwh[h] ?? 0;
  const kva = hourly.apparent_kva[h] ?? 0;
  const nearLimit = contractDemand ? kva >= contractDemand * 0.9 : false;

  const rateNote = h >= 9 && h < 17 ? "Solar hours (20% lower rate)" : h >= 18 && h < 22 ? "Evening peak (20% higher rate)" : "Normal tariff rate";

  return (
    <section className="ss-card" aria-label={title}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="ss-card-title mb-0">{title}</h2>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ss-text-muted)" }}>
            {hour(h)}–{hour((h + 1) % 24)} · {rateNote}
          </p>
        </div>
        {nearLimit && <span className="ss-badge ss-badge-danger">Near contract demand</span>}
      </div>

      <div className="ss-flow-grid">
        <div className="ss-flow-tile ss-flow-tile-solar">
          <div className="text-xs font-medium" style={{ color: "var(--ss-solar)" }}>Solar generation</div>
          <div className="ss-tabular mt-1 text-xl font-bold" style={{ color: "var(--ss-solar)" }}>{num(pv, 1)} kW</div>
          <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-secondary)" }}>
            {pv > 0.05 ? "Producing power" : "No sunlight"}
          </div>
        </div>

        <div className="ss-flow-tile ss-flow-tile-load">
          <div className="text-xs font-medium" style={{ color: "var(--ss-load)" }}>Site usage</div>
          <div className="ss-tabular mt-1 text-xl font-bold" style={{ color: "var(--ss-load)" }}>{num(load, 1)} kW</div>
          <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-secondary)" }}>
            {jobs > 0 ? `${num(base, 1)} base + ${num(jobs, 1)} jobs` : "Base load only"}
          </div>
        </div>

        <div className="ss-flow-tile ss-flow-tile-battery">
          <div className="text-xs font-medium" style={{ color: "var(--ss-battery)" }}>Battery</div>
          <div className="ss-tabular mt-1 text-xl font-bold" style={{ color: "var(--ss-battery)" }}>{num(soc, 1)} kWh</div>
          <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-secondary)" }}>
            {chg > 0.05 ? `Charging ${num(chg, 1)} kW` : dis > 0.05 ? `Discharging ${num(dis, 1)} kW` : "Idle"}
          </div>
        </div>

        <div className={`ss-flow-tile ${nearLimit ? "ss-flow-tile-danger" : "ss-flow-tile-grid"}`}>
          <div className="text-xs font-medium" style={{ color: nearLimit ? "var(--ss-danger)" : "var(--ss-text-secondary)" }}>Grid</div>
          <div className="ss-tabular mt-1 text-xl font-bold" style={{ color: nearLimit ? "var(--ss-danger)" : "var(--ss-text)" }}>
            {exp > 0.05 ? `${num(exp, 1)} kW out` : `${num(imp, 1)} kW in`}
          </div>
          <div className="mt-0.5 text-xs" style={{ color: nearLimit ? "var(--ss-danger)" : "var(--ss-text-muted)" }}>
            {contractDemand ? `${num(kva, 1)} of ${num(contractDemand, 0)} kVA` : exp > 0.05 ? "Exporting" : "Importing"}
          </div>
        </div>
      </div>

      <div className="mt-4 flex items-center gap-3">
        <label htmlFor="ss-flow-hour" className="shrink-0 text-xs font-medium" style={{ color: "var(--ss-text-muted)" }}>
          Hour
        </label>
        <input
          id="ss-flow-hour"
          aria-label="Inspect hour"
          type="range"
          min={0}
          max={23}
          step={1}
          value={h}
          onChange={(e) => setH(Number(e.target.value))}
          className="ss-range flex-1"
        />
        <span className="ss-tabular w-12 shrink-0 text-right text-xs font-semibold" style={{ color: "var(--ss-accent)" }}>
          {hour(h)}
        </span>
      </div>
    </section>
  );
}
