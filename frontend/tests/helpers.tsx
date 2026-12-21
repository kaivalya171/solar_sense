import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { SiteProvider } from "../src/state/SiteContext";

import alerts from "./fixtures/alerts.json";
import assumptions from "./fixtures/assumptions.json";
import bill from "./fixtures/bill.json";
import forecast from "./fixtures/forecast.json";
import impact from "./fixtures/impact.json";
import plans from "./fixtures/plans.json";
import preview from "./fixtures/preview.json";
import previewCheap from "./fixtures/preview_cheap_battery.json";
import profile from "./fixtures/profile.json";
import reality from "./fixtures/reality.json";
import rules from "./fixtures/rules.json";
import sites from "./fixtures/sites.json";
import yieldSummary from "./fixtures/yield.json";

export const fixtures = { alerts, assumptions, bill, forecast, impact, plans, preview, previewCheap, profile, reality, rules, sites, yieldSummary };

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

export interface Call {
  method: string;
  path: string;
  body: unknown;
}

type Route = (call: Call) => Response | undefined;

/** Mock fetch with fixture routes; extra routes take precedence. Returns the list of calls made. */
export function mockApi(...extra: Route[]): Call[] {
  const calls: Call[] = [];
  const base: Route = ({ method, path }) => {
    const p = path.split("?")[0] ?? "";
    if (p === "/status") return json({ api: true, llm_available: true });
    if (p === "/sites") return json(sites);
    if (p.startsWith("/sites/")) return json(profile);
    if (p === "/tariff/rules") return json(rules);
    if (p === "/tariff/explain") return json({ text: "Plain-language tariff explanation.", status: "ok" });
    if (p === "/bill/monthly") return json(bill);
    if (p === "/reality") return json(reality);
    if (p === "/sim/yield") return json(yieldSummary);
    if (p === "/impact") return json(impact);
    if (p === "/assumptions") return json(assumptions);
    if (p === "/forecast") return json(forecast);
    if (p === "/plan/preview") return json(preview);
    if (p === "/plans" && method === "GET") return json(plans);
    if (p === "/alerts") return json(alerts);
    return json({ error: { code: "not_found", message: `no fixture for ${method} ${p}`, fields: null } }, 404);
  };
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = new URL(String(input));
    const call: Call = {
      method: (init?.method ?? "GET").toUpperCase(),
      path: url.pathname + url.search,
      body: typeof init?.body === "string" ? JSON.parse(init.body) : init?.body ?? null,
    };
    calls.push(call);
    for (const r of [...extra, base]) {
      const resp = r(call);
      if (resp) return resp;
    }
    return json({}, 500);
  });
  return calls;
}

export function renderPage(ui: ReactElement, path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SiteProvider>{ui}</SiteProvider>
    </MemoryRouter>,
  );
}
