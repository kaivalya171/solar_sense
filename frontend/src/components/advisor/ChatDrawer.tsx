import { useState } from "react";
import { Chat } from "./Chat";

export function ChatDrawer({ page, disabled }: { page: string; disabled: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-controls="advisor-drawer"
        className="fixed bottom-5 right-5 z-20 rounded-full bg-amber-600 px-5 py-3 text-sm font-semibold text-white shadow-lg hover:bg-amber-700">
        {open ? "Close advisor" : "☀ Ask the Solar Advisor"}
      </button>
      {open && (
        <aside id="advisor-drawer" aria-label="Solar Advisor"
          className="fixed bottom-20 right-5 z-20 flex h-[65vh] w-[26rem] max-w-[calc(100vw-2.5rem)] flex-col rounded-lg border border-slate-200 bg-slate-50 p-3 shadow-2xl">
          <div className="mb-2 text-sm font-semibold">Solar Advisor</div>
          <Chat page={page} compact disabled={disabled} />
        </aside>
      )}
    </>
  );
}
