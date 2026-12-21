import { memo, useMemo } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Job, MonthlyYield, PlanHourly, WaterfallFactor } from "../../api/types";
import { hour, inr, kwh, MONTHS, num } from "../../lib/format";
import { DataTable } from "../common";

const H = Array.from({ length: 24 }, (_, h) => h);

const tooltipStyle = {
  backgroundColor: "var(--ss-chart-tooltip-bg)",
  borderColor: "var(--ss-border)",
  borderRadius: "8px",
  color: "var(--ss-text)",
  fontSize: "12px",
};

const axisTick = { fontSize: 11, fill: "var(--ss-text-muted)" };

export const Waterfall = memo(function Waterfall({ naive, real, factors }: { naive: number; real: number; factors: WaterfallFactor[] }) {
  const data = useMemo(() => {
    let running = naive;
    const rows = [{ name: "Calculator promise", base: 0, value: naive, kind: "total" }];
    for (const f of factors) {
      running -= f.amount_inr;
      rows.push({ name: f.label, base: Math.min(running, running + f.amount_inr), value: Math.abs(f.amount_inr), kind: "loss" });
    }
    rows.push({ name: "Real savings", base: 0, value: real, kind: "real" });
    return rows;
  }, [naive, real, factors]);

  return (
    <div>
      <div className="ss-table-wrap">
        <div className="h-80 min-w-[540px]" aria-hidden>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 12, right: 12, bottom: 38, left: 16 }}>
              <CartesianGrid stroke="var(--ss-chart-grid)" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" interval={0} tick={axisTick} angle={-15} textAnchor="end" stroke="var(--ss-border)" />
              <YAxis tickFormatter={(v: number) => inr(v)} width={84} tick={axisTick} stroke="var(--ss-border)" />
              <Tooltip contentStyle={tooltipStyle} formatter={(v) => inr(Number(v))} />
              <Bar dataKey="base" stackId="w" fill="transparent" />
              <Bar dataKey="value" stackId="w" radius={[3, 3, 0, 0]}>
                {data.map((d) => (
                  <Cell
                    key={d.name}
                    fill={d.kind === "total" ? "#7a6650" : d.kind === "real" ? "#00cec8" : "#ff9c5f"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-4 text-xs" style={{ color: "var(--ss-text-muted)" }} aria-hidden>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "#7a6650" }} />Calculator promise</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "#ff9c5f" }} />Reduction factor</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "#00cec8" }} />Real savings</span>
      </div>
      <DataTable
        caption="Savings waterfall"
        headers={["Step", "INR per year"]}
        rows={[["Calculator promise", inr(naive)], ...factors.map((f) => [f.label, `-${inr(f.amount_inr)}`]), ["Real savings", inr(real)]]}
      />
    </div>
  );
});

export const MonthlyYieldChart = memo(function MonthlyYieldChart({ monthly }: { monthly: MonthlyYield[] }) {
  const data = useMemo(
    () => monthly.map((m) => ({ month: MONTHS[m.month - 1], clean: m.clean_kwh, soiled: m.soiled_kwh })),
    [monthly],
  );
  return (
    <div>
      <div className="ss-table-wrap">
        <div className="h-64 min-w-[480px]" aria-hidden>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ left: 8, right: 8 }}>
              <CartesianGrid stroke="var(--ss-chart-grid)" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="month" tick={axisTick} stroke="var(--ss-border)" />
              <YAxis tickFormatter={(v: number) => num(v, 0)} tick={axisTick} stroke="var(--ss-border)" />
              <Tooltip contentStyle={tooltipStyle} formatter={(v) => kwh(Number(v))} />
              <Legend wrapperStyle={{ fontSize: "12px", color: "var(--ss-text-secondary)" }} />
              <Bar dataKey="clean" name="Clean panels" fill="#00cec8" radius={[3, 3, 0, 0]} />
              <Bar dataKey="soiled" name="With dust" fill="#ff9c5f" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      <DataTable
        caption="Monthly solar energy"
        headers={["Month", "Clean kWh", "With dust kWh"]}
        rows={data.map((d) => [d.month ?? "", num(d.clean, 0), num(d.soiled, 0)])}
      />
    </div>
  );
});

export const ForecastCurve = memo(function ForecastCurve({ soiled, clean }: { soiled: number[]; clean: number[] }) {
  const data = useMemo(
    () => H.map((h) => ({ hour: hour(h), clean: clean[h] ?? 0, soiled: soiled[h] ?? 0 })),
    [soiled, clean],
  );
  return (
    <div>
      <div className="ss-table-wrap">
        <div className="h-64 min-w-[480px]" aria-hidden>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ left: 4, right: 12, top: 8 }}>
              <CartesianGrid stroke="var(--ss-chart-grid)" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="hour" interval={2} tick={axisTick} stroke="var(--ss-border)" />
              <YAxis tick={axisTick} stroke="var(--ss-border)" />
              <Tooltip contentStyle={tooltipStyle} formatter={(v) => kwh(Number(v))} />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Line dataKey="clean" name="If clean" stroke="#00cec8" strokeDasharray="4 3" dot={false} strokeWidth={2} />
              <Line dataKey="soiled" name="Forecast with dust" stroke="#eb4203" strokeWidth={2.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
      <DataTable
        caption="Tomorrow's solar energy by hour"
        headers={["Hour", "Forecast kWh"]}
        rows={data.map((d) => [d.hour, num(d.soiled, 2)])}
      />
    </div>
  );
});

export const PlanStack = memo(function PlanStack({ hourly, contractDemand }: { hourly: PlanHourly; contractDemand: number }) {
  const data = useMemo(
    () => H.map((h) => ({
      hour: hour(h),
      base: hourly.base_kwh[h] ?? 0,
      jobs: hourly.jobs_kwh[h] ?? 0,
      charge: hourly.charge_kwh[h] ?? 0,
      pv: hourly.pv_kwh[h] ?? 0,
      grid: hourly.import_kwh[h] ?? 0,
      kva: hourly.apparent_kva[h] ?? 0,
    })),
    [hourly],
  );
  return (
    <div>
      <div className="ss-table-wrap">
        <div className="h-80 min-w-[540px]" aria-hidden>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data} margin={{ left: 4, right: 14, top: 10 }}>
              <CartesianGrid stroke="var(--ss-chart-grid)" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="hour" interval={1} tick={axisTick} stroke="var(--ss-border)" />
              <YAxis tick={axisTick} stroke="var(--ss-border)" />
              <Tooltip contentStyle={tooltipStyle} formatter={(v) => num(Number(v), 2)} />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Area dataKey="base" name="Base load (kWh)" stackId="load" fill="#fcefc3" fillOpacity={0.95} stroke="#d4bc79" />
              <Area dataKey="jobs" name="Shiftable jobs (kWh)" stackId="load" fill="#ff9c5f" fillOpacity={0.55} stroke="#ff9c5f" />
              <Area dataKey="charge" name="Battery charging (kWh)" stackId="load" fill="#00cec8" fillOpacity={0.5} stroke="#00cec8" />
              <Line dataKey="pv" name="Solar (kWh)" stroke="#e07b1a" strokeWidth={2.5} dot={false} />
              <Line dataKey="grid" name="Grid import (kWh)" stroke="#1f1914" strokeWidth={1.8} dot={false} />
              <Line dataKey="kva" name="Apparent power (kVA)" stroke="#eb4203" strokeWidth={2} strokeDasharray="4 3" dot={false} />
              <ReferenceLine
                y={contractDemand}
                stroke="#eb4203"
                strokeWidth={2}
                label={{ value: `Contract demand ${num(contractDemand)} kVA`, position: "insideTopRight", fill: "#eb4203", fontSize: 12 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
      <DataTable
        caption={`Plan by hour, contract demand ${num(contractDemand)} kVA`}
        headers={["Hour", "Solar kWh", "Base kWh", "Jobs kWh", "Grid kWh", "kVA"]}
        rows={data.map((d) => [d.hour, num(d.pv, 2), num(d.base, 2), num(d.jobs, 2), num(d.grid, 2), num(d.kva, 1)])}
      />
    </div>
  );
});

export const JobTimeline = memo(function JobTimeline({ jobs, starts }: { jobs: Job[]; starts: Record<string, number> }) {
  return (
    <div className="space-y-2.5" aria-label="Job timeline">
      <div className="hidden grid-cols-24 pl-40 text-xs sm:grid" style={{ gridTemplateColumns: "repeat(24, minmax(0, 1fr))", color: "var(--ss-text-muted)" }}>
        {H.map((h) => <span key={h}>{h % 3 === 0 ? h : ""}</span>)}
      </div>
      {jobs.map((j) => {
        const s = starts[j.job_id] ?? j.usual_start;
        return (
          <div key={j.job_id} className="flex flex-col gap-1.5 text-xs sm:flex-row sm:items-center sm:gap-3">
            <span className="truncate font-medium sm:w-36 sm:shrink-0" style={{ color: "var(--ss-text-secondary)" }}>
              {j.name}
            </span>
            <div className="relative h-6 flex-1 overflow-hidden rounded-md border" style={{ background: "var(--ss-surface-muted)", borderColor: "var(--ss-border)" }}>
              {/* Solar hours (09:00–17:00) */}
              <div className="absolute inset-y-0" style={{ left: `${(9 / 24) * 100}%`, width: `${(8 / 24) * 100}%`, background: "#e3faf9" }} />
              {/* Allowed window */}
              <div
                className="absolute inset-y-1 rounded-sm"
                title="Allowed window"
                style={{
                  left: `${(j.window_start / 24) * 100}%`,
                  width: `${((j.window_end - j.window_start) / 24) * 100}%`,
                  background: "rgba(122, 102, 80, 0.16)",
                }}
              />
              {/* Planned run */}
              <div
                className="absolute inset-y-1 rounded-sm"
                data-testid={`job-${j.job_id}`}
                style={{
                  left: `${(s / 24) * 100}%`,
                  width: `${(j.duration_h / 24) * 100}%`,
                  background: "#eb4203",
                }}
              />
            </div>
            <span className="ss-tabular sm:w-28 sm:shrink-0 sm:text-right" style={{ color: "var(--ss-text)" }}>
              {hour(s)}–{hour(s + j.duration_h)}
            </span>
          </div>
        );
      })}
      <div className="flex flex-wrap gap-4 pt-1 text-xs" style={{ color: "var(--ss-text-muted)" }} aria-hidden>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "#eb4203" }} />Scheduled run</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "rgba(122, 102, 80, 0.25)" }} />Allowed window</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border" style={{ background: "#e3faf9", borderColor: "#7ce8e4" }} />Solar hours (09:00–17:00)</span>
      </div>
    </div>
  );
});
