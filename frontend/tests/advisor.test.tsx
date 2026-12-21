import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { App } from "../src/App";
import type { ChatEvent } from "../src/api/types";
import { Chat } from "../src/components/advisor/Chat";
import { Onboard } from "../src/pages/Onboard";
import { Tariff } from "../src/pages/Tariff";
import { fixtures, json, mockApi, renderPage } from "./helpers";

function sse(events: ChatEvent[], chunkSize = 7): Response {
  const text = events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join("");
  const enc = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(c) {
      for (let i = 0; i < text.length; i += chunkSize) c.enqueue(enc.encode(text.slice(i, i + chunkSize)));
      c.close();
    },
  });
  return new Response(stream, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

const chatRoute = (events: ChatEvent[]) => ({ path }: { path: string }) => (path === "/chat" ? sse(events) : undefined);

describe("Solar Advisor chat", () => {
  it("renders deltas progressively and applies replace", async () => {
    mockApi(chatRoute([
      { type: "delta", text: "Run the pump " },
      { type: "delta", text: "at 11:00." },
      { type: "replace", text: "Run the pump at 11:00.\n\n_Savings figures are estimates, not financial advice._" },
      { type: "done", messageId: "m1" },
    ]));
    renderPage(<Chat page="plan" />);
    await userEvent.type(screen.getByLabelText("Ask the Solar Advisor"), "When should I run the pump?{enter}");
    const reply = await screen.findByTestId("assistant-message");
    await waitFor(() => expect(reply).toHaveTextContent("Run the pump at 11:00."));
    expect(within(reply).getByText("Savings figures are estimates, not financial advice.")).toBeInTheDocument();
  });

  it("shows page-specific suggestions that send a question", async () => {
    const calls = mockApi(chatRoute([{ type: "delta", text: "ok" }, { type: "done", messageId: "m2" }]));
    renderPage(<Chat page="tomorrow" />);
    await userEvent.click(screen.getByRole("button", { name: "Should I clean the panels this week?" }));
    await waitFor(() => expect(calls.find((c) => c.path === "/chat")?.body).toMatchObject({ page: "tomorrow", site_id: "ajmer_school", message: "Should I clean the panels this week?" }));
  });

  it("plan card approves through the plan endpoints and rating is recorded", async () => {
    const calls = mockApi(
      chatRoute([
        { type: "delta", text: "I proposed a plan." },
        { type: "card", card: { kind: "plan", plan_id: "ajmer_school~2024-05-21~v2", site_id: "ajmer_school", job_starts: { borewell_pump: 11 }, plan_cost_inr: 800, baseline_cost_inr: 900 } },
        { type: "card", card: { kind: "what_if", description: "a 5 kWh battery", delta_annual_cost_inr: -1200, delta_annual_import_kwh: -300, delta_peak_kva: 0.5 } },
        { type: "card", card: { kind: "guide", title: "Cleaning rooftop solar panels", source_url: "https://example.org/guide" } },
        { type: "done", messageId: "m3" },
      ]),
      ({ path }) => (path.endsWith("/approve") || path === "/chat/feedback" ? new Response(null, { status: 204 }) : undefined),
    );
    renderPage(<Chat page="advisor" />);
    await userEvent.type(screen.getByLabelText("Ask the Solar Advisor"), "Move the pump{enter}");
    const card = await screen.findByTestId("plan-card");
    await userEvent.click(within(card).getByRole("button", { name: "Approve" }));
    expect(await within(card).findByRole("status")).toHaveTextContent("Plan approved.");
    expect(calls.some((c) => c.path === "/plans/ajmer_school~2024-05-21~v2/approve" && c.method === "POST")).toBe(true);
    expect(screen.getByTestId("what-if-card")).toHaveTextContent("a 5 kWh battery");
    expect(screen.getByRole("link", { name: /Cleaning rooftop solar panels/ })).toHaveAttribute("href", "https://example.org/guide");
    await userEvent.click(screen.getByRole("button", { name: "Helpful" }));
    await waitFor(() => expect(calls.find((c) => c.path === "/chat/feedback")?.body).toEqual({ session_id: expect.any(String), message_id: "m3", rating: "up" }));
  });

  it("is offered as a drawer on other pages with the page as context", async () => {
    const calls = mockApi(chatRoute([{ type: "delta", text: "ok" }, { type: "done", messageId: "m4" }]));
    render(<MemoryRouter initialEntries={["/reality"]}><App /></MemoryRouter>);
    await userEvent.click(await screen.findByRole("button", { name: /Ask the Solar Advisor/ }));
    const drawer = screen.getByRole("complementary", { name: "Solar Advisor" });
    await userEvent.type(within(drawer).getByLabelText("Ask the Solar Advisor"), "Why?{enter}");
    await waitFor(() => expect(calls.find((c) => c.path === "/chat")?.body).toMatchObject({ page: "reality" }));
  });

  it("hides AI features when the model is unavailable but keeps calculated pages", async () => {
    mockApi(({ path }) => (path === "/status" ? json({ api: true, llm_available: false }) : undefined));
    render(<MemoryRouter initialEntries={["/tariff"]}><App /></MemoryRouter>);
    expect(await screen.findByText(/AI explanations are unavailable/)).toBeInTheDocument();
    expect((await screen.findAllByText(fixtures.rules.rules[0]!.description)).length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: /Ask the Solar Advisor/ }));
    expect(screen.getByText(/Solar Advisor is unavailable/)).toBeInTheDocument();
  });
});

describe("Agent features wired into pages", () => {
  it("uploads a bill, confirms it and switches to the new site", async () => {
    const extraction = { discom: "AVVNL", category: "NDS", sanctioned_kw: 50, contract_demand_kva: null, metering_type: "net",
      monthly_units: [4200, 4000, 4600, 5600, 6400, 5200, 4700, 4900, 5100, 4800, 4300, 4200], recorded_max_demand_kva: 27.5 };
    const calls = mockApi(({ path, method }) => {
      if (path === "/bill/extract") return json(extraction);
      if (path === "/sites" && method === "POST") return json({ site_id: "custom-abc", data_site_id: "ajmer_school" }, 201);
      return undefined;
    });
    renderPage(<Onboard />);
    await screen.findByLabelText("Sanctioned load (kW)");
    const file = new File([new Uint8Array([0x25, 0x50, 0x44, 0x46])], "bill.pdf", { type: "application/pdf" });
    await userEvent.upload(screen.getByLabelText("Bill file"), file);
    const confirmCard = (await screen.findByText("Check the details read from the bill")).closest("section")!;
    expect(within(confirmCard).getByLabelText("Contract demand (kVA)")).toHaveValue(null);  // unread field left empty
    await userEvent.click(within(confirmCard).getByRole("button", { name: "Confirm and create site" }));
    expect(await within(confirmCard).findByText("required for non-domestic categories")).toBeInTheDocument();
    await userEvent.type(within(confirmCard).getByLabelText("Contract demand (kVA)"), "30");
    await userEvent.click(within(confirmCard).getByRole("button", { name: "Confirm and create site" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/sites" && c.method === "POST")).toBe(true));
    await waitFor(() => expect(calls.some((c) => c.path === "/sites/custom-abc")).toBe(true));
    expect((calls.find((c) => c.path === "/sites" && c.method === "POST")?.body as { profile: { contract_demand_kva: number } }).profile.contract_demand_kva).toBe(30);
  });

  it("shows the Rules_Agent explanation on the Tariff page", async () => {
    mockApi(({ path }) => (path === "/tariff/explain" ? json({ text: "Your bill uses telescopic slabs.", status: "ok" }) : undefined));
    renderPage(<Tariff />);
    expect(await screen.findByText("Your bill uses telescopic slabs.")).toBeInTheDocument();
  });
});
