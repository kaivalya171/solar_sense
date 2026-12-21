// Mirrors backend profile_defects (backend/app/core/models.py) so the form blocks the same errors.
import type { SiteProfileInput } from "../api/types";

export const DOMESTIC = new Set(["DS"]);

export function profileDefects(p: SiteProfileInput): Record<string, string> {
  const d: Record<string, string> = {};
  const missing = (v: unknown) => v === null || v === undefined || v === "" || (typeof v === "number" && Number.isNaN(v));
  for (const key of ["discom", "category", "sanctioned_kw", "metering_type", "monthly_units"] as const) {
    if (missing(p[key])) d[key] = "required";
  }
  if (!missing(p.discom) && p.discom !== "JVVNL" && p.discom !== "AVVNL") d.discom = "must be JVVNL or AVVNL";
  if (!missing(p.metering_type) && !["net", "gross", "net_billing"].includes(p.metering_type as string))
    d.metering_type = "must be net, gross or net_billing";
  if (!missing(p.sanctioned_kw) && (p.sanctioned_kw as number) <= 0) d.sanctioned_kw = "must be positive";
  const domestic = DOMESTIC.has(p.category ?? "");
  if (missing(p.contract_demand_kva)) {
    if (!missing(p.category) && !domestic) d.contract_demand_kva = "required for non-domestic categories";
  } else if ((p.contract_demand_kva as number) <= 0) d.contract_demand_kva = "must be positive";
  if (p.monthly_units) {
    const units = p.monthly_units.filter((u) => !Number.isNaN(u));
    if (units.length < 12) d.monthly_units = "need 12 monthly values";
    else if (units.some((u) => u < 0)) d.monthly_units = "need 12 non-negative values";
  }
  if (!p.pv) d.pv = "required";
  return d;
}
