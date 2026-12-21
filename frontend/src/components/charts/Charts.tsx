import { memo, useMemo, useState } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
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
  const [hovered, setHovered] = useState<number | null>(null);

  const { bars, maxY, ticks } = useMemo(() => {
    let running = naive;
    const rows: {
      name: string;
      shortName: string;
      start: number;
      end: number;
      delta: number;
      kind: "total" | "loss" | "real";
      note: string;
    }[] = [
      {
        name: "Calculator promise",
        shortName: "Promise",
        start: 0,
        end: naive,
        delta: naive,
        kind: "total",
        note: "Simple calculator estimate before real tariffs and losses.",
      },
    ];
    for (const f of factors) {
      const top = running;
      running = Math.max(0, running - f.amount_inr);
      rows.push({
        name: f.label,
        shortName: f.label.replace("Heat and system losses", "Heat & losses").replace("Time-of-Day pricing", "ToD pricing"),
        start: running,
        end: top,
        delta: -f.amount_inr,
        kind: "loss",
        note: f.explanation,
      });
    }
    rows.push({
      name: "Real savings",
      shortName: "Real savings",
      start: 0,
      end: real,
      delta: real,
      kind: "real",
      note: "Actual annual bill savings under this site's tariff.",
    });

    const peak = Math.max(naive, real, 1);
    const rawStep = (peak * 1.09) / 4;
    const stepMag = Math.pow(10, Math.floor(Math.log10(rawStep)));
    const niceUnit = [1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((m) => m * stepMag >= rawStep) ?? 10;
    const tickStep = niceUnit * stepMag;
    const ceiling = tickStep * 4;
    const yTicks = [0, tickStep, tickStep * 2, tickStep * 3, ceiling];
    return { bars: rows, maxY: ceiling, ticks: yTicks };
  }, [naive, real, factors]);

  const W = 760;
  const H = 295;
  const padL = 74;
  const padR = 16;
  const padT = 28;
  const padB = 46;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const y = (v: number) => padT + plotH - (v / maxY) * plotH;
  const slot = plotW / bars.length;
  const bw = Math.min(68, slot * 0.62);

  const activeBar = hovered !== null ? bars[hovered] : null;

  return (
    <div>
      <div className="ss-table-wrap">
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[540px]" aria-hidden>
          {/* Horizontal gridlines */}
          {ticks.map((t, idx) => {
            const yy = y(t);
            return (
              <g key={idx}>
                <line x1={padL} y1={yy} x2={W - padR} y2={yy} stroke="var(--ss-chart-grid)" strokeDasharray={idx === 0 ? undefined : "3 3"} />
                <text x={padL - 8} y={yy + 4} textAnchor="end" fontSize="11.5" fill="var(--ss-text-muted)">
                  {inr(t)}
                </text>
              </g>
            );
          })}

          {/* Step connectors + bars + direct value labels */}
          {bars.map((b, i) => {
            const cx = padL + i * slot + slot / 2;
            const x = cx - bw / 2;
            const yTop = y(Math.max(b.start, b.end));
            const yBot = y(Math.min(b.start, b.end));
            const bh = Math.max(4, yBot - yTop);
            const fill = b.kind === "total" ? "var(--ss-wf-total)" : b.kind === "real" ? "var(--ss-wf-real)" : "var(--ss-wf-loss)";
            const isDim = hovered !== null && hovered !== i;
            const valLabel = b.kind === "loss" ? `−${inr(Math.abs(b.delta))}` : inr(b.end);

            // Connector line to the next bar's level
            const nextLevel = b.kind === "total" ? b.end : b.start;
            const nextCx = padL + (i + 1) * slot + slot / 2;
            const showConn = i < bars.length - 1;

            return (
              <g
                key={b.name}
                style={{ cursor: "pointer", opacity: isDim ? 0.42 : 1, transition: "opacity 140ms ease" }}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
              >
                {showConn && (
                  <line
                    x1={x + bw}
                    y1={y(nextLevel)}
                    x2={nextCx - bw / 2}
                    y2={y(nextLevel)}
                    stroke="var(--ss-border-strong)"
                    strokeWidth="1.2"
                    strokeDasharray="3 3"
                  />
                )}
                <rect
                  x={x}
                  y={bh === 4 && b.kind === "loss" ? yTop - 1 : yTop}
                  width={bw}
                  height={bh}
                  rx="4"
                  fill={fill}
                />
                <text
                  x={cx}
                  y={Math.max(14, yTop - 8)}
                  textAnchor="middle"
                  fontSize="12"
                  fontWeight="700"
                  fill={b.kind === "loss" ? "var(--ss-wf-loss-ink)" : b.kind === "real" ? "var(--ss-wf-real-ink)" : "var(--ss-text)"}
                >
                  {valLabel}
                </text>
                <text x={cx} y={H - 18} textAnchor="middle" fontSize="11.5" fontWeight="500" fill="var(--ss-text-secondary)">
                  {b.shortName}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Hover detail bar + Legend */}
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3 text-xs" style={{ color: "var(--ss-text-muted)" }} aria-hidden>
        <div className="flex flex-wrap gap-4">
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--ss-wf-total)" }} />Calculator promise</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--ss-wf-loss)" }} />Reduction factor</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--ss-wf-real)" }} />Real savings</span>
        </div>
        {activeBar && (
          <span className="font-medium" style={{ color: "var(--ss-text)" }}>
            {activeBar.name}:{" "}
            <strong style={{ color: activeBar.kind === "loss" ? "var(--ss-wf-loss-ink)" : "var(--ss-wf-real-ink)" }}>
              {activeBar.kind === "loss" ? `−${inr(Math.abs(activeBar.delta))}` : inr(activeBar.end)}
            </strong>
            {activeBar.kind === "loss" ? ` (leaves ${inr(activeBar.start)})` : ""}
          </span>
        )}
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
              <Bar dataKey="clean" name="Clean panels" fill="var(--ss-chart-clean-bar)" radius={[3, 3, 0, 0]} />
              <Bar dataKey="soiled" name="With dust" fill="var(--ss-wf-loss)" radius={[3, 3, 0, 0]} />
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
              <Line dataKey="clean" name="If clean" stroke="var(--ss-chart-clean)" strokeDasharray="4 3" dot={false} strokeWidth={2} />
              <Line dataKey="soiled" name="Forecast with dust" stroke="var(--ss-chart-soiled)" strokeWidth={2.5} dot={false} />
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
              <Area dataKey="base" name="Base load (kWh)" stackId="load" fill="var(--ss-chart-base-fill)" fillOpacity={0.7} stroke="var(--ss-chart-base-stroke)" />
              <Area dataKey="jobs" name="Shiftable jobs (kWh)" stackId="load" fill="#E89B3C" fillOpacity={0.46} stroke="var(--ss-chart-soiled)" />
              <Area dataKey="charge" name="Battery charging (kWh)" stackId="load" fill="#19D272" fillOpacity={0.4} stroke="var(--ss-chart-clean)" />
              <Line dataKey="pv" name="Solar (kWh)" stroke="var(--ss-chart-soiled)" strokeWidth={2.5} dot={false} />
              <Line dataKey="grid" name="Grid import (kWh)" stroke="var(--ss-chart-grid-line)" strokeWidth={2} dot={false} />
              <Line dataKey="kva" name="Apparent power (kVA)" stroke="var(--ss-chart-kva)" strokeWidth={2} strokeDasharray="4 3" dot={false} />
              <ReferenceLine
                y={contractDemand}
                stroke="var(--ss-chart-kva)"
                strokeWidth={2}
                label={{ value: `Contract demand ${num(contractDemand)} kVA`, position: "insideTopRight", fill: "var(--ss-chart-kva)", fontSize: 12 }}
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
              <div className="absolute inset-y-0" style={{ left: `${(9 / 24) * 100}%`, width: `${(8 / 24) * 100}%`, background: "var(--ss-job-solar-bg)" }} />
              {/* Allowed window */}
              <div
                className="absolute inset-y-1 rounded-sm"
                title="Allowed window"
                style={{
                  left: `${(j.window_start / 24) * 100}%`,
                  width: `${((j.window_end - j.window_start) / 24) * 100}%`,
                  background: "var(--ss-job-window-bg)",
                }}
              />
              {/* Planned run */}
              <div
                className="absolute inset-y-1 rounded-sm"
                data-testid={`job-${j.job_id}`}
                style={{
                  left: `${(s / 24) * 100}%`,
                  width: `${(j.duration_h / 24) * 100}%`,
                  background: "var(--ss-job-run-bg)",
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
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--ss-job-run-bg)" }} />Scheduled run</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--ss-job-window-bg)" }} />Allowed window</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border" style={{ background: "var(--ss-job-solar-bg)", borderColor: "var(--ss-job-solar-border)" }} />Solar hours (09:00–17:00)</span>
      </div>
    </div>
  );
});
