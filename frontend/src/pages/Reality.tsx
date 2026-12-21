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
      <PageHeader
        title="Naive vs Reality"
        subtitle="What a simple solar calculator promises, what this site will actually save under its tariff, and where the difference goes."
      />
      <Loaded data={reality} action="Loading the savings breakdown" retry={retryReality}>
        {(r) => {
          const gap = r.naive_estimate_inr - r.real_savings_inr;
          const keepPct = r.naive_estimate_inr > 0 ? Math.min(100, Math.max(0, (r.real_savings_inr / r.naive_estimate_inr) * 100)) : 0;
          return (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <Stat
                  label="Calculator promise"
                  tone="solar"
                  value={<>{inr(r.naive_estimate_inr)}<AssumptionLabel /></>}
                  note="per year, kWp × fixed yield × average rate"
                />
                <Stat
                  label="Real savings"
                  tone="battery"
                  value={<span style={{ color: "var(--ss-battery)" }}>{inr(r.real_savings_inr)}</span>}
                  note={`${pct(keepPct / 100)} kept · hour-by-hour bills`}
                />
                <Stat
                  label="Gap"
                  tone="danger"
                  value={inr(gap)}
                  note={
                    <div className="space-y-1.5">
                      <span>{pct(gap / r.naive_estimate_inr)} of the promise</span>
                      <div className="h-1.5 w-full overflow-hidden rounded-full" style={{ background: "var(--ss-surface-muted)" }}>
                        <div className="h-full rounded-full" style={{ width: `${keepPct}%`, background: "var(--ss-battery)" }} />
                      </div>
                    </div>
                  }
                />
              </div>

              <Card title="Where the promised savings go">
                <Waterfall naive={r.naive_estimate_inr} real={r.real_savings_inr} factors={r.factors} />
                <ul className="mt-4 divide-y text-sm" style={{ borderColor: "var(--ss-border)" }}>
                  {r.factors.map((f) => (
                    <li
                      key={f.key}
                      className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-center sm:gap-4"
                      style={{ borderColor: "var(--ss-border)" }}
                    >
                      <span className="shrink-0 font-semibold sm:w-44" style={{ color: "var(--ss-text)" }}>
                        {f.label}
                      </span>
                      <span className="ss-tabular shrink-0 font-semibold sm:w-24 sm:text-right" style={{ color: "var(--ss-danger)" }}>
                        −{inr(f.amount_inr)}
                      </span>
                      <span className="text-xs leading-relaxed sm:text-sm" style={{ color: "var(--ss-text-muted)" }}>
                        {f.explanation}
                        {f.key === "soiling" && <AssumptionLabel />}
                      </span>
                    </li>
                  ))}
                </ul>
              </Card>
              <Attribution sources={r.attribution} />
            </>
          );
        }}
      </Loaded>

      <Card title="Monthly solar energy: clean panels vs dust">
        <Loaded data={yld} action="Loading solar yield" retry={retryYield}>
          {(y) => (
            <>
              <p className="mb-3 text-sm" style={{ color: "var(--ss-text-muted)" }}>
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
