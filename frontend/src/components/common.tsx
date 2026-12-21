import type { ReactNode } from "react";
import type { Loadable } from "../api/useApi";
import type { Citation } from "../api/types";
import { ErrorBanner } from "./ErrorBanner";

export function PageHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mb-5">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {subtitle && <p className="mt-1 max-w-3xl text-sm text-slate-600">{subtitle}</p>}
    </div>
  );
}

export function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>
      {title && <h2 className="mb-3 text-base font-semibold text-slate-800">{title}</h2>}
      {children}
    </section>
  );
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold text-slate-900">{value}</div>
      {note && <div className="mt-1 text-xs text-slate-500">{note}</div>}
    </div>
  );
}

/** Renders loading and failure states; calls children with data once ready. */
export function Loaded<T>({ data, action, retry, children }: {
  data: Loadable<T>;
  action: string;
  retry: () => void;
  children: (d: T) => ReactNode;
}) {
  if (data.state === "loading") return <p className="text-sm text-slate-500">Loading…</p>;
  if (data.state === "failed") return <ErrorBanner kind={data.kind} action={action} message={data.message} onRetry={retry} />;
  return <>{children(data.data)}</>;
}

export function AssumptionLabel({ title = "Assumption: value not yet verified against an official source" }: { title?: string }) {
  return (
    <span title={title} className="ml-1 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-800">
      Assumption
    </span>
  );
}

export function VerifiedBadge({ verified }: { verified: boolean }) {
  return verified ? (
    <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-emerald-800">Verified</span>
  ) : (
    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-800">Unverified</span>
  );
}

export function CitationChip({ citation }: { citation: Citation }) {
  const text = `${citation.document} · ${citation.clause}${citation.page ? ` · p. ${citation.page}` : ""}`;
  return (
    <details className="text-xs">
      <summary className="flex cursor-pointer list-none items-center gap-2 text-slate-600 hover:text-slate-900">
        <VerifiedBadge verified={citation.verified} />
        <span className="underline decoration-dotted">{text}</span>
      </summary>
      <blockquote className="mt-1 border-l-2 border-slate-300 pl-2 text-slate-500">“{citation.quote}”</blockquote>
      {citation.url && (
        <a className="text-sky-700 underline" href={citation.url} target="_blank" rel="noreferrer">
          Source
        </a>
      )}
    </details>
  );
}

export function Attribution({ sources }: { sources: string[] }) {
  return (
    <p className="mt-4 text-xs text-slate-500" data-testid="attribution">
      Data: {sources.join(" · ")}
    </p>
  );
}

/** Accessible data table behind each chart (also used by tests, since charts need layout to render). */
export function DataTable({ caption, headers, rows }: { caption: string; headers: string[]; rows: (string | number)[][] }) {
  return (
    <table className="sr-only">
      <caption>{caption}</caption>
      <thead>
        <tr>{headers.map((h) => <th key={h}>{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>
        ))}
      </tbody>
    </table>
  );
}
