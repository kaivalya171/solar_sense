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
      <PageHeader title="Impact" subtitle="Energy and climate effect of this site's solar and plan (SDG 7 affordable clean energy, SDG 13 climate action)." />
      <Loaded data={impact} action="Loading impact" retry={retry}>
        {(i) => (
          <>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
              <Stat label="Solar used on site" value={kwh(i.annual_on_site_solar_kwh)} note="per year" />
              <Stat label="Solar exported" value={kwh(i.annual_export_kwh)} note="per year" />
              <Stat label="CO₂ avoided" value={<>{num(i.co2_avoided_t)} t<AssumptionLabel /></>} note="per year" />
              <Stat label="Real savings" value={reality.state === "ready" ? inr(reality.data.real_savings_inr) : "…"} note="per year" />
            </div>
            <Card title="Tomorrow's plan">
              <p className="text-sm text-slate-700">
                {i.shifted_energy_kwh === null
                  ? "No feasible plan for tomorrow."
                  : <>The plan moves <strong>{kwh(i.shifted_energy_kwh)}</strong> of pumping, heating and laundry into solar hours compared with the usual schedule.</>}
              </p>
            </Card>
            <Card title="How CO₂ is calculated">
              <p className="text-sm text-slate-600">
                Reduction in net grid import ({num(i.annual_import_reduction_mwh, 2)} MWh) × grid emission factor
                {" "}{i.emission_factor_t_per_mwh} tCO₂/MWh<AssumptionLabel />.
              </p>
            </Card>
          </>
        )}
      </Loaded>
    </div>
  );
}
