import { useState } from "react";
import { Chat } from "./Chat";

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
        {open ? "Close advisor" : "Ask the Solar Advisor"}
      </button>
      {open && (
        <aside id="advisor-drawer" aria-label="Solar Advisor" className="ss-drawer-panel">
          <div className="mb-3 flex items-center justify-between border-b pb-2" style={{ borderColor: "var(--ss-border)" }}>
            <span className="text-sm font-semibold" style={{ color: "var(--ss-text)" }}>Solar Advisor</span>
          </div>
          <Chat page={page} compact disabled={disabled} />
        </aside>
      )}
    </>
  );
}
