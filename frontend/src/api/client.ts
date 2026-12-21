// Typed fetch wrapper. Every call resolves to ApiResult<T>; nothing throws to the UI.
import type { ApiErrorBody, ApiResult, ChatEvent } from "./types";

export const API_BASE: string =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "http://localhost:8000";

async function readError(resp: Response): Promise<{ message: string; fields: Record<string, string> | null }> {
  try {
    const body = (await resp.json()) as ApiErrorBody;
    return { message: body.error.message, fields: body.error.fields };
  } catch {
    return { message: `Request failed with status ${resp.status}`, fields: null };
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<ApiResult<T>> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: init?.body instanceof FormData ? init.headers : { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    return { ok: false, kind: "error", message: "Could not reach the SolarSense service.", fields: null };
  }
  if (resp.status === 429) {
    return { ok: false, kind: "busy", message: "SolarSense is busy right now.", fields: null };
  }
  if (!resp.ok) {
    const err = await readError(resp);
    return { ok: false, kind: "error", status: resp.status, ...err };
  }
  if (resp.status === 204) return { ok: true, data: undefined as T };
  return { ok: true, data: (await resp.json()) as T };
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) => request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: "POST", body: form }),
};

/** Parse a text/event-stream body into ChatEvents. */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (value) buffer += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      const data = raw
        .split("\n")
        .filter((l) => l.startsWith("data:"))
        .map((l) => l.slice(5).trimStart())
        .join("\n");
      if (data) yield JSON.parse(data) as ChatEvent;
    }
    if (done) return;
  }
}

export async function streamChat(
  payload: { session_id: string; site_id: string; page: string; message: string },
  onEvent: (e: ChatEvent) => void,
): Promise<ApiResult<null>> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(payload),
    });
  } catch {
    return { ok: false, kind: "error", message: "Could not reach the SolarSense service.", fields: null };
  }
  if (resp.status === 429) return { ok: false, kind: "busy", message: "SolarSense is busy right now.", fields: null };
  if (!resp.ok || !resp.body) {
    const err = await readError(resp);
    return { ok: false, kind: "error", status: resp.status, ...err };
  }
  for await (const event of readEvents(resp.body)) onEvent(event);
  return { ok: true, data: null };
}
