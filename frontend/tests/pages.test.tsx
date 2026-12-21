import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Assumptions } from "../src/pages/Assumptions";
import { Impact } from "../src/pages/Impact";
import { Onboard } from "../src/pages/Onboard";
import { PlanPage } from "../src/pages/Plan";
import { Reality } from "../src/pages/Reality";
import { Tariff } from "../src/pages/Tariff";
import { Tomorrow } from "../src/pages/Tomorrow";
import { fixtures, json, mockApi, renderPage } from "./helpers";

describe("Onboard", () => {
  it("prefills the demo profile and its deferrable loads", async () => {
    mockApi();
    renderPage(<Onboard />);
    expect(await screen.findByLabelText("Sanctioned load (kW)")).toHaveValue(fixtures.profile.sanctioned_kw);
    expect(screen.getByLabelText("PV size (kWp)")).toHaveValue(fixtures.profile.pv.kwp);
    expect(screen.getByLabelText("Battery usable (kWh)")).toHaveValue(fixtures.profile.battery.usable_kwh);
    expect(screen.getByDisplayValue("Borewell pump")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Ajmer/ })).toHaveAttribute("aria-checked", "true");
  });

  it("names invalid fields and blocks confirmation", async () => {
    const calls = mockApi();
    renderPage(<Onboard />);
    const load = await screen.findByLabelText("Sanctioned load (kW)");
    await userEvent.clear(load);
    await userEvent.type(load, "0");
    await userEvent.clear(screen.getByLabelText("Contract demand (kVA)"));
    await userEvent.clear(screen.getByLabelText("Units Mar"));
    await userEvent.click(screen.getByRole("button", { name: "Confirm profile" }));
    expect(screen.getByText("must be positive")).toBeInTheDocument();
    expect(screen.getByText("required for non-domestic categories")).toBeInTheDocument();
    expect(screen.getByText("need 12 monthly values")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "PUT")).toBe(false);
  });

  it("saves a valid profile", async () => {
    const calls = mockApi(({ method }) => (method === "PUT" ? json(fixtures.profile) : undefined));
    renderPage(<Onboard />);
    await screen.findByLabelText("Sanctioned load (kW)");
    await userEvent.click(screen.getByRole("button", { name: "Confirm profile" }));
    expect(await screen.findByText("Profile confirmed.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PUT")?.path).toBe("/sites/ajmer_school/profile");
  });
});

describe("Tariff and Reality", () => {
  it("shows rules with citations and verification badges", async () => {
    mockApi();
    renderPage(<Tariff />);
    const firstRule = fixtures.rules.rules[0]!;
    expect((await screen.findAllByText(firstRule.description)).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Unverified").length).toBeGreaterThanOrEqual(fixtures.rules.rules.length);
    expect(screen.getAllByText(new RegExp(firstRule.citation.clause.replace(/[()]/g, "."))).length).toBeGreaterThan(0);
    expect(await screen.findByText("Total")).toBeInTheDocument();
  });

  it("renders the waterfall, monthly yield, attribution and assumption labels", async () => {
    mockApi();
    renderPage(<Reality />);
    const table = await screen.findByRole("table", { name: "Savings waterfall" });
    expect(within(table).getAllByRole("row")).toHaveLength(1 + 1 + 5 + 1);
    for (const f of fixtures.reality.factors) expect(screen.getByText(f.explanation, { exact: false })).toBeInTheDocument();
    expect(await screen.findByRole("table", { name: "Monthly solar energy" })).toBeInTheDocument();
    expect(screen.getByTestId("attribution")).toHaveTextContent("Open-Meteo");
    expect(screen.getAllByText("Assumption").length).toBeGreaterThan(0);
  });
});

describe("Impact and Assumptions", () => {
  it("shows the impact figures with the emission factor labelled", async () => {
    mockApi();
    renderPage(<Impact />);
    expect(await screen.findByText("CO₂ avoided")).toBeInTheDocument();
    expect(screen.getByText(/into solar hours/)).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`${fixtures.impact.emission_factor_t_per_mwh} tCO₂/MWh`))).toBeInTheDocument();
    expect(screen.getAllByText("Assumption").length).toBeGreaterThanOrEqual(2);
  });

  it("lists every unverified entry", async () => {
    mockApi();
    renderPage(<Assumptions />);
    for (const a of fixtures.assumptions.assumptions) expect(await screen.findByText(a.key)).toBeInTheDocument();
    for (const r of fixtures.assumptions.unverified_rules) expect(screen.getByText(r.rule_id)).toBeInTheDocument();
  });
});

describe("Tomorrow", () => {
  it("shows the forecast and cleaning advice", async () => {
    mockApi();
    renderPage(<Tomorrow />);
    expect(await screen.findByRole("table", { name: "Tomorrow's solar energy by hour" })).toBeInTheDocument();
    expect(screen.getByTestId("cleaning-advice")).toHaveTextContent(/cleaning cost/);
  });

  it("shows the stored-data notice when the live forecast failed", async () => {
    mockApi(({ path }) => (path.startsWith("/forecast")
      ? json({ ...fixtures.forecast, notice: "Live forecast unavailable; using stored data for this date." }) : undefined));
    renderPage(<Tomorrow />);
    expect(await screen.findByRole("status")).toHaveTextContent("using stored data");
  });
});

describe("Plan", () => {
  it("draws the contract demand line and the job timeline", async () => {
    mockApi();
    renderPage(<PlanPage />);
    expect(await screen.findByRole("table", { name: new RegExp(`contract demand ${fixtures.preview.contract_demand_kva} kVA`) })).toBeInTheDocument();
    for (const j of fixtures.preview.jobs) expect(screen.getByTestId(`job-${j.job_id}`)).toBeInTheDocument();
  });

  it("re-plans with the battery cost slider and shows the cost change", async () => {
    const calls = mockApi(({ path, body }) =>
      path === "/plan/preview" && (body as { battery_pack_cost_inr: number | null }).battery_pack_cost_inr === 100000
        ? json(fixtures.previewCheap) : undefined);
    renderPage(<PlanPage />);
    const slider = await screen.findByLabelText("Battery pack cost");
    fireEvent.change(slider, { target: { value: "100000" } });
    expect(await screen.findByTestId("cost-change")).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/plan/preview" && (c.body as { battery_pack_cost_inr: number }).battery_pack_cost_inr === 100000)).toBe(true);
  });

  it("sends the metering toggle to the preview", async () => {
    const calls = mockApi();
    renderPage(<PlanPage />);
    await userEvent.click(await screen.findByRole("radio", { name: "net billing" }));
    await waitFor(() => expect(calls.some((c) => (c.body as { metering_type?: string } | null)?.metering_type === "net_billing")).toBe(true));
  });

  it("injects a cloud and lists the resulting alerts", async () => {
    let injected = false;
    const calls = mockApi(({ path }) => {
      if (path === "/demo/inject-cloud") { injected = true; return json({}); }
      if (path.startsWith("/alerts")) return json(injected ? fixtures.alerts : []);
      return undefined;
    });
    renderPage(<PlanPage />);
    expect(await screen.findByText("No alerts yet.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Inject cloud" }));
    expect((await screen.findAllByText("Penalty warning")).length).toBeGreaterThan(0);
    const call = calls.find((c) => c.path === "/demo/inject-cloud");
    expect(call?.body).toMatchObject({ site_id: "ajmer_school", hours: [10, 11, 12, 13, 14, 15], fraction: 0.9, now_hour: 8 });
  });

  it("approves a proposed plan", async () => {
    const calls = mockApi(({ path, method }) => (method === "POST" && path.endsWith("/approve") ? json({}) : undefined));
    renderPage(<PlanPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
    await waitFor(() => expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(true));
  });
});
