import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { Battery, BillExtraction, Job, SiteProfile, SiteProfileInput, SiteSummary } from "../api/types";
import { useApi } from "../api/useApi";
import { BillUpload } from "../components/BillUpload";
import { Card, Loaded, PageHeader } from "../components/common";
import { ErrorBanner } from "../components/ErrorBanner";
import { MONTHS } from "../lib/format";
import { profileDefects } from "../lib/validateProfile";
import { useSite } from "../state/SiteContext";

type Draft = SiteProfileInput & { jobs: Job[] };

function toDraft(p: SiteProfile): Draft {
  const { site_id: _s, data_site_id: _d, confirmed: _c, name: _n, ...rest } = p;
  return { ...rest };
}

function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="text-xs font-semibold" style={{ color: "var(--ss-text-secondary)" }}>{label}</span>
      <div className="mt-1">{children}</div>
      {error && <span className="mt-0.5 block text-xs" style={{ color: "var(--ss-danger)" }} role="status">{error}</span>}
    </label>
  );
}

const numOrNull = (v: string): number | null => (v === "" ? null : Number(v));

export function ProfileForm({ initial, onConfirm, submitLabel = "Confirm profile" }: {
  initial: Draft;
  onConfirm: (d: Draft) => Promise<Record<string, string> | null>;
  submitLabel?: string;
}) {
  const [d, setD] = useState<Draft>(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  useEffect(() => setD(initial), [initial]);

  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => {
    setSaved(false);
    setD((prev) => ({ ...prev, [k]: v }));
  };
  const setPv = (k: keyof NonNullable<Draft["pv"]>, v: number) => d.pv && set("pv", { ...d.pv, [k]: v });
  const setBat = (k: keyof Battery, v: number) => d.battery && set("battery", { ...d.battery, [k]: v });
  const setJob = (i: number, k: keyof Job, v: number | string) =>
    set("jobs", d.jobs.map((j, idx) => (idx === i ? { ...j, [k]: v } : j)));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const defects = profileDefects(d);
    setErrors(defects);
    if (Object.keys(defects).length) return;
    const serverErrors = await onConfirm(d);
    setErrors(serverErrors ?? {});
    setSaved(!serverErrors);
  }

  return (
    <form onSubmit={submit} aria-label="Site profile" className="space-y-5">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="DISCOM" error={errors.discom}>
          <select className="ss-input" value={d.discom ?? ""} onChange={(e) => set("discom", (e.target.value || null) as Draft["discom"])}>
            <option value="">Select…</option>
            <option value="JVVNL">JVVNL (Jaipur)</option>
            <option value="AVVNL">AVVNL (Ajmer)</option>
          </select>
        </Field>
        <Field label="Consumer category" error={errors.category}>
          <select className="ss-input" value={d.category ?? ""} onChange={(e) => set("category", e.target.value || undefined)}>
            <option value="">Select…</option>
            <option value="DS">Domestic (DS)</option>
            <option value="NDS">Non-domestic (NDS)</option>
          </select>
        </Field>
        <Field label="Metering type" error={errors.metering_type}>
          <select className="ss-input" value={d.metering_type ?? ""} onChange={(e) => set("metering_type", (e.target.value || undefined) as Draft["metering_type"])}>
            <option value="">Select…</option>
            <option value="net">Net metering</option>
            <option value="gross">Gross metering</option>
            <option value="net_billing">Net billing</option>
          </select>
        </Field>
        <Field label="Sanctioned load (kW)" error={errors.sanctioned_kw}>
          <input aria-label="Sanctioned load (kW)" className="ss-input" type="number" step="any" value={d.sanctioned_kw ?? ""}
            onChange={(e) => set("sanctioned_kw", numOrNull(e.target.value) as number)} />
        </Field>
        <Field label="Contract demand (kVA)" error={errors.contract_demand_kva}>
          <input aria-label="Contract demand (kVA)" className="ss-input" type="number" step="any" value={d.contract_demand_kva ?? ""}
            onChange={(e) => set("contract_demand_kva", numOrNull(e.target.value) as number)} />
        </Field>
        <Field label="Recorded max demand (kVA)">
          <input className="ss-input" type="number" step="any" value={d.recorded_max_demand_kva ?? ""}
            onChange={(e) => set("recorded_max_demand_kva", numOrNull(e.target.value) as number)} />
        </Field>
      </div>

      <Field label="Billed units, last 12 months (kWh)" error={errors.monthly_units}>
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-6 lg:grid-cols-12">
          {MONTHS.map((m, i) => (
            <input
              key={m}
              aria-label={`Units ${m}`}
              placeholder={m}
              className="ss-input ss-tabular px-2"
              type="number"
              step="any"
              value={d.monthly_units?.[i] ?? ""}
              onChange={(e) => {
                const units = [...(d.monthly_units ?? [])];
                while (units.length < 12) units.push(Number.NaN);
                units[i] = e.target.value === "" ? Number.NaN : Number(e.target.value);
                set("monthly_units", units);
              }}
            />
          ))}
        </div>
      </Field>

      {d.pv && (
        <fieldset className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <legend className="mb-2 text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ss-solar)" }}>Rooftop PV</legend>
          <Field label="Size (kWp)"><input aria-label="PV size (kWp)" className="ss-input" type="number" step="any" value={d.pv.kwp} onChange={(e) => setPv("kwp", Number(e.target.value))} /></Field>
          <Field label="Tilt (°)"><input className="ss-input" type="number" value={d.pv.tilt_deg} onChange={(e) => setPv("tilt_deg", Number(e.target.value))} /></Field>
          <Field label="Azimuth (°, 180 = south)"><input className="ss-input" type="number" value={d.pv.azimuth_deg} onChange={(e) => setPv("azimuth_deg", Number(e.target.value))} /></Field>
          <Field label="System losses (%)"><input className="ss-input" type="number" value={d.pv.system_loss_pct} onChange={(e) => setPv("system_loss_pct", Number(e.target.value))} /></Field>
        </fieldset>
      )}

      {d.battery && (
        <fieldset className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <legend className="mb-2 text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ss-battery)" }}>Battery</legend>
          <Field label="Usable (kWh)"><input aria-label="Battery usable (kWh)" className="ss-input" type="number" value={d.battery.usable_kwh} onChange={(e) => setBat("usable_kwh", Number(e.target.value))} /></Field>
          <Field label="Max power (kW)"><input className="ss-input" type="number" value={d.battery.max_power_kw} onChange={(e) => setBat("max_power_kw", Number(e.target.value))} /></Field>
          <Field label="Pack cost (₹)"><input className="ss-input" type="number" value={d.battery.pack_cost_inr} onChange={(e) => setBat("pack_cost_inr", Number(e.target.value))} /></Field>
          <Field label="Cycle life"><input className="ss-input" type="number" value={d.battery.cycle_life} onChange={(e) => setBat("cycle_life", Number(e.target.value))} /></Field>
        </fieldset>
      )}

      <fieldset>
        <legend className="mb-2 text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ss-load)" }}>Deferrable loads</legend>
        <div className="ss-table-wrap">
          <table className="ss-table" style={{ minWidth: "680px" }}>
            <thead>
              <tr><th>Name</th><th>kW</th><th>Hours</th><th>Window from</th><th>Window to</th><th>Usual start</th><th>Power factor</th></tr>
            </thead>
            <tbody>
              {d.jobs.map((j, i) => (
                <tr key={j.job_id}>
                  <td><input aria-label={`Job ${i + 1} name`} className="ss-input" value={j.name} onChange={(e) => setJob(i, "name", e.target.value)} /></td>
                  {(["kw", "duration_h", "window_start", "window_end", "usual_start", "power_factor"] as const).map((k) => (
                    <td key={k}>
                      <input aria-label={`${j.name} ${k}`} className="ss-input ss-tabular" type="number" step="any" value={j[k]} onChange={(e) => setJob(i, k, Number(e.target.value))} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </fieldset>

      {errors.request && <p className="text-sm" style={{ color: "var(--ss-danger)" }}>{errors.request}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className="ss-btn-primary">{submitLabel}</button>
        {saved && <span className="text-sm font-medium" style={{ color: "var(--ss-battery)" }}>Profile confirmed.</span>}
      </div>
    </form>
  );
}

export function draftFromBill(b: BillExtraction, template: SiteProfile | null): Draft {
  return {
    discom: (b.discom ?? undefined) as Draft["discom"],
    category: b.category ?? undefined,
    sanctioned_kw: b.sanctioned_kw ?? undefined,
    contract_demand_kva: b.contract_demand_kva ?? undefined,
    metering_type: (b.metering_type ?? undefined) as Draft["metering_type"],
    monthly_units: b.monthly_units ?? undefined,
    recorded_max_demand_kva: b.recorded_max_demand_kva ?? undefined,
    pv: template?.pv,
    battery: template?.battery ?? null,
    jobs: template?.jobs ?? [],
    base_power_factor: template?.base_power_factor ?? 0.95,
    notification_email: null,
  };
}

const GUIDE_KEY = "solarsense-onboard-guide-dismissed";

export function Onboard({ aiDown = false }: { aiDown?: boolean }) {
  const { siteId, setSiteId } = useSite();
  const [tick, setTick] = useState(0);
  const [showGuide, setShowGuide] = useState(() => {
    try {
      return window.localStorage.getItem(GUIDE_KEY) !== "1";
    } catch {
      return true;
    }
  });
  const [sites, retrySites] = useApi(() => api.get<SiteSummary[]>("/sites"), [tick]);
  const [profile, retryProfile] = useApi(() => api.get<SiteProfile>(`/sites/${siteId}`), [siteId]);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [fromBill, setFromBill] = useState<Draft | null>(null);

  const dismissGuide = () => {
    setShowGuide(false);
    try {
      window.localStorage.setItem(GUIDE_KEY, "1");
    } catch {
      /* ignore storage errors */
    }
  };

  async function confirmNew(d: Draft): Promise<Record<string, string> | null> {
    const r = await api.post<{ site_id: string; data_site_id: string }>("/sites", { name: "Site from bill", profile: d });
    if (!r.ok) return r.fields ?? { request: r.message };
    setFromBill(null);
    setSiteId(r.data.site_id);
    setTick((t) => t + 1);
    return null;
  }

  async function confirm(d: Draft): Promise<Record<string, string> | null> {
    setSaveError(null);
    const r = await api.put<SiteProfile>(`/sites/${siteId}/profile`, d);
    if (r.ok) return null;
    if (r.fields) return r.fields;
    setSaveError(r.message);
    return { request: r.message };
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Onboard"
        subtitle="Pick a demo site or upload a bill, then check and confirm every field. SolarSense uses a profile only after you confirm it."
      />
      {showGuide && (
        <section
          className="ss-card"
          aria-label="Quick start"
          style={{ borderColor: "var(--ss-solar-border)", background: "var(--ss-solar-soft)" }}
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ss-solar)" }}>
              3 quick steps to your real savings
            </span>
            <button type="button" className="ss-btn-ghost" onClick={dismissGuide}>
              Dismiss
            </button>
          </div>
          <ol className="grid grid-cols-1 gap-2.5 text-xs sm:grid-cols-3">
            <li className="rounded-lg border p-2.5" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface)" }}>
              <strong style={{ color: "var(--ss-text)" }}>1. Pick site or scan bill</strong>
              <p className="mt-0.5" style={{ color: "var(--ss-text-muted)" }}>Choose Jaipur or Ajmer below, or upload a JVVNL/AVVNL bill (never stored).</p>
            </li>
            <li className="rounded-lg border p-2.5" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface)" }}>
              <strong style={{ color: "var(--ss-text)" }}>2. Check Reality gap</strong>
              <p className="mt-0.5" style={{ color: "var(--ss-text-muted)" }}>See how dust, slabs, ToD rates and export caps affect promised savings.</p>
            </li>
            <li className="rounded-lg border p-2.5" style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface)" }}>
              <strong style={{ color: "var(--ss-text)" }}>3. Approve tomorrow&apos;s plan</strong>
              <p className="mt-0.5" style={{ color: "var(--ss-text-muted)" }}>Shift pumps &amp; heaters into solar hours safely below contract demand.</p>
            </li>
          </ol>
        </section>
      )}
      <Card title="Site">
        <Loaded data={sites} action="Loading sites" retry={retrySites}>
          {(list) => (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup" aria-label="Site">
              {list.map((s) => {
                const selected = s.site_id === siteId;
                return (
                  <button
                    key={s.site_id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setSiteId(s.site_id)}
                    className="rounded-xl border px-4 py-3 text-left text-sm transition"
                    style={selected
                      ? { borderColor: "var(--ss-solar-border)", background: "var(--ss-solar-soft)" }
                      : { borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}
                  >
                    <div className="font-semibold" style={{ color: "var(--ss-text)" }}>{s.name}</div>
                    <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-muted)" }}>{s.discom} · {s.category} · {s.city}</div>
                  </button>
                );
              })}
            </div>
          )}
        </Loaded>
      </Card>
      <BillUpload disabled={aiDown} onExtracted={(b) => setFromBill(draftFromBill(b, profile.state === "ready" ? profile.data : null))} />
      {fromBill && (
        <section className="ss-card" style={{ borderColor: "var(--ss-solar-border)" }}>
          <h2 className="ss-card-title">Check the details read from the bill</h2>
          <p className="mb-4 text-sm" style={{ color: "var(--ss-text-muted)" }}>
            Empty fields could not be read. Fill them in, check the rest, then confirm to create the site.
          </p>
          <ProfileForm initial={fromBill} onConfirm={confirmNew} submitLabel="Confirm and create site" />
        </section>
      )}
      <Card title="Profile">
        {saveError && <ErrorBanner kind="error" action="Saving the profile" message={saveError} onRetry={() => setSaveError(null)} />}
        <Loaded data={profile} action="Loading the profile" retry={retryProfile}>
          {(p) => <ProfileForm initial={toDraft(p)} onConfirm={confirm} />}
        </Loaded>
      </Card>
    </div>
  );
}
