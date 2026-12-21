import { api } from "../api/client";
import type { ForecastResult } from "../api/types";
import { useApi } from "../api/useApi";
import { ForecastCurve } from "../components/charts/Charts";
import { AssumptionLabel, Attribution, Card, Loaded, PageHeader, Stat } from "../components/common";
import { inr, kwh, pct } from "../lib/format";
import { useSite } from "../state/SiteContext";

export function Tomorrow() {
  const { siteId } = useSite();
  const [fc, retry] = useApi(() => api.get<ForecastResult>(`/forecast?site_id=${siteId}`), [siteId]);
  return (
    <div className="space-y-5">
      <PageHeader
        title="Tomorrow"
        subtitle="Tomorrow's solar output with today's dust carried forward, and whether cleaning the panels this week pays for itself."
      />
      <Loaded data={fc} action="Loading the forecast" retry={retry}>
        {(f) => {
          const total = f.hourly_kwh.reduce((a, b) => a + b, 0);
          const clean = f.hourly_clean_kwh.reduce((a, b) => a + b, 0);
          const c = f.cleaning;
          const netGain = c.recovered_value_inr - c.cleaning_cost_inr;
          return (
            <>
              {f.notice && (
                <div
                  role="status"
                  className="rounded-xl border px-4 py-2.5 text-sm"
                  style={{
                    background: "var(--ss-battery-soft)",
                    borderColor: "var(--ss-battery-border)",
                    color: "var(--ss-battery)",
                  }}
                >
                  {f.notice}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <Stat
                  label={`Solar on ${f.day}`}
                  tone="solar"
                  value={<span style={{ color: "var(--ss-solar)" }}>{kwh(total)}</span>}
                  note={f.source === "live" ? "live forecast" : "stored data for this date"}
                />
                <Stat
                  label="Dust loss"
                  tone="danger"
                  value={<span style={{ color: "var(--ss-danger)" }}>{pct(1 - total / (clean || 1))}</span>}
                  note={`soiling ratio ${f.soiling_ratio.toFixed(3)}`}
                />
                <Stat label="If panels were clean" tone="battery" value={kwh(clean)} note={`+${kwh(Math.max(0, clean - total))} potential`} />
              </div>

              <section
                className="ss-card"
                style={c.no_cleaning ? undefined : { borderColor: "var(--ss-battery-border)", background: "var(--ss-battery-soft)" }}
              >
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="ss-card-title mb-0">Cleaning advice</h2>
                      <span className={`ss-badge ${c.no_cleaning ? "ss-badge-neutral" : "ss-badge-success"}`}>
                        {c.no_cleaning ? "Hold off" : "Pays for itself"}
                      </span>
                    </div>
                    {c.no_cleaning ? (
                      <p className="text-sm" style={{ color: "var(--ss-text-secondary)" }} data-testid="cleaning-advice">
                        Cleaning does not pay this week. The best day would recover {kwh(c.recovered_kwh)} worth {inr(c.max_value_inr)},
                        less than the {inr(c.cleaning_cost_inr)} cleaning cost<AssumptionLabel />.
                      </p>
                    ) : (
                      <p className="text-sm" style={{ color: "var(--ss-text)" }} data-testid="cleaning-advice">
                        <strong>Clean on {c.recommended_day}.</strong> Over the next 14 days this recovers {kwh(c.recovered_kwh)} worth{" "}
                        {inr(c.recovered_value_inr)}, more than the {inr(c.cleaning_cost_inr)} cleaning cost<AssumptionLabel />.
                      </p>
                    )}
                  </div>
                  {!c.no_cleaning && (
                    <div
                      className="shrink-0 rounded-xl border px-4 py-3 text-center"
                      style={{ background: "var(--ss-surface)", borderColor: "var(--ss-battery-border)" }}
                    >
                      <div className="text-xs font-medium" style={{ color: "var(--ss-text-muted)" }}>Net 14-day gain</div>
                      <div className="ss-tabular text-2xl font-bold" style={{ color: "var(--ss-battery)" }}>
                        +{inr(netGain)}
                      </div>
                    </div>
                  )}
                </div>

                <div className="mt-4 flex flex-wrap gap-2 border-t pt-3 text-xs" style={{ borderColor: "var(--ss-border)", color: "var(--ss-text-muted)" }}>
                  <span className="ss-badge ss-badge-neutral">Morning or late afternoon only</span>
                  <span className="ss-badge ss-badge-neutral">Never on hot glass at midday</span>
                  <span className="ss-badge ss-badge-neutral">Soft water &amp; soft brush</span>
                  <span className="ss-badge ss-badge-neutral">Qualified installer for roof access</span>
                </div>
              </section>

              <Card title="Hourly forecast">
                <ForecastCurve soiled={f.hourly_kwh} clean={f.hourly_clean_kwh} />
              </Card>

              <Attribution sources={f.attribution} />
            </>
          );
        }}
      </Loaded>
    </div>
  );
}
