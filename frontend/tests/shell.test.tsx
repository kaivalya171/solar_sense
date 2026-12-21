import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { App } from "../src/App";
import { request } from "../src/api/client";
import { ErrorBanner } from "../src/components/ErrorBanner";
import { PAGES } from "../src/components/Header";
import { mockApi } from "./helpers";

function mockFetch(handler: (url: string) => Response | Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => Promise.resolve(handler(String(input))));
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("layout shell", () => {
  it("shows API connected when the service and model are up", async () => {
    mockApi();
    render(<MemoryRouter initialEntries={["/onboard"]}><App /></MemoryRouter>);
    expect(await screen.findByText("API connected")).toBeInTheDocument();
  });

  it("shows AI unavailable when the model is down", async () => {
    mockApi(({ path }) => (path === "/status" ? json({ api: true, llm_available: false }) : undefined));
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(await screen.findByText(/AI unavailable/)).toBeInTheDocument();
  });

  it("shows unreachable when the service is down", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("network"));
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(await screen.findByText("Service unreachable")).toBeInTheDocument();
    expect((await screen.findAllByRole("button", { name: "Retry" })).length).toBeGreaterThan(0);
  });

  it.each(PAGES.map((p) => [p.path, p.label]))("renders route %s", async (path, label) => {
    mockApi();
    render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { level: 1, name: new RegExp(label) })).toBeInTheDocument();
  });

  it("links to all eight pages", () => {
    mockApi();
    render(<MemoryRouter><App /></MemoryRouter>);
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(nav.querySelectorAll("a")).toHaveLength(8);
  });

  it("toggles between beige light mode and dark mode", async () => {
    localStorage.removeItem("solarsense_appearance");
    document.documentElement.classList.remove("ss-dark");
    mockApi();
    render(<MemoryRouter><App /></MemoryRouter>);
    const btn = screen.getByRole("button", { name: "Switch to dark mode" });
    expect(btn).toHaveAttribute("aria-pressed", "false");
    expect(document.documentElement.classList.contains("ss-dark")).toBe(false);

    await userEvent.click(btn);
    expect(screen.getByRole("button", { name: "Switch to light mode" })).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement.classList.contains("ss-dark")).toBe(true);
    expect(localStorage.getItem("solarsense_appearance")).toBe("dark");
  });
});

describe("ErrorBanner and client", () => {
  it("names the failed action and retries", async () => {
    const onRetry = vi.fn();
    render(<ErrorBanner kind="error" action="Loading the plan" message="Timeout" onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Loading the plan failed.");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("shows a busy message", () => {
    render(<ErrorBanner kind="busy" action="x" message="" onRetry={() => {}} />);
    expect(screen.getByRole("alert")).toHaveTextContent("SolarSense is busy.");
  });

  it("maps 429 to busy and error envelopes to messages", async () => {
    mockFetch(() => new Response("", { status: 429 }));
    expect(await request("/x")).toMatchObject({ ok: false, kind: "busy" });
    mockFetch(() => json({ error: { code: "invalid", message: "Bad CD", fields: { cd: "must be positive" } } }, 422));
    expect(await request("/x")).toMatchObject({ ok: false, kind: "error", message: "Bad CD", fields: { cd: "must be positive" } });
  });
});
