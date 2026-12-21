import { useState } from "react";
import { api } from "../api/client";
import type { BillExtraction } from "../api/types";
import { Card } from "./common";

const ACCEPT = "application/pdf,image/png,image/jpeg";
const MAX = 5 * 1024 * 1024;

export function BillUpload({ disabled, onExtracted }: { disabled: boolean; onExtracted: (b: BillExtraction) => void }) {
  const [state, setState] = useState<{ kind: "idle" | "reading" | "done" | "error"; message?: string }>({ kind: "idle" });

  async function upload(file: File) {
    if (file.size > MAX) return setState({ kind: "error", message: "The bill file is larger than 5 MB." });
    if (!ACCEPT.split(",").includes(file.type)) return setState({ kind: "error", message: "Upload a PDF, PNG or JPEG bill." });
    setState({ kind: "reading" });
    const form = new FormData();
    form.append("file", file);
    const r = await api.upload<BillExtraction>("/bill/extract", form);
    if (!r.ok) return setState({ kind: "error", message: r.message });
    setState({ kind: "done" });
    onExtracted(r.data);
  }

  return (
    <Card title="Upload a bill">
      {disabled ? (
        <p className="text-sm" style={{ color: "var(--ss-warning)" }} role="status">
          Bill reading is unavailable because the AI service is down. Enter the profile by hand below.
        </p>
      ) : (
        <div
          className="rounded-xl border border-dashed p-4 text-sm sm:p-5"
          style={{ borderColor: "var(--ss-border-strong)", background: "var(--ss-surface-muted)" }}
        >
          <input
            aria-label="Bill file"
            type="file"
            accept={ACCEPT}
            disabled={state.kind === "reading"}
            className="block w-full text-xs file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:px-3 file:py-2 file:text-xs file:font-semibold"
            style={{ color: "var(--ss-text-secondary)" }}
            onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); }}
          />
          <p className="mt-2 text-xs" style={{ color: "var(--ss-text-muted)" }}>
            JVVNL or AVVNL bill, PDF or image, up to 5 MB. The file is read once and not stored. Try the sample bills in data/bills.
          </p>
          {state.kind === "reading" && <p className="mt-2 text-xs" style={{ color: "var(--ss-text-secondary)" }}>Reading the bill…</p>}
          {state.kind === "done" && <p className="mt-2 text-xs font-medium" style={{ color: "var(--ss-battery)" }}>Fields filled in below. Check them, fix anything wrong, then confirm.</p>}
          {state.kind === "error" && <p className="mt-2 text-xs font-medium" style={{ color: "var(--ss-danger)" }} role="alert">{state.message}</p>}
        </div>
      )}
    </Card>
  );
}
