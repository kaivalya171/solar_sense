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
          const maxFactor = Math.max(...r.factors.map((f) => f.amount_inr), 1);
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
                  value={<span style={{ color: "var(--ss-danger)" }}>{inr(gap)}</span>}
                  note={
                    <div className="space-y-1.5">
                      <span>{pct(gap / r.naive_estimate_inr)} of the promise</span>
                      <div className="h-2 w-full overflow-hidden rounded-full" style={{ background: "var(--ss-surface-muted)" }}>
                        <div className="h-full rounded-full" style={{ width: `${keepPct}%`, background: "var(--ss-battery)" }} />
                      </div>
                    </div>
                  }
                />
              </div>

              <Card title="Where the promised savings go">
                <Waterfall naive={r.naive_estimate_inr} real={r.real_savings_inr} factors={r.factors} />
                <ul className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2">
                  {r.factors.map((f) => {
                    const barW = Math.max(6, (f.amount_inr / maxFactor) * 100);
                    return (
                      <li
                        key={f.key}
                        className="rounded-xl border p-3.5"
                        style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}
                      >
                        <div className="flex items-baseline justify-between gap-2">
                          <span className="text-sm font-semibold" style={{ color: "var(--ss-text)" }}>
                            {f.label}
                          </span>
                          <span className="ss-tabular text-sm font-bold" style={{ color: "var(--ss-danger)" }}>
                            −{inr(f.amount_inr)}
                          </span>
                        </div>
                        <div className="my-2 h-1.5 w-full overflow-hidden rounded-full" style={{ background: "var(--ss-surface)" }}>
                          <div className="h-full rounded-full" style={{ width: `${barW}%`, background: "var(--ss-solar)" }} />
                        </div>
                        <p className="text-xs leading-relaxed" style={{ color: "var(--ss-text-muted)" }}>
                          {f.explanation}
                          {f.key === "soiling" && <AssumptionLabel />}
                        </p>
                      </li>
                    );
                  })}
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
                Annual: <strong>{kwh(y.annual_clean_kwh)}</strong> clean, <strong>{kwh(y.annual_soiled_kwh)}</strong> with dust ({pct(1 - y.annual_soiled_kwh / y.annual_clean_kwh)} lost).
              </p>
              <MonthlyYieldChart monthly={y.monthly} />
            </>
          )}
        </Loaded>
      </Card>
    </div>
  );
}
