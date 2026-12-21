interface ErrorBannerProps {
  kind: "busy" | "error";
  action: string; // what failed, e.g. "Loading the plan"
  message: string;
  onRetry: () => void;
}

export function ErrorBanner({ kind, action, message, onRetry }: ErrorBannerProps) {
  const busy = kind === "busy";
  return (
    <div
      role="alert"
      className={`my-3 flex items-center justify-between gap-4 rounded-md border px-4 py-3 text-sm ${
        busy ? "border-amber-300 bg-amber-50 text-amber-900" : "border-red-300 bg-red-50 text-red-900"
      }`}
    >
      <span>
        <strong>{busy ? "SolarSense is busy." : `${action} failed.`}</strong>{" "}
        {busy ? "Too many requests at once. Please try again in a moment." : message}
      </span>
      <button
        type="button"
        onClick={onRetry}
        className="rounded bg-white px-3 py-1 font-medium shadow-sm ring-1 ring-inset ring-slate-300 hover:bg-slate-50"
      >
        Retry
      </button>
    </div>
  );
}
