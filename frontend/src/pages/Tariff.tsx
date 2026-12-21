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
      <PageHeader title="Tariff" subtitle="The tariff rules that apply to this site, each with the clause it comes from. Values marked Unverified still need checking against the RERC order." />
      <RulesExplanation siteId={siteId} disabled={aiDown} />
      <Card title="Applicable tariff rules">
        <Loaded data={rules} action="Loading tariff rules" retry={retryRules}>
          {(sel) =>
            !sel.matched ? (
              <p className="text-sm text-red-700">{sel.message}</p>
            ) : (
              <table className="w-full text-sm">
                <caption className="mb-2 text-left text-slate-600">Category: {sel.category_name} ({sel.category})</caption>
                <thead className="text-left text-xs text-slate-500"><tr><th>Rule</th><th>Value</th><th>Source</th></tr></thead>
                <tbody>
                  {sel.rules.map((r) => (
                    <tr key={r.rule_id} className="border-t border-slate-100 align-top">
                      <td className="py-2 pr-3"><div className="font-medium">{r.description}</div><div className="text-xs text-slate-400">{r.rule_id}</div></td>
                      <td className="py-2 pr-3 text-slate-700">{ruleValue(r.kind, r.body)}</td>
                      <td className="py-2"><CitationChip citation={r.citation} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
          }
        </Loaded>
      </Card>
      <Card title="Monthly bill with solar">
        <label className="mb-3 block text-sm">
          Month{" "}
          <select aria-label="Bill month" className="rounded border border-slate-300 px-2 py-1" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
            {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m} 2024</option>)}
          </select>
        </label>
        <Loaded data={bill} action="Computing the bill" retry={retryBill}>
          {(b) => (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-slate-500"><tr><th>Line</th><th className="text-right">Quantity</th><th className="text-right">Amount</th><th>Source</th></tr></thead>
              <tbody>
                {b.lines.map((l, i) => (
                  <tr key={`${l.rule_id}-${i}`} className="border-t border-slate-100 align-top">
                    <td className="py-2 pr-3">{l.description}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{num(l.quantity)} {l.unit}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{inr(l.amount_inr)}</td>
                    <td className="py-2"><CitationChip citation={l.citation} /></td>
                  </tr>
                ))}
                <tr className="border-t-2 border-slate-300 font-semibold"><td className="py-2">Total</td><td /><td className="py-2 text-right tabular-nums">{inr(b.total_inr)}</td><td /></tr>
              </tbody>
            </table>
          )}
        </Loaded>
      </Card>
    </div>
  );
}
