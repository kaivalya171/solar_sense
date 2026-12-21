import { api } from "../api/client";
import type { AssumptionsResponse } from "../api/types";
import { useApi } from "../api/useApi";
import { Card, Loaded, PageHeader, VerifiedBadge } from "../components/common";

const show = (v: unknown): string => (typeof v === "object" ? JSON.stringify(v) : String(v));

export function Assumptions() {
  const [data, retry] = useApi(() => api.get<AssumptionsResponse>("/assumptions"), []);
  return (
    <div className="space-y-5">
      <PageHeader
        title="Assumptions"
        subtitle="Every input not yet verified against an official source. Values shown with an Assumption label elsewhere come from this list."
      />
      <Loaded data={data} action="Loading assumptions" retry={retry}>
        {(d) => (
          <>
            <Card title="Assumption register">
              <div className="ss-table-wrap">
                <table className="ss-table">
                  <thead><tr><th>Input</th><th>Value</th><th>Status</th><th>Source to check</th></tr></thead>
                  <tbody>
                    {d.assumptions.map((a) => (
                      <tr key={a.key}>
                        <td>
                          <div className="font-mono text-xs font-semibold" style={{ color: "var(--ss-text)" }}>{a.key}</div>
                          <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-muted)" }}>{a.description}</div>
                        </td>
                        <td className="font-mono text-xs" style={{ color: "var(--ss-text-secondary)" }}>
                          {show(a.value)}{a.unit ? ` ${a.unit}` : ""}
                        </td>
                        <td><VerifiedBadge verified={a.verified} /></td>
                        <td className="text-xs" style={{ color: "var(--ss-text-muted)" }}>{a.check_source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
            <Card title="Unverified tariff rules">
              <div className="ss-table-wrap">
                <table className="ss-table">
                  <thead><tr><th>Rule</th><th>Value</th><th>Status</th><th>Source to check</th></tr></thead>
                  <tbody>
                    {d.unverified_rules.map((r) => (
                      <tr key={r.rule_id}>
                        <td>
                          <div className="font-mono text-xs font-semibold" style={{ color: "var(--ss-text)" }}>{r.rule_id}</div>
                          <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-muted)" }}>{r.description}</div>
                        </td>
                        <td className="font-mono text-xs" style={{ color: "var(--ss-text-secondary)" }}>{show(r.value)}</td>
                        <td><VerifiedBadge verified={false} /></td>
                        <td className="text-xs" style={{ color: "var(--ss-text-muted)" }}>{r.check_source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </>
        )}
      </Loaded>
    </div>
  );
}
