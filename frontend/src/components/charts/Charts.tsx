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
import { DataTable } from "../common";
import { hour, inr, kwh, MONTHS, num } from "../../lib/format";

const H = Array.from({ length: 24 }, (_, h) => h);

export function Waterfall({ naive, real, factors }: { naive: number; real: number; factors: WaterfallFactor[] }) {
  let running = naive;
  const data = [{ name: "Calculator promise", base: 0, value: naive, kind: "total" }];
  for (const f of factors) {
    running -= f.amount_inr;
    data.push({ name: f.label, base: Math.min(running, running + f.amount_inr), value: Math.abs(f.amount_inr), kind: "loss" });
  }
  data.push({ name: "Real savings", base: 0, value: real, kind: "real" });
  return (
    <div>
      <div className="h-80" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 10, right: 10, bottom: 30, left: 20 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="name" interval={0} tick={{ fontSize: 11 }} angle={-15} textAnchor="end" />
            <YAxis tickFormatter={(v: number) => inr(v)} width={80} />
            <Tooltip formatter={(v) => inr(Number(v))} />
            <Bar dataKey="base" stackId="w" fill="transparent" />
            <Bar dataKey="value" stackId="w">
              {data.map((d) => (
                <Cell key={d.name} fill={d.kind === "total" ? "#94a3b8" : d.kind === "real" ? "#059669" : "#f59e0b"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <DataTable caption="Savings waterfall" headers={["Step", "INR per year"]}
        rows={[["Calculator promise", inr(naive)], ...factors.map((f) => [f.label, `-${inr(f.amount_inr)}`]), ["Real savings", inr(real)]]} />
    </div>
  );
}

export function MonthlyYieldChart({ monthly }: { monthly: MonthlyYield[] }) {
  const data = monthly.map((m) => ({ month: MONTHS[m.month - 1], clean: m.clean_kwh, soiled: m.soiled_kwh }));
  return (
    <div>
      <div className="h-64" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ left: 10 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="month" />
            <YAxis tickFormatter={(v: number) => num(v, 0)} />
            <Tooltip formatter={(v) => kwh(Number(v))} />
            <Legend />
            <Bar dataKey="clean" name="Clean panels" fill="#fcd34d" />
            <Bar dataKey="soiled" name="With dust" fill="#b45309" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <DataTable caption="Monthly solar energy" headers={["Month", "Clean kWh", "With dust kWh"]}
        rows={data.map((d) => [d.month ?? "", num(d.clean, 0), num(d.soiled, 0)])} />
    </div>
  );
}

export function ForecastCurve({ soiled, clean }: { soiled: number[]; clean: number[] }) {
  const data = H.map((h) => ({ hour: hour(h), clean: clean[h] ?? 0, soiled: soiled[h] ?? 0 }));
  return (
    <div>
      <div className="h-64" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="hour" interval={2} />
            <YAxis />
            <Tooltip formatter={(v) => kwh(Number(v))} />
            <Legend />
            <Line dataKey="clean" name="If clean" stroke="#fbbf24" strokeDasharray="4 3" dot={false} />
            <Line dataKey="soiled" name="Forecast with dust" stroke="#b45309" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <DataTable caption="Tomorrow's solar energy by hour" headers={["Hour", "Forecast kWh"]}
        rows={data.map((d) => [d.hour, num(d.soiled, 2)])} />
    </div>
  );
}

export function PlanStack({ hourly, contractDemand }: { hourly: PlanHourly; contractDemand: number }) {
  const data = H.map((h) => ({
    hour: hour(h),
    base: hourly.base_kwh[h] ?? 0,
    jobs: hourly.jobs_kwh[h] ?? 0,
    charge: hourly.charge_kwh[h] ?? 0,
    pv: hourly.pv_kwh[h] ?? 0,
    grid: hourly.import_kwh[h] ?? 0,
    kva: hourly.apparent_kva[h] ?? 0,
  }));
  return (
    <div>
      <div className="h-80" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="hour" interval={1} tick={{ fontSize: 11 }} />
            <YAxis />
            <Tooltip formatter={(v) => num(Number(v), 2)} />
            <Legend />
            <Area dataKey="base" name="Base load (kWh)" stackId="load" fill="#cbd5e1" stroke="#94a3b8" />
            <Area dataKey="jobs" name="Shiftable jobs (kWh)" stackId="load" fill="#fdba74" stroke="#f97316" />
            <Area dataKey="charge" name="Battery charging (kWh)" stackId="load" fill="#a5b4fc" stroke="#6366f1" />
            <Line dataKey="pv" name="Solar (kWh)" stroke="#eab308" strokeWidth={2} dot={false} />
            <Line dataKey="grid" name="Grid import (kWh)" stroke="#0f172a" strokeWidth={2} dot={false} />
            <Line dataKey="kva" name="Apparent power (kVA)" stroke="#dc2626" strokeDasharray="2 2" dot={false} />
            <ReferenceLine y={contractDemand} stroke="#dc2626" strokeWidth={2}
              label={{ value: `Contract demand ${num(contractDemand)} kVA`, position: "insideTopRight", fill: "#dc2626", fontSize: 12 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <DataTable caption={`Plan by hour, contract demand ${num(contractDemand)} kVA`}
        headers={["Hour", "Solar kWh", "Base kWh", "Jobs kWh", "Grid kWh", "kVA"]}
        rows={data.map((d) => [d.hour, num(d.pv, 2), num(d.base, 2), num(d.jobs, 2), num(d.grid, 2), num(d.kva, 1)])} />
    </div>
  );
}

export function JobTimeline({ jobs, starts }: { jobs: Job[]; starts: Record<string, number> }) {
  return (
    <div className="space-y-1" aria-label="Job timeline">
      <div className="ml-40 grid grid-cols-24 text-[10px] text-slate-400" style={{ gridTemplateColumns: "repeat(24, minmax(0, 1fr))" }}>
        {H.map((h) => <span key={h}>{h % 3 === 0 ? h : ""}</span>)}
      </div>
      {jobs.map((j) => {
        const s = starts[j.job_id] ?? j.usual_start;
        return (
          <div key={j.job_id} className="flex items-center gap-2 text-xs">
            <span className="w-38 shrink-0 truncate text-slate-700" style={{ width: "9.5rem" }}>{j.name}</span>
            <div className="relative h-5 flex-1 rounded bg-slate-100">
              <div className="absolute h-5 rounded bg-slate-200" title="Allowed window"
                style={{ left: `${(j.window_start / 24) * 100}%`, width: `${((j.window_end - j.window_start) / 24) * 100}%` }} />
              <div className="absolute h-5 rounded bg-orange-500" data-testid={`job-${j.job_id}`}
                style={{ left: `${(s / 24) * 100}%`, width: `${(j.duration_h / 24) * 100}%` }} />
            </div>
            <span className="w-24 shrink-0 text-right tabular-nums">{hour(s)}–{hour(s + j.duration_h)}</span>
          </div>
        );
      })}
    </div>
  );
}
