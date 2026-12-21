import type { Alert } from "../api/types";

const LABEL: Record<Alert["kind"], string> = {
  penalty_warning: "Penalty warning",
  replan: "Replan proposed",
  plan_approved: "Plan approved",
};

const ICON: Record<Alert["kind"], string> = {
  penalty_warning: "▲",
  replan: "↻",
  plan_approved: "✓",
};

const TONE: Record<Alert["kind"], { bg: string; border: string; fg: string }> = {
  penalty_warning: { bg: "var(--ss-danger-soft)", border: "var(--ss-danger-border)", fg: "var(--ss-danger)" },
  replan: { bg: "var(--ss-warning-soft)", border: "var(--ss-warning-border)", fg: "var(--ss-warning)" },
  plan_approved: { bg: "var(--ss-battery-soft)", border: "var(--ss-battery-border)", fg: "var(--ss-battery)" },
};

export function AlertsPanel({ alerts }: { alerts: Alert[] }) {
  if (!alerts.length) {
    return (
      <div className="ss-empty">
        <p className="font-medium" style={{ color: "var(--ss-text-secondary)" }}>No alerts yet.</p>
        <p className="mt-1">Try <strong>Inject cloud</strong> above to see a live penalty warning and replan flow.</p>
      </div>
    );
  }
  return (
    <ul className="space-y-2.5" aria-label="Alerts">
      {alerts.map((a) => {
        const tone = TONE[a.kind];
        return (
          <li
            key={a.alert_id}
            className="rounded-xl border px-3.5 py-2.5 text-sm"
            style={{ background: tone.bg, borderColor: tone.border, color: "var(--ss-text)" }}
          >
            <div className="mb-0.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide" style={{ color: tone.fg }}>
              <span aria-hidden="true">{ICON[a.kind]}</span>
              <span>{LABEL[a.kind]}</span>
            </div>
            <div className="whitespace-pre-line text-xs leading-relaxed" style={{ color: "var(--ss-text-secondary)" }}>
              {a.message}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
