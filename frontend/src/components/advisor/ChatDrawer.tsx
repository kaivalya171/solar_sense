import { useState } from "react";
import { Chat } from "./Chat";
import { WattMascot } from "./Mascot";

export function ChatDrawer({ page, disabled }: { page: string; disabled: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls="advisor-drawer"
        className="ss-drawer-btn"
      >
        <span className="ss-drawer-mascot" aria-hidden="true">
          <WattMascot size={46} mood={open ? "happy" : "idle"} />
        </span>
        <span>{open ? "Close Watt" : "Ask the Solar Advisor"}</span>
      </button>
      {open && (
        <aside id="advisor-drawer" aria-label="Solar Advisor" className="ss-drawer-panel">
          <div className="mb-3 flex items-center justify-between border-b pb-2.5" style={{ borderColor: "var(--ss-border)" }}>
            <div className="flex items-center gap-2.5">
              <WattMascot size={44} mood="happy" />
              <div>
                <div className="text-sm font-semibold leading-tight" style={{ color: "var(--ss-text)" }}>
                  Watt · Solar Advisor
                </div>
                <div className="text-[11px]" style={{ color: "var(--ss-text-muted)" }}>
                  Rooftop tariffs, forecasts &amp; scheduling
                </div>
              </div>
            </div>
          </div>
          <Chat page={page} compact disabled={disabled} />
        </aside>
      )}
    </>
  );
}
