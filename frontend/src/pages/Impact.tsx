import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { ImpactResult, RealityResult } from "../api/types";
import { useApi } from "../api/useApi";
import { AssumptionLabel, Card, Loaded, PageHeader, Stat } from "../components/common";
import { inr, kwh, num } from "../lib/format";
import { useSite } from "../state/SiteContext";

export function Impact() {
  const { siteId } = useSite();
  const [impact, retry] = useApi(() => api.get<ImpactResult>(`/impact?site_id=${siteId}`), [siteId]);
  const [reality] = useApi(() => api.get<RealityResult>(`/reality?site_id=${siteId}`), [siteId]);
  return (
    <div className="space-y-5">
      <PageHeader
        title="Impact"
        subtitle="Energy and climate effect of this site's solar and plan (SDG 7 affordable clean energy, SDG 13 climate action)."
      />
      <Loaded data={impact} action="Loading impact" retry={retry}>
        {(i) => {
          const totalSolar = i.annual_on_site_solar_kwh + i.annual_export_kwh;
          const onSitePct = totalSolar > 0 ? (i.annual_on_site_solar_kwh / totalSolar) * 100 : 0;
          return (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Solar used on site" tone="battery" value={<span style={{ color: "var(--ss-battery)" }}>{kwh(i.annual_on_site_solar_kwh)}</span>} note="per year" />
                <Stat label="Solar exported" tone="solar" value={<span style={{ color: "var(--ss-solar)" }}>{kwh(i.annual_export_kwh)}</span>} note="per year" />
                <Stat label="CO₂ avoided" tone="battery" value={<>{num(i.co2_avoided_t)} t<AssumptionLabel /></>} note="per year" />
                <Stat label="Real savings" tone="danger" value={reality.state === "ready" ? inr(reality.data.real_savings_inr) : "…"} note="per year" />
              </div>

              <Card title="Solar fate: used on site vs exported">
                <div className="flex h-4 w-full overflow-hidden rounded-full" style={{ background: "var(--ss-surface-muted)" }}>
                  <div style={{ width: `${onSitePct}%`, background: "var(--ss-battery)" }} />
                  <div style={{ width: `${100 - onSitePct}%`, background: "var(--ss-solar)" }} />
                </div>
                <div className="mt-3 flex flex-wrap justify-between gap-2 text-xs" style={{ color: "var(--ss-text-secondary)" }}>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: "var(--ss-battery)" }} />
                    On site: <strong>{num(onSitePct, 1)}%</strong> ({kwh(i.annual_on_site_solar_kwh)})
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: "var(--ss-solar)" }} />
                    Exported: <strong>{num(100 - onSitePct, 1)}%</strong> ({kwh(i.annual_export_kwh)})
                  </span>
                </div>
              </Card>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <Card title="Tomorrow's plan">
                  <p className="text-sm" style={{ color: "var(--ss-text-secondary)" }}>
                    {i.shifted_energy_kwh === null
                      ? "No feasible plan for tomorrow."
                      : <>The plan moves <strong style={{ color: "var(--ss-solar)" }}>{kwh(i.shifted_energy_kwh)}</strong> of pumping, heating and laundry into solar hours compared with the usual schedule.</>}
                  </p>
                  <Link to="/plan" className="mt-3 inline-block text-xs font-semibold underline" style={{ color: "var(--ss-accent)" }}>
                    Inspect tomorrow&apos;s schedule →
                  </Link>
                </Card>
                <Card title="How CO₂ is calculated">
                  <p className="text-sm" style={{ color: "var(--ss-text-secondary)" }}>
                    Reduction in net grid import ({num(i.annual_import_reduction_mwh, 2)} MWh) × grid emission factor{" "}
                    {i.emission_factor_t_per_mwh} tCO₂/MWh<AssumptionLabel />.
                  </p>
                  <Link to="/assumptions" className="mt-3 inline-block text-xs font-semibold underline" style={{ color: "var(--ss-battery)" }}>
                    Check emission factor source →
                  </Link>
                </Card>
              </div>
            </>
          );
        }}
      </Loaded>
    </div>
  );
}
