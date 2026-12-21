import { useState } from "react";
import { api } from "../api/client";
import type { Bill, NoMatch, RuleSelection } from "../api/types";
import { useApi } from "../api/useApi";
import { Card, CitationChip, Loaded, PageHeader } from "../components/common";
import { RulesExplanation } from "../components/RulesExplanation";
import { inr, MONTHS, num } from "../lib/format";
import { useSite } from "../state/SiteContext";

function ruleValue(kind: string, body: unknown): string {
  if (kind === "energy" && Array.isArray(body)) {
    return body
      .map((s: { from_units: number; to_units: number | null; rate_inr_per_kwh: number }) =>
        `${s.from_units}–${s.to_units ?? "∞"} units: ₹${s.rate_inr_per_kwh}`)
      .join("; ");
  }
  if (kind === "tod" && Array.isArray(body)) {
    return body
      .map((w: { label: string; start_hour: number; end_hour: number; adjustment: number; adjustment_kind: string }) =>
        `${w.label} ${w.start_hour}:00–${w.end_hour}:00: ${w.adjustment > 0 ? "+" : ""}${w.adjustment}${w.adjustment_kind === "percent" ? "%" : " ₹/kWh"}`)
      .join("; ");
  }
  return Object.entries(body as Record<string, unknown>).map(([k, v]) => `${k.replaceAll("_", " ")}: ${String(v)}`).join("; ");
}

export function Tariff({ aiDown = false }: { aiDown?: boolean }) {
  const { siteId } = useSite();
  const [month, setMonth] = useState(5);
  const [rules, retryRules] = useApi(() => api.get<RuleSelection | NoMatch>(`/tariff/rules?site_id=${siteId}`), [siteId]);
  const [bill, retryBill] = useApi(() => api.get<Bill>(`/bill/monthly?site_id=${siteId}&month=${month}`), [siteId, month]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Tariff"
        subtitle="The tariff rules that apply to this site, each with the clause it comes from. Values marked Unverified still need checking against the RERC order."
      />
      <RulesExplanation siteId={siteId} disabled={aiDown} />

      <Card title="Applicable tariff rules">
        <Loaded data={rules} action="Loading tariff rules" retry={retryRules}>
          {(sel) =>
            !sel.matched ? (
              <p className="text-sm" style={{ color: "var(--ss-danger)" }}>{sel.message}</p>
            ) : (
              <div className="ss-table-wrap">
                <table className="ss-table">
                  <caption className="mb-3 text-left text-xs" style={{ color: "var(--ss-text-muted)" }}>
                    Category: <strong style={{ color: "var(--ss-text)" }}>{sel.category_name} ({sel.category})</strong>
                  </caption>
                  <thead><tr><th>Rule</th><th>Value</th><th>Source</th></tr></thead>
                  <tbody>
                    {sel.rules.map((r) => (
                      <tr key={r.rule_id}>
                        <td>
                          <div className="font-medium" style={{ color: "var(--ss-text)" }}>{r.description}</div>
                          <div className="mt-0.5 font-mono text-xs" style={{ color: "var(--ss-text-muted)" }}>{r.rule_id}</div>
                        </td>
                        <td className="ss-tabular">{ruleValue(r.kind, r.body)}</td>
                        <td><CitationChip citation={r.citation} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          }
        </Loaded>
      </Card>

      <Card title="Monthly bill with solar">
        <label className="mb-4 inline-flex items-center gap-2 text-sm" style={{ color: "var(--ss-text-secondary)" }}>
          <span>Month</span>
          <select aria-label="Bill month" className="ss-input w-auto" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
            {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m} 2024</option>)}
          </select>
        </label>
        <Loaded data={bill} action="Computing the bill" retry={retryBill}>
          {(b) => (
            <div className="ss-table-wrap">
              <table className="ss-table">
                <thead><tr><th>Line</th><th style={{ textAlign: "right" }}>Quantity</th><th style={{ textAlign: "right" }}>Amount</th><th>Source</th></tr></thead>
                <tbody>
                  {b.lines.map((l, i) => (
                    <tr key={`${l.rule_id}-${i}`}>
                      <td style={{ color: "var(--ss-text)" }}>{l.description}</td>
                      <td className="ss-tabular" style={{ textAlign: "right", whiteSpace: "nowrap" }}>{num(l.quantity)} {l.unit}</td>
                      <td className="ss-tabular font-medium" style={{ textAlign: "right", whiteSpace: "nowrap", color: "var(--ss-text)" }}>{inr(l.amount_inr)}</td>
                      <td><CitationChip citation={l.citation} /></td>
                    </tr>
                  ))}
                  <tr style={{ borderTop: "2px solid var(--ss-border-strong)" }}>
                    <td className="font-bold" style={{ color: "var(--ss-text)" }}>Total</td>
                    <td />
                    <td className="ss-tabular font-bold" style={{ textAlign: "right", color: "var(--ss-solar)" }}>{inr(b.total_inr)}</td>
                    <td />
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </Loaded>
      </Card>
    </div>
  );
}
