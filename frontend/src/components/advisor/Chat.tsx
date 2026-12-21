import { useEffect, useMemo, useRef, useState } from "react";
import { api, streamChat } from "../../api/client";
import type { ChatCard, PlanCardData, WhatIfCardData } from "../../api/types";
import { hour, inr, kwh, num } from "../../lib/format";
import { useSite } from "../../state/SiteContext";
import { CitationChip } from "../common";

export const SUGGESTIONS: Record<string, string[]> = {
  onboard: ["What does contract demand mean for my bill?", "Which metering type suits a school?"],
  tariff: ["Why is my bill high in May?", "How do the slabs affect my solar savings?"],
  reality: ["Why are my real savings lower than the calculator's?", "What if I add 5 kWp of panels?"],
  tomorrow: ["Should I clean the panels this week?", "How should I clean my panels safely?"],
  plan: ["Should I run the borewell pump at 1 pm or 7 pm?", "What if I add a 5 kWh battery?"],
  impact: ["How much CO₂ do I save by shifting the water heater?", "How can I use more of my own solar?"],
  assumptions: ["Which inputs are still assumptions?", "How is the cleaning cost used?"],
  advisor: [
    "Should I run the borewell pump at 1 pm or 7 pm?",
    "Why is my bill high in May?",
    "What if I add a 5 kWh battery?",
    "How should I clean my panels safely?",
  ],
};

interface Message {
  id: string;
  role: "user" | "assistant";
  text: string;
  cards: ChatCard[];
  messageId?: string;
  rating?: "up" | "down";
  error?: string;
}

const newId = () => Math.random().toString(36).slice(2, 10);

function sessionIdFor(siteId: string): string {
  const key = `solarsense-session-${siteId}`;
  try {
    const existing = window.sessionStorage.getItem(key);
    if (existing) return existing;
    const created = `${siteId.replace(/[^A-Za-z0-9_-]/g, "")}-${newId()}`;
    window.sessionStorage.setItem(key, created);
    return created;
  } catch {
    return `${siteId}-${newId()}`;
  }
}

function PlanCard({ card }: { card: PlanCardData }) {
  const [state, setState] = useState<"Proposed" | "Approved" | "Rejected" | "error">("Proposed");
  const decide = async (action: "approve" | "reject") => {
    const r = await api.post(`/plans/${encodeURIComponent(card.plan_id)}/${action}`);
    setState(r.ok ? (action === "approve" ? "Approved" : "Rejected") : "error");
  };
  return (
    <div
      className="rounded-xl border p-3 text-sm"
      style={{ background: "var(--ss-solar-soft)", borderColor: "var(--ss-solar-border)" }}
      data-testid="plan-card"
    >
      <div className="font-semibold" style={{ color: "var(--ss-text)" }}>Proposed plan</div>
      <div className="mt-0.5 text-xs" style={{ color: "var(--ss-text-secondary)" }}>
        {Object.entries(card.job_starts).map(([j, s]) => `${j.replaceAll("_", " ")} ${hour(s)}`).join(" · ")}
      </div>
      <div className="ss-tabular text-xs" style={{ color: "var(--ss-text-secondary)" }}>
        {inr(card.plan_cost_inr)} vs {inr(card.baseline_cost_inr)} usual
      </div>
      {state === "Proposed" ? (
        <div className="mt-2 flex gap-2">
          <button type="button" className="ss-btn-success" onClick={() => decide("approve")}>Approve</button>
          <button type="button" className="ss-btn-ghost" onClick={() => decide("reject")}>Reject</button>
        </div>
      ) : (
        <div className="mt-2 text-xs font-semibold" style={{ color: state === "Approved" ? "var(--ss-battery)" : "var(--ss-text-muted)" }} role="status">
          {state === "error" ? "Could not update the plan." : `Plan ${state.toLowerCase()}.`}
        </div>
      )}
    </div>
  );
}

function WhatIfCard({ card }: { card: WhatIfCardData }) {
  const sign = (v: number) => (v > 0 ? "+" : "");
  return (
    <div
      className="rounded-xl border p-3 text-sm"
      style={{ background: "var(--ss-load-soft)", borderColor: "var(--ss-load-border)" }}
      data-testid="what-if-card"
    >
      <div className="font-semibold" style={{ color: "var(--ss-text)" }}>What if: {card.description}</div>
      <ul className="mt-1 space-y-0.5 text-xs" style={{ color: "var(--ss-text-secondary)" }}>
        <li>Annual cost: {sign(card.delta_annual_cost_inr)}{inr(card.delta_annual_cost_inr)}</li>
        <li>Annual grid import: {sign(card.delta_annual_import_kwh)}{kwh(card.delta_annual_import_kwh)}</li>
        <li>Peak demand: {sign(card.delta_peak_kva)}{num(card.delta_peak_kva, 2)} kVA</li>
      </ul>
    </div>
  );
}

function Card({ card }: { card: ChatCard }) {
  switch (card.kind) {
    case "plan":
      return <PlanCard card={card} />;
    case "what_if":
      return <WhatIfCard card={card} />;
    case "citation":
      return <CitationChip citation={card.citation} />;
    case "guide":
      return (
        <a className="block text-xs underline" style={{ color: "var(--ss-load)" }} href={card.source_url} target="_blank" rel="noreferrer">
          Guide: {card.title}
        </a>
      );
  }
}

/** Minimal formatting: paragraphs, and _italic_ notes. */
function Text({ text }: { text: string }) {
  return (
    <>
      {text.split(/\n\n+/).map((para, i) => {
        const note = /^_(.*)_$/s.exec(para.trim());
        return note
          ? <p key={i} className="mt-2 text-xs italic" style={{ color: "var(--ss-text-muted)" }}>{note[1]}</p>
          : <p key={i} className="whitespace-pre-line">{para}</p>;
      })}
    </>
  );
}

export function Chat({ page, compact = false, disabled = false }: { page: string; compact?: boolean; disabled?: boolean }) {
  const { siteId } = useSite();
  const sessionId = useMemo(() => sessionIdFor(siteId), [siteId]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => end.current?.scrollIntoView?.({ block: "end" }), [messages]);

  const update = (id: string, f: (m: Message) => Message) => setMessages((ms) => ms.map((m) => (m.id === id ? f(m) : m)));

  async function send(text: string) {
    if (!text.trim() || busy) return;
    setInput("");
    const reply: Message = { id: newId(), role: "assistant", text: "", cards: [] };
    setMessages((ms) => [...ms, { id: newId(), role: "user", text, cards: [] }, reply]);
    setBusy(true);
    const result = await streamChat({ session_id: sessionId, site_id: siteId, page, message: text }, (e) => {
      if (e.type === "delta") update(reply.id, (m) => ({ ...m, text: m.text + e.text }));
      else if (e.type === "replace") update(reply.id, (m) => ({ ...m, text: e.text }));
      else if (e.type === "card") update(reply.id, (m) => ({ ...m, cards: [...m.cards, e.card] }));
      else if (e.type === "done") update(reply.id, (m) => ({ ...m, messageId: e.messageId }));
      else if (e.type === "error") update(reply.id, (m) => ({ ...m, error: e.message }));
    });
    if (!result.ok) update(reply.id, (m) => ({ ...m, error: result.kind === "busy" ? "SolarSense is busy. Please try again in a moment." : result.message }));
    setBusy(false);
  }

  async function rate(m: Message, rating: "up" | "down") {
    if (!m.messageId) return;
    const r = await api.post("/chat/feedback", { session_id: sessionId, message_id: m.messageId, rating });
    if (r.ok) update(m.id, (x) => ({ ...x, rating }));
  }

  if (disabled) {
    return (
      <p
        className="rounded-xl border p-3.5 text-sm"
        style={{ background: "var(--ss-warning-soft)", borderColor: "var(--ss-warning-border)", color: "var(--ss-warning)" }}
        role="status"
      >
        The Solar Advisor is unavailable because the AI service is down. All calculated pages still work.
      </p>
    );
  }

  return (
    <div className={`flex flex-col ${compact ? "h-full min-h-0" : "h-[68vh] min-h-[360px]"}`}>
      <div className="flex-1 space-y-3 overflow-y-auto pr-1" aria-live="polite" aria-label="Conversation">
        {messages.length === 0 && (
          <div className="space-y-2.5">
            <p className="text-sm" style={{ color: "var(--ss-text-muted)" }}>
              Ask about scheduling, your bill, planning or using solar well.
            </p>
            <div className="flex flex-wrap gap-2" aria-label="Suggested questions">
              {(SUGGESTIONS[page] ?? SUGGESTIONS.advisor!).map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => send(q)}
                  className="rounded-full border px-3 py-1.5 text-left text-xs transition hover:opacity-90"
                  style={{ borderColor: "var(--ss-solar-border)", background: "var(--ss-solar-soft)", color: "var(--ss-text)" }}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <div
            key={m.id}
            className={m.role === "user"
              ? "ml-6 rounded-2xl rounded-tr-sm px-3.5 py-2.5 text-sm font-medium sm:ml-10"
              : "mr-4 space-y-2 rounded-2xl rounded-tl-sm border px-3.5 py-2.5 text-sm sm:mr-6"}
            style={m.role === "user"
              ? { background: "var(--ss-solar)", color: "var(--ss-solar-ink)" }
              : { background: "var(--ss-surface-muted)", borderColor: "var(--ss-border)", color: "var(--ss-text)" }}
            data-testid={m.role === "assistant" ? "assistant-message" : "user-message"}
          >
            {m.role === "assistant" && !m.text && !m.error && busy
              ? <span style={{ color: "var(--ss-text-muted)" }}>Thinking…</span>
              : <Text text={m.text} />}
            {m.error && <p className="text-xs" style={{ color: "var(--ss-danger)" }} role="alert">{m.error}</p>}
            {m.cards.map((c, i) => <Card key={i} card={c} />)}
            {m.role === "assistant" && m.messageId && (
              <div className="flex gap-2 text-xs" style={{ color: "var(--ss-text-muted)" }}>
                <button type="button" aria-label="Helpful" aria-pressed={m.rating === "up"} onClick={() => rate(m, "up")} style={m.rating === "up" ? { color: "var(--ss-battery)" } : undefined}>👍</button>
                <button type="button" aria-label="Not helpful" aria-pressed={m.rating === "down"} onClick={() => rate(m, "down")} style={m.rating === "down" ? { color: "var(--ss-danger)" } : undefined}>👎</button>
              </div>
            )}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); void send(input); }}>
        <input
          aria-label="Ask the Solar Advisor"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={2000}
          placeholder="Ask about scheduling, bills or planning…"
          className="ss-input flex-1"
        />
        <button type="submit" disabled={busy} className="ss-btn-primary shrink-0">
          Send
        </button>
      </form>
    </div>
  );
}
