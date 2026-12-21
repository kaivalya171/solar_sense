import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Alert, Infeasible, MeteringType, Plan as StoredPlan, PlanResult, SiteProfile } from "../api/types";
import { useApi } from "../api/useApi";
import { AlertsPanel } from "../components/AlertsPanel";
import { JobTimeline, PlanStack } from "../components/charts/Charts";
import { Card, Loaded, PageHeader, Stat } from "../components/common";
import { EnergyFlow } from "../components/EnergyFlow";
import { ErrorBanner } from "../components/ErrorBanner";
import { hour, inr, kwh, num } from "../lib/format";
import { useSite } from "../state/SiteContext";

type Preview = PlanResult | Infeasible;

const STATE_BADGE: Record<StoredPlan["state"], string> = {
  Proposed: "ss-badge-warning",
  Approved: "ss-badge-success",
  Rejected: "ss-badge-neutral",
  Superseded: "ss-badge-neutral",
};

export function PlanPage() {
  const { siteId } = useSite();
  const [profile] = useApi(() => api.get<SiteProfile>(`/sites/${siteId}`), [siteId]);
  const [packCost, setPackCost] = useState<number | null>(null);
  const [debouncedPackCost, setDebouncedPackCost] = useState<number | null>(null);
  const [metering, setMetering] = useState<MeteringType | null>(null);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedPackCost(packCost), 120);
    return () => window.clearTimeout(id);
  }, [packCost]);

  const hasOverrides = debouncedPackCost !== null || metering !== null;
  const overrides = { battery_pack_cost_inr: debouncedPackCost, metering_type: metering };
  const [preview, retryPreview] = useApi(() => api.post<Preview>("/plan/preview", { site_id: siteId, ...overrides }), [siteId, debouncedPackCost, metering]);
  // Avoid solving the exact same baseline plan twice on initial load.
  const [reference] = useApi(
    () => (hasOverrides ? api.post<Preview>("/plan/preview", { site_id: siteId }) : Promise.resolve({ ok: true as const, data: null })),
    [siteId, hasOverrides],
  );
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

  const ref = reference.state === "ready" && reference.data && reference.data.feasible ? reference.data : null;
  const battery = profile.state === "ready" ? profile.data.battery : null;
  const currentMetering = profile.state === "ready" ? profile.data.metering_type : "net";

  return (
    <div className="space-y-5">
      <PageHeader
        title="Plan"
        subtitle="Tomorrow's schedule for pumps, heaters, laundry and the battery. The optimiser keeps apparent power under the contract demand and prices battery wear. Nothing changes until you approve."
      />

      <Card title="What-if controls">
        <div className="flex flex-col gap-5 text-sm lg:flex-row lg:items-end lg:justify-between">
          {battery && (
            <label className="block flex-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium" style={{ color: "var(--ss-text)" }}>Battery pack cost: {inr(packCost ?? battery.pack_cost_inr)}</span>
                <span className="text-xs" style={{ color: "var(--ss-text-muted)" }}>Adjust to test wear-cost cycling</span>
              </div>
              <input
                aria-label="Battery pack cost"
                type="range"
                min={50000}
                max={2000000}
                step={10000}
                className="ss-range mt-2 block w-full lg:max-w-md"
                value={packCost ?? battery.pack_cost_inr}
                onChange={(e) => setPackCost(Number(e.target.value))}
              />
            </label>
          )}
          <fieldset className="shrink-0">
            <legend className="mb-1.5 text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ss-text-muted)" }}>
              Metering type
            </legend>
            <div
              className="inline-flex flex-wrap gap-1 rounded-lg border p-1"
              style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}
              role="radiogroup"
              aria-label="Metering type"
            >
              {(["net", "gross", "net_billing"] as const).map((m) => {
                const selected = (metering ?? currentMetering) === m;
                return (
                  <button
                    key={m}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setMetering(m)}
                    className="rounded-md px-3 py-1.5 text-xs font-medium capitalize transition"
                    style={selected
                      ? { background: "var(--ss-surface)", color: "var(--ss-text)", boxShadow: "var(--ss-shadow-xs)" }
                      : { color: "var(--ss-text-muted)", background: "transparent" }}
                  >
                    {m.replace("_", " ")}
                  </button>
                );
              })}
            </div>
          </fieldset>
          {(packCost !== null || metering !== null) && (
            <button type="button" className="ss-btn-ghost shrink-0" onClick={() => { setPackCost(null); setMetering(null); }}>
              Reset
            </button>
          )}
        </div>
      </Card>

      <Loaded data={preview} action="Planning tomorrow" retry={retryPreview}>
        {(p) =>
          !p.feasible ? (
            <div
              role="alert"
              className="rounded-xl border px-4 py-3 text-sm"
              style={{ background: "var(--ss-danger-soft)", borderColor: "var(--ss-danger-border)", color: "var(--ss-danger)" }}
            >
              {p.message}
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
                <Stat label="Plan cost tomorrow" tone="load" value={inr(p.plan_cost_inr)} note={`usual schedule ${inr(p.baseline_cost_inr)}`} />
                <Stat
                  label="Saved vs usual"
                  tone="battery"
                  value={
                    <span style={{ color: p.baseline_cost_inr - p.plan_cost_inr >= 0 ? "var(--ss-battery)" : "var(--ss-danger)" }}>
                      {inr(p.baseline_cost_inr - p.plan_cost_inr)}
                    </span>
                  }
                />
                <Stat
                  label="Peak apparent power"
                  tone={Math.max(...p.hourly.apparent_kva) >= p.contract_demand_kva * 0.9 ? "danger" : "neutral"}
                  value={`${num(Math.max(...p.hourly.apparent_kva))} kVA`}
                  note={`contract demand ${num(p.contract_demand_kva)} kVA`}
                />
                <Stat
                  label="Battery discharged"
                  tone="solar"
                  value={kwh(p.hourly.discharge_kwh.reduce((a, b) => a + b, 0))}
                  note={p.wear_cost_inr_per_kwh !== null ? `wear cost ₹${p.wear_cost_inr_per_kwh.toFixed(2)}/kWh` : "no battery"}
                />
              </div>

              {ref && (packCost !== null || metering !== null) && (
                <p className="text-sm" style={{ color: "var(--ss-text-secondary)" }} data-testid="cost-change">
                  Change in plan cost vs current settings: <strong style={{ color: "var(--ss-text)" }}>{inr(p.plan_cost_inr - ref.plan_cost_inr)}</strong>
                </p>
              )}

              <EnergyFlow hourly={p.hourly} contractDemand={p.contract_demand_kva} />
              <Card title="Hourly plan"><PlanStack hourly={p.hourly} contractDemand={p.contract_demand_kva} /></Card>
              <Card title="Job timeline"><JobTimeline jobs={p.jobs} starts={p.job_starts} /></Card>
            </>
          )
        }
      </Loaded>

      {actionError && <ErrorBanner kind={actionError.kind} action={actionError.action} message={actionError.message} onRetry={() => setActionError(null)} />}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Plans for tomorrow">
          <button
            type="button"
            disabled={busy}
            className="ss-btn-primary mb-3"
            onClick={() => act("Creating the plan", () => api.post<StoredPlan>("/plans", { site_id: siteId }))}
          >
            Create plan
          </button>
          <Loaded data={plans} action="Loading plans" retry={retryPlans}>
            {(list) => (
              <ul className="space-y-2.5">
                {list.length === 0 && (
                  <li className="ss-empty">
                    No plans yet. Click <strong>Create plan</strong> above to snapshot tomorrow&apos;s schedule for review.
                  </li>
                )}
                {[...list].reverse().map((pl) => (
                  <li
                    key={pl.plan_id}
                    className="rounded-lg border p-3.5 text-sm"
                    style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold" style={{ color: "var(--ss-text)" }}>v{pl.version} · {pl.origin}</span>
                      <span className={`ss-badge ${STATE_BADGE[pl.state]}`}>{pl.state}</span>
                    </div>
                    <div className="mt-1 text-xs" style={{ color: "var(--ss-text-muted)" }}>{pl.reason}</div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {Object.entries(pl.job_starts).map(([j, s]) => (
                        <span key={j} className="ss-badge ss-badge-neutral ss-tabular">
                          {j.replaceAll("_", " ")} · {hour(s)}
                        </span>
                      ))}
                      <span className="ss-badge ss-badge-info ss-tabular">{inr(pl.plan_cost_inr)}</span>
                    </div>
                    {pl.state === "Proposed" && (
                      <div className="mt-2.5 flex gap-2">
                        <button
                          type="button"
                          disabled={busy}
                          className="ss-btn-success"
                          onClick={() => act("Approving the plan", () => api.post(`/plans/${encodeURIComponent(pl.plan_id)}/approve`))}
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          className="ss-btn-ghost"
                          onClick={() => act("Rejecting the plan", () => api.post(`/plans/${encodeURIComponent(pl.plan_id)}/reject`))}
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Loaded>
        </Card>

        <Card title="Alerts">
          <div
            className="mb-3 rounded-lg border p-3 text-sm"
            style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}
          >
            <div className="mb-2 text-xs font-medium" style={{ color: "var(--ss-text-secondary)" }}>
              Cloud simulation (demo)
            </div>
            <div className="flex flex-wrap items-end gap-3 text-xs">
              <label>
                <span className="block" style={{ color: "var(--ss-text-muted)" }}>From</span>
                <input aria-label="Cloud from hour" className="ss-input mt-0.5 w-16" type="number" min={0} max={23} value={cloud.from} onChange={(e) => setCloud({ ...cloud, from: Number(e.target.value) })} />
              </label>
              <label>
                <span className="block" style={{ color: "var(--ss-text-muted)" }}>to</span>
                <input aria-label="Cloud to hour" className="ss-input mt-0.5 w-16" type="number" min={0} max={23} value={cloud.to} onChange={(e) => setCloud({ ...cloud, to: Number(e.target.value) })} />
              </label>
              <label>
                <span className="block" style={{ color: "var(--ss-text-muted)" }}>cut</span>
                <input aria-label="Cloud fraction" className="ss-input mt-0.5 w-16" type="number" min={0.05} max={1} step={0.05} value={cloud.fraction} onChange={(e) => setCloud({ ...cloud, fraction: Number(e.target.value) })} />
              </label>
              <label>
                <span className="block" style={{ color: "var(--ss-text-muted)" }}>now</span>
                <input aria-label="Current hour" className="ss-input mt-0.5 w-16" type="number" min={0} max={22} value={cloud.now} onChange={(e) => setCloud({ ...cloud, now: Number(e.target.value) })} />
              </label>
              <button
                type="button"
                disabled={busy}
                className="ss-btn-danger"
                onClick={() => act("Injecting cloud", () => api.post("/demo/inject-cloud", {
                  site_id: siteId,
                  fraction: cloud.fraction,
                  now_hour: cloud.now,
                  hours: Array.from({ length: Math.max(cloud.to - cloud.from + 1, 1) }, (_, i) => cloud.from + i),
                }))}
              >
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
