import { useState } from "react";
import { api } from "../api/client";
import type { AssumptionsResponse } from "../api/types";
import { useApi } from "../api/useApi";
import { Card, Loaded, PageHeader, VerifiedBadge } from "../components/common";

const show = (v: unknown): string => (typeof v === "object" ? JSON.stringify(v) : String(v));

export function Assumptions() {
  const [data, retry] = useApi(() => api.get<AssumptionsResponse>("/assumptions"), []);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<"all" | "inputs" | "rules">("all");
  const q = query.trim().toLowerCase();

  return (
    <div className="space-y-5">
      <PageHeader
        title="Assumptions"
        subtitle="Every input not yet verified against an official source. Values shown with an Assumption label elsewhere come from this list."
      />
      <Loaded data={data} action="Loading assumptions" retry={retry}>
        {(d) => {
          const inputs = d.assumptions.filter(
            (a) => !q || a.key.toLowerCase().includes(q) || a.description.toLowerCase().includes(q) || a.check_source.toLowerCase().includes(q),
          );
          const rules = d.unverified_rules.filter(
            (r) => !q || r.rule_id.toLowerCase().includes(q) || r.description.toLowerCase().includes(q) || r.check_source.toLowerCase().includes(q),
          );
          return (
            <>
              <div className="ss-card flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div
                  className="inline-flex shrink-0 flex-nowrap items-center gap-1 rounded-lg border p-1"
                  style={{ borderColor: "var(--ss-border)", background: "var(--ss-surface-muted)" }}
                >
                  {([
                    ["all", `All (${d.assumptions.length + d.unverified_rules.length})`],
                    ["inputs", `Inputs (${d.assumptions.length})`],
                    ["rules", `Tariff rules (${d.unverified_rules.length})`],
                  ] as const).map(([k, lbl]) => (
                    <button
                      key={k}
                      type="button"
                      onClick={() => setFilter(k)}
                      className="whitespace-nowrap rounded-md px-3 py-1 text-xs transition"
                      style={filter === k
                        ? { background: "var(--ss-sidebar-active)", color: "var(--ss-accent-ink)", fontWeight: 600 }
                        : { color: "var(--ss-text-muted)", background: "transparent", fontWeight: 500 }}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
                <input
                  type="search"
                  aria-label="Filter assumptions"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Filter keys, rules or sources…"
                  className="ss-input sm:w-64"
                />
              </div>

              {(filter === "all" || filter === "inputs") && (
                <Card title="Assumption register">
                  {inputs.length === 0 ? (
                    <div className="ss-empty">No matching assumption inputs.</div>
                  ) : (
                    <div className="ss-table-wrap">
                      <table className="ss-table">
                        <thead><tr><th>Input</th><th>Value</th><th>Status</th><th>Source to check</th></tr></thead>
                        <tbody>
                          {inputs.map((a) => (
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
                  )}
                </Card>
              )}

              {(filter === "all" || filter === "rules") && (
                <Card title="Unverified tariff rules">
                  {rules.length === 0 ? (
                    <div className="ss-empty">No matching tariff rules.</div>
                  ) : (
                    <div className="ss-table-wrap">
                      <table className="ss-table">
                        <thead><tr><th>Rule</th><th>Value</th><th>Status</th><th>Source to check</th></tr></thead>
                        <tbody>
                          {rules.map((r) => (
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
                  )}
                </Card>
              )}
            </>
          );
        }}
      </Loaded>
    </div>
  );
}
