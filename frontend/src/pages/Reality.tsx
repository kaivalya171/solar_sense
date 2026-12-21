import { api } from "../api/client";
import type { RealityResult, YieldSummary } from "../api/types";
import { useApi } from "../api/useApi";
import { MonthlyYieldChart, Waterfall } from "../components/charts/Charts";
import { AssumptionLabel, Attribution, Card, Loaded, PageHeader, Stat } from "../components/common";
import { inr, kwh, pct } from "../lib/format";
import { useSite } from "../state/SiteContext";

export function Reality() {
  const { siteId } = useSite();
  const [reality, retryReality] = useApi(() => api.get<RealityResult & { attribution: string[] }>(`/reality?site_id=${siteId}`), [siteId]);
  const [yld, retryYield] = useApi(() => api.get<YieldSummary>(`/sim/yield?site_id=${siteId}`), [siteId]);

  return (
    <div className="space-y-5">
      <PageHeader title="Naive vs Reality" subtitle="What a simple solar calculator promises, what this site will actually save under its tariff, and where the difference goes." />
      <Loaded data={reality} action="Loading the savings breakdown" retry={retryReality}>
        {(r) => (
          <>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <Stat label="Calculator promise" value={<>{inr(r.naive_estimate_inr)}<AssumptionLabel /></>} note="per year, kWp × fixed yield × average rate" />
              <Stat label="Real savings" value={inr(r.real_savings_inr)} note="per year, from hour-by-hour bills" />
              <Stat label="Gap" value={inr(r.naive_estimate_inr - r.real_savings_inr)}
                note={`${pct((r.naive_estimate_inr - r.real_savings_inr) / r.naive_estimate_inr)} of the promise`} />
            </div>
            <Card title="Where the promised savings go">
              <Waterfall naive={r.naive_estimate_inr} real={r.real_savings_inr} factors={r.factors} />
              <ul className="mt-4 space-y-2 text-sm">
                {r.factors.map((f) => (
                  <li key={f.key} className="flex gap-3">
                    <span className="w-44 shrink-0 font-medium">{f.label}</span>
                    <span className="w-24 shrink-0 text-right tabular-nums text-amber-700">−{inr(f.amount_inr)}</span>
                    <span className="text-slate-600">{f.explanation}{f.key === "soiling" && <AssumptionLabel />}</span>
                  </li>
                ))}
              </ul>
            </Card>
            <Attribution sources={r.attribution} />
          </>
        )}
      </Loaded>
      <Card title="Monthly solar energy: clean panels vs dust">
        <Loaded data={yld} action="Loading solar yield" retry={retryYield}>
          {(y) => (
            <>
              <p className="mb-2 text-sm text-slate-600">
                Annual: {kwh(y.annual_clean_kwh)} clean, {kwh(y.annual_soiled_kwh)} with dust ({pct(1 - y.annual_soiled_kwh / y.annual_clean_kwh)} lost).
              </p>
              <MonthlyYieldChart monthly={y.monthly} />
            </>
          )}
        </Loaded>
      </Card>
    </div>
  );
}
