import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { Citation } from "../api/types";
import type { Loadable } from "../api/useApi";
import { ErrorBanner } from "./ErrorBanner";

export function PageHeader({ title, subtitle, backToHome = true }: { title: string; subtitle?: string; backToHome?: boolean }) {
  return (
    <div className="mb-5">
      {backToHome && (
        <Link
          to="/"
          className="mb-2 inline-flex items-center gap-1 text-xs font-medium transition hover:underline"
          style={{ color: "var(--ss-text-muted)" }}
        >
          <span aria-hidden="true">←</span> Home overview
        </Link>
      )}
      <h1 className="ss-page-title">{title}</h1>
      {subtitle && <p className="ss-page-subtitle">{subtitle}</p>}
    </div>
  );
}

export function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`ss-card ${className}`}>
      {title && <h2 className="ss-card-title">{title}</h2>}
      {children}
    </section>
  );
}

export type StatTone = "solar" | "battery" | "load" | "danger" | "neutral";

export function Stat({ label, value, note, tone = "neutral" }: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  tone?: StatTone;
}) {
  const toneClass = tone === "neutral" ? "" : `ss-stat-${tone}`;
  return (
    <div className={`ss-stat ${toneClass}`}>
      <div className="ss-stat-label">{label}</div>
      <div className="ss-stat-value">{value}</div>
      {note && <div className="ss-stat-note">{note}</div>}
    </div>
  );
}

export function LoadingCard() {
  return (
    <div className="ss-card space-y-3" aria-busy="true" aria-live="polite">
      <div className="ss-skeleton h-4 w-36" />
      <div className="ss-skeleton h-20 w-full" />
      <span className="sr-only">Loading…</span>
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
  if (data.state === "loading") {
    return (
      <div className="ss-card space-y-3" aria-busy="true">
        <div className="ss-skeleton h-4 w-32" />
        <div className="ss-skeleton h-16 w-full" />
        <p className="text-xs" style={{ color: "var(--ss-text-muted)" }}>Loading…</p>
      </div>
    );
  }
  if (data.state === "failed") return <ErrorBanner kind={data.kind} action={action} message={data.message} onRetry={retry} />;
  return <>{children(data.data)}</>;
}

export function AssumptionLabel({ title = "Assumption: value not yet verified against an official source" }: { title?: string }) {
  return (
    <span title={title} className="ss-badge ss-badge-warning ml-1.5 align-middle">
      Assumption
    </span>
  );
}

export function VerifiedBadge({ verified }: { verified: boolean }) {
  return verified ? (
    <span className="ss-badge ss-badge-success">Verified</span>
  ) : (
    <span className="ss-badge ss-badge-warning">Unverified</span>
  );
}

export function CitationChip({ citation }: { citation: Citation }) {
  const text = `${citation.document} · ${citation.clause}${citation.page ? ` · p. ${citation.page}` : ""}`;
  return (
    <details className="text-xs">
      <summary className="flex cursor-pointer list-none flex-wrap items-center gap-2" style={{ color: "var(--ss-text-muted)" }}>
        <VerifiedBadge verified={citation.verified} />
        <span className="underline decoration-dotted">{text}</span>
      </summary>
      <blockquote className="mt-1.5 border-l-2 pl-2" style={{ borderColor: "var(--ss-border-strong)", color: "var(--ss-text-muted)" }}>
        “{citation.quote}”
      </blockquote>
      {citation.url && (
        <a className="mt-1 inline-block underline" style={{ color: "var(--ss-load)" }} href={citation.url} target="_blank" rel="noreferrer">
          Source
        </a>
      )}
    </details>
  );
}

export function Attribution({ sources }: { sources: string[] }) {
  return (
    <p className="mt-4 text-xs" style={{ color: "var(--ss-text-muted)" }} data-testid="attribution">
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
