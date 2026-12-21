import { useCallback, useEffect, useState } from "react";
import type { ApiResult } from "./types";

export type Loadable<T> =
  | { state: "loading" }
  | { state: "ready"; data: T }
  | { state: "failed"; kind: "busy" | "error"; message: string };

/** Run an API call when deps change; expose a retry for the ErrorBanner. */
export function useApi<T>(call: () => Promise<ApiResult<T>>, deps: readonly unknown[]): [Loadable<T>, () => void] {
  const [result, setResult] = useState<Loadable<T>>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((a) => a + 1), []);

  useEffect(() => {
    let cancelled = false;
    setResult({ state: "loading" });
    call().then((r) => {
      if (cancelled) return;
      setResult(r.ok ? { state: "ready", data: r.data } : { state: "failed", kind: r.kind, message: r.message });
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt]);

  return [result, retry];
}
