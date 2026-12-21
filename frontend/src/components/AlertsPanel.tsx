import type { Alert } from "../api/types";

const STYLE: Record<Alert["kind"], string> = {
  penalty_warning: "border-red-300 bg-red-50 text-red-900",
  replan: "border-amber-300 bg-amber-50 text-amber-900",
  plan_approved: "border-emerald-300 bg-emerald-50 text-emerald-900",
};
const LABEL: Record<Alert["kind"], string> = {
  penalty_warning: "Penalty warning",
  replan: "Replan proposed",
  plan_approved: "Plan approved",
};

export function AlertsPanel({ alerts }: { alerts: Alert[] }) {
  if (!alerts.length) return <p className="text-sm text-slate-500">No alerts yet.</p>;
  return (
    <ul className="space-y-2" aria-label="Alerts">
      {alerts.map((a) => (
        <li key={a.alert_id} className={`rounded-md border px-3 py-2 text-sm ${STYLE[a.kind]}`}>
          <div className="text-xs font-semibold uppercase tracking-wide">{LABEL[a.kind]}</div>
          <div className="whitespace-pre-line">{a.message}</div>
        </li>
      ))}
    </ul>
  );
}
