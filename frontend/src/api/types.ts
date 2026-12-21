// Response types mirroring the backend Pydantic models (backend/app/core/models.py).

export type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; kind: "busy" | "error"; message: string; fields: Record<string, string> | null; status?: number };

export interface ApiErrorBody {
  error: { code: string; message: string; fields: Record<string, string> | null };
}

export type Discom = "JVVNL" | "AVVNL";
export type MeteringType = "net" | "gross" | "net_billing";

export interface Citation {
  document: string;
  clause: string;
  page: number | null;
  quote: string;
  verified: boolean;
  url: string | null;
}

export interface Job {
  job_id: string;
  name: string;
  kw: number;
  duration_h: number;
  window_start: number;
  window_end: number;
  usual_start: number;
  power_factor: number;
}

export interface Battery {
  usable_kwh: number;
  max_power_kw: number;
  soc_min_kwh: number;
  soc_max_kwh: number;
  eta_charge: number;
  eta_discharge: number;
  pack_cost_inr: number;
  cycle_life: number;
  initial_soc_kwh: number;
}

export interface PVSystem {
  kwp: number;
  tilt_deg: number;
  azimuth_deg: number;
  system_loss_pct: number;
  last_cleaned: string | null;
}

export interface SiteProfile {
  site_id: string;
  name: string;
  data_site_id: string;
  discom: Discom;
  category: string;
  sanctioned_kw: number;
  contract_demand_kva: number;
  metering_type: MeteringType;
  monthly_units: number[];
  recorded_max_demand_kva: number;
  pv: PVSystem;
  battery: Battery | null;
  jobs: Job[];
  base_power_factor: number;
  notification_email: string | null;
  confirmed: boolean;
}

export type SiteProfileInput = Partial<Omit<SiteProfile, "site_id" | "data_site_id" | "confirmed" | "name">>;

export interface SiteSummary {
  site_id: string;
  name: string;
  discom: Discom;
  category: string;
  city: string;
}

export interface Status {
  api: boolean;
  llm_available: boolean;
}

export interface Assumption {
  key: string;
  value: unknown;
  unit: string | null;
  description: string;
  verified: boolean;
  check_source: string;
}

export interface UnverifiedRule {
  rule_id: string;
  category: string;
  kind: string;
  description: string;
  value: unknown;
  check_source: string;
}

export interface AssumptionsResponse {
  assumptions: Assumption[];
  unverified_rules: UnverifiedRule[];
}

export type BillLineKind = "fixed" | "energy" | "tod" | "demand" | "excess_demand" | "export_credit" | "duty" | "other";

export interface BillLine {
  kind: BillLineKind;
  description: string;
  quantity: number;
  unit: string;
  amount_inr: number;
  rule_id: string;
  citation: Citation;
}

export interface Bill {
  month: { year: number; month: number };
  lines: BillLine[];
  total_inr: number;
  billed_units: number;
}

export interface SelectedRule {
  rule_id: string;
  kind: string;
  description: string;
  body: unknown;
  citation: Citation;
}

export interface RuleSelection {
  matched: true;
  category: string;
  category_name: string;
  rules: SelectedRule[];
}

export interface NoMatch {
  matched: false;
  failed_fields: string[];
  message: string;
}

export interface MonthlyYield {
  month: number;
  clean_kwh: number;
  soiled_kwh: number;
}

export interface YieldSummary {
  site_id: string;
  monthly: MonthlyYield[];
  annual_clean_kwh: number;
  annual_soiled_kwh: number;
  attribution: string[];
}

export interface WaterfallFactor {
  key: "losses" | "soiling" | "slab" | "tod" | "export";
  label: string;
  amount_inr: number;
  explanation: string;
}

export interface RealityResult {
  site_id: string;
  naive_estimate_inr: number;
  real_savings_inr: number;
  factors: WaterfallFactor[];
  monthly: { month: number; bill_without_solar_inr: number; bill_with_solar_inr: number }[];
  assumption_keys: string[];
}

export interface ImpactResult {
  site_id: string;
  annual_on_site_solar_kwh: number;
  annual_export_kwh: number;
  annual_import_reduction_mwh: number;
  co2_avoided_t: number;
  emission_factor_t_per_mwh: number;
  shifted_energy_kwh: number | null;
}

export interface CleaningAdvice {
  no_cleaning: boolean;
  recommended_day: string | null;
  recovered_kwh: number;
  recovered_value_inr: number;
  cleaning_cost_inr: number;
  max_value_inr: number;
}

export interface ForecastResult {
  site_id: string;
  day: string;
  source: "live" | "stored";
  notice: string | null;
  hourly_kwh: number[];
  hourly_clean_kwh: number[];
  soiling_ratio: number;
  cleaning: CleaningAdvice;
  attribution: string[];
}

export interface PlanHourly {
  pv_kwh: number[];
  base_kwh: number[];
  jobs_kwh: number[];
  import_kwh: number[];
  export_kwh: number[];
  charge_kwh: number[];
  discharge_kwh: number[];
  soc_kwh: number[];
  curtail_kwh: number[];
  apparent_kva: number[];
}

export interface PlanResult {
  feasible: true;
  site_id: string;
  day: string;
  job_starts: Record<string, number>;
  jobs: Job[];
  hourly: PlanHourly;
  plan_cost_inr: number;
  baseline_cost_inr: number;
  shifted_energy_kwh: number;
  contract_demand_kva: number;
  wear_cost_inr_per_kwh: number | null;
  status: string;
}

export interface Infeasible {
  feasible: false;
  min_contract_demand_kva: number;
  message: string;
}

export type PlanState = "Proposed" | "Approved" | "Rejected" | "Superseded";

export interface Plan {
  plan_id: string;
  site_id: string;
  day: string;
  version: number;
  state: PlanState;
  origin: "planner" | "replan" | "advisor";
  created_at: string;
  reason: string;
  job_starts: Record<string, number>;
  hourly: PlanHourly;
  plan_cost_inr: number;
  baseline_cost_inr: number;
  supersedes: string | null;
}

export interface Alert {
  alert_id: string;
  site_id: string;
  kind: "replan" | "penalty_warning" | "plan_approved";
  message: string;
  hour: number | null;
  projected_kva: number | null;
  plan_id: string | null;
  created_at: string;
}

export interface BillExtraction {
  discom: string | null;
  category: string | null;
  sanctioned_kw: number | null;
  contract_demand_kva: number | null;
  metering_type: string | null;
  monthly_units: number[] | null;
  recorded_max_demand_kva: number | null;
}

export interface PlanCardData {
  kind: "plan";
  plan_id: string;
  site_id: string;
  job_starts: Record<string, number>;
  plan_cost_inr: number;
  baseline_cost_inr: number;
}

export interface WhatIfCardData {
  kind: "what_if";
  description: string;
  delta_annual_cost_inr: number;
  delta_annual_import_kwh: number;
  delta_peak_kva: number;
}

export interface CitationCardData {
  kind: "citation";
  rule_id: string;
  citation: Citation;
}

export interface GuideSourceData {
  kind: "guide";
  title: string;
  source_url: string;
}

export type ChatCard = PlanCardData | WhatIfCardData | CitationCardData | GuideSourceData;

export type ChatEvent =
  | { type: "delta"; text: string }
  | { type: "card"; card: ChatCard }
  | { type: "replace"; text: string }
  | { type: "done"; messageId: string }
  | { type: "error"; message: string };
