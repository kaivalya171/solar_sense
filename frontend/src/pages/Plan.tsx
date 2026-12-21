import { useState } from "react";
import { api } from "../api/client";
import type { Alert, Infeasible, MeteringType, Plan as StoredPlan, PlanResult, SiteProfile } from "../api/types";
import { useApi } from "../api/useApi";
import { AlertsPanel } from "../components/AlertsPanel";
import { JobTimeline, PlanStack } from "../components/charts/Charts";
import { Card, Loaded, PageHeader, Stat } from "../components/common";
import { ErrorBanner } from "../components/ErrorBanner";
import { hour, inr, kwh, num } from "../lib/format";
import { useSite } from "../state/SiteContext";

type Preview = PlanResult | Infeasible;

const STATE_STYLE: Record<StoredPlan["state"], string> = {
  Proposed: "bg-amber-100 text-amber-900",
  Approved: "bg-emerald-100 text-emerald-900",
  Rejected: "bg-slate-200 text-slate-700",
  Superseded: "bg-slate-100 text-slate-500",
};

export function PlanPage() {
  const { siteId } = useSite();
  const [profile] = useApi(() => api.get<SiteProfile>(`/sites/${siteId}`), [siteId]);
  const [packCost, setPackCost] = useState<number | null>(null);
  const [metering, setMetering] = useState<MeteringType | null>(null);
  const overrides = { battery_pack_cost_inr: packCost, metering_type: metering };
  const [preview, retryPreview] = useApi(() => api.post<Preview>("/plan/preview", { site_id: siteId, ...overrides }), [siteId, packCost, metering]);
  const [reference] = useApi(() => api.post<Preview>("/plan/preview", { site_id: siteId }), [siteId]);
  const [tick, setTick] = useState(0);
  const refresh = () => setTick((t) => t + 1);
  const [plans, retryPlans] = useApi(() => api.get<StoredPlan[]>(`/plans?site_id=${siteId}`), [siteId, tick]);
  const [alerts, retryAlerts] = useApi(() => api.get<Alert[]>(`/alerts?site_id=${siteId}`), [siteId, tick]);
  const [actionError, setActionError] = useState<{ action: string; message: string; kind: "busy" | "error" } | null>(null);
  const [cloud, setCloud] = useState({ from: 10, to: 15, fraction: 0.9, now: 8 });
  const [busy, setBusy] = useState(false);

  async function act(action: string, call: () => Promise<{ ok: boolean; message?: string; kind?: "busy" | "error" }>) {
    setBusy(true);
    setActionError(null);
    const r = await call();
    setBusy(false);
    if (!r.ok) setActionError({ action, message: r.message ?? "", kind: r.kind ?? "error" });
    refresh();
  }

  const ref = reference.state === "ready" && reference.data.feasible ? reference.data : null;
  const battery = profile.state === "ready" ? profile.data.battery : null;
  const currentMetering = profile.state === "ready" ? profile.data.metering_type : "net";

  return (
    <div className="space-y-5">
      <PageHeader title="Plan" subtitle="Tomorrow's schedule for pumps, heaters, laundry and the battery. The optimiser keeps apparent power under the contract demand and prices battery wear. Nothing changes until you approve." />

      <Card title="What-if controls">
        <div className="flex flex-wrap items-end gap-6 text-sm">
          {battery && (
            <label className="block">
              <span className="font-medium">Battery pack cost: {inr(packCost ?? battery.pack_cost_inr)}</span>
              <input aria-label="Battery pack cost" type="range" min={50000} max={2000000} step={10000} className="mt-1 block w-72"
                value={packCost ?? battery.pack_cost_inr} onChange={(e) => setPackCost(Number(e.target.value))} />
            </label>
          )}
          <fieldset>
            <legend className="font-medium">Metering type</legend>
            <div className="mt-1 flex gap-1" role="radiogroup" aria-label="Metering type">
              {(["net", "gross", "net_billing"] as const).map((m) => (
                <button key={m} type="button" role="radio" aria-checked={(metering ?? currentMetering) === m} onClick={() => setMetering(m)}
                  className={`rounded px-3 py-1 ${(metering ?? currentMetering) === m ? "bg-amber-600 text-white" : "bg-slate-100"}`}>
                  {m.replace("_", " ")}
                </button>
              ))}
            </div>
          </fieldset>
          {(packCost !== null || metering !== null) && (
            <button type="button" className="text-sky-700 underline" onClick={() => { setPackCost(null); setMetering(null); }}>Reset</button>
          )}
        </div>
      </Card>

      <Loaded data={preview} action="Planning tomorrow" retry={retryPreview}>
        {(p) =>
          !p.feasible ? (
            <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-900">{p.message}</div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                <Stat label="Plan cost tomorrow" value={inr(p.plan_cost_inr)} note={`usual schedule ${inr(p.baseline_cost_inr)}`} />
                <Stat label="Saved vs usual" value={inr(p.baseline_cost_inr - p.plan_cost_inr)} />
                <Stat label="Peak apparent power" value={`${num(Math.max(...p.hourly.apparent_kva))} kVA`} note={`contract demand ${num(p.contract_demand_kva)} kVA`} />
                <Stat label="Battery discharged" value={kwh(p.hourly.discharge_kwh.reduce((a, b) => a + b, 0))}
                  note={p.wear_cost_inr_per_kwh !== null ? `wear cost ₹${p.wear_cost_inr_per_kwh.toFixed(2)}/kWh` : "no battery"} />
              </div>
              {ref && (packCost !== null || metering !== null) && (
                <p className="text-sm text-slate-700" data-testid="cost-change">
                  Change in plan cost vs current settings: <strong>{inr(p.plan_cost_inr - ref.plan_cost_inr)}</strong>
                </p>
              )}
              <Card title="Hourly plan"><PlanStack hourly={p.hourly} contractDemand={p.contract_demand_kva} /></Card>
              <Card title="Job timeline"><JobTimeline jobs={p.jobs} starts={p.job_starts} /></Card>
            </>
          )
        }
      </Loaded>

      {actionError && <ErrorBanner kind={actionError.kind} action={actionError.action} message={actionError.message} onRetry={() => setActionError(null)} />}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Plans for tomorrow">
          <button type="button" disabled={busy} className="mb-3 rounded bg-amber-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
            onClick={() => act("Creating the plan", () => api.post<StoredPlan>("/plans", { site_id: siteId }))}>
            Create plan
          </button>
          <Loaded data={plans} action="Loading plans" retry={retryPlans}>
            {(list) => (
              <ul className="space-y-2">
                {list.length === 0 && <li className="text-sm text-slate-500">No plans yet.</li>}
                {[...list].reverse().map((pl) => (
                  <li key={pl.plan_id} className="rounded border border-slate-200 p-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">v{pl.version} · {pl.origin}</span>
                      <span className={`rounded px-2 py-0.5 text-xs font-semibold ${STATE_STYLE[pl.state]}`}>{pl.state}</span>
                    </div>
                    <div className="mt-1 text-xs text-slate-600">{pl.reason}</div>
                    <div className="mt-1 text-xs text-slate-600">
                      {Object.entries(pl.job_starts).map(([j, s]) => `${j.replaceAll("_", " ")} ${hour(s)}`).join(" · ")} · {inr(pl.plan_cost_inr)}
                    </div>
                    {pl.state === "Proposed" && (
                      <div className="mt-2 flex gap-2">
                        <button type="button" disabled={busy} className="rounded bg-emerald-600 px-3 py-1 text-xs font-semibold text-white"
                          onClick={() => act("Approving the plan", () => api.post(`/plans/${encodeURIComponent(pl.plan_id)}/approve`))}>Approve</button>
                        <button type="button" disabled={busy} className="rounded bg-slate-200 px-3 py-1 text-xs font-semibold"
                          onClick={() => act("Rejecting the plan", () => api.post(`/plans/${encodeURIComponent(pl.plan_id)}/reject`))}>Reject</button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Loaded>
        </Card>

        <Card title="Alerts">
          <div className="mb-3 rounded border border-dashed border-slate-300 p-3 text-sm">
            <div className="mb-2 font-medium">Demo: Inject cloud</div>
            <div className="flex flex-wrap items-end gap-3">
              <label>From <input aria-label="Cloud from hour" className="w-14 rounded border px-1" type="number" min={0} max={23} value={cloud.from} onChange={(e) => setCloud({ ...cloud, from: Number(e.target.value) })} /></label>
              <label>to <input aria-label="Cloud to hour" className="w-14 rounded border px-1" type="number" min={0} max={23} value={cloud.to} onChange={(e) => setCloud({ ...cloud, to: Number(e.target.value) })} /></label>
              <label>cut <input aria-label="Cloud fraction" className="w-16 rounded border px-1" type="number" min={0.05} max={1} step={0.05} value={cloud.fraction} onChange={(e) => setCloud({ ...cloud, fraction: Number(e.target.value) })} /></label>
              <label>now <input aria-label="Current hour" className="w-14 rounded border px-1" type="number" min={0} max={22} value={cloud.now} onChange={(e) => setCloud({ ...cloud, now: Number(e.target.value) })} /></label>
              <button type="button" disabled={busy} className="rounded bg-slate-800 px-3 py-1 font-semibold text-white"
                onClick={() => act("Injecting cloud", () => api.post("/demo/inject-cloud", {
                  site_id: siteId, fraction: cloud.fraction, now_hour: cloud.now,
                  hours: Array.from({ length: Math.max(cloud.to - cloud.from + 1, 1) }, (_, i) => cloud.from + i),
                }))}>
                Inject cloud
              </button>
            </div>
          </div>
          <Loaded data={alerts} action="Loading alerts" retry={retryAlerts}>{(a) => <AlertsPanel alerts={a} />}</Loaded>
        </Card>
      </div>
    </div>
  );
}
