import { api } from "../api/client";
import type { AssumptionsResponse } from "../api/types";
import { useApi } from "../api/useApi";
import { Card, Loaded, PageHeader, VerifiedBadge } from "../components/common";

const show = (v: unknown): string => (typeof v === "object" ? JSON.stringify(v) : String(v));

export function Assumptions() {
  const [data, retry] = useApi(() => api.get<AssumptionsResponse>("/assumptions"), []);
  return (
    <div className="space-y-5">
      <PageHeader title="Assumptions" subtitle="Every input not yet verified against an official source. Values shown with an Assumption label elsewhere come from this list." />
      <Loaded data={data} action="Loading assumptions" retry={retry}>
        {(d) => (
          <>
            <Card title="Assumption register">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-slate-500"><tr><th>Input</th><th>Value</th><th>Status</th><th>Source to check</th></tr></thead>
                <tbody>
                  {d.assumptions.map((a) => (
                    <tr key={a.key} className="border-t border-slate-100 align-top">
                      <td className="py-2 pr-3"><div className="font-medium">{a.key}</div><div className="text-xs text-slate-500">{a.description}</div></td>
                      <td className="py-2 pr-3 font-mono text-xs">{show(a.value)}{a.unit ? ` ${a.unit}` : ""}</td>
                      <td className="py-2 pr-3"><VerifiedBadge verified={a.verified} /></td>
                      <td className="py-2 text-xs text-slate-600">{a.check_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            <Card title="Unverified tariff rules">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-slate-500"><tr><th>Rule</th><th>Value</th><th>Status</th><th>Source to check</th></tr></thead>
                <tbody>
                  {d.unverified_rules.map((r) => (
                    <tr key={r.rule_id} className="border-t border-slate-100 align-top">
                      <td className="py-2 pr-3"><div className="font-medium">{r.rule_id}</div><div className="text-xs text-slate-500">{r.description}</div></td>
                      <td className="py-2 pr-3 font-mono text-xs">{show(r.value)}</td>
                      <td className="py-2 pr-3"><VerifiedBadge verified={false} /></td>
                      <td className="py-2 text-xs text-slate-600">{r.check_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </>
        )}
      </Loaded>
    </div>
  );
}
