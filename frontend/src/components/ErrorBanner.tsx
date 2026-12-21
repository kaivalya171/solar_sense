interface ErrorBannerProps {
  kind: "busy" | "error";
  action: string;
  message: string;
  onRetry: () => void;
}

export function ErrorBanner({ kind, action, message, onRetry }: ErrorBannerProps) {
  const busy = kind === "busy";
  return (
    <div
      role="alert"
      className="my-3 flex flex-wrap items-center justify-between gap-4 rounded-xl border px-4 py-3 text-sm"
      style={{
        background: busy ? "var(--ss-warning-soft)" : "var(--ss-danger-soft)",
        borderColor: busy ? "var(--ss-warning-border)" : "var(--ss-danger-border)",
        color: busy ? "var(--ss-warning)" : "var(--ss-danger)",
      }}
    >
      <span>
        <strong>{busy ? "SolarSense is busy." : `${action} failed.`}</strong>{" "}
        {busy ? "Too many requests at once. Please try again in a moment." : message}
      </span>
      <button type="button" onClick={onRetry} className="ss-btn-ghost">
        Retry
      </button>
    </div>
  );
}
