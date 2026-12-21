import { expect, test, type Page } from "@playwright/test";

const PAGES = ["Onboard", "Tariff", "Reality", "Tomorrow", "Plan", "Advisor", "Impact", "Assumptions"];

async function aiAvailable(page: Page): Promise<boolean> {
  await page.goto("/onboard");
  const status = page.getByTestId("service-status");
  await expect(status).toContainText("API connected");
  return !(await status.textContent())?.includes("AI unavailable");
}

test("all eight pages are reachable", async ({ page }) => {
  await page.goto("/");
  for (const label of PAGES) {
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: label, exact: true }).click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
  }
});

test("a demo site loads within 3 seconds", async ({ page }) => {
  await page.goto("/onboard");
  await expect(page.getByRole("radio", { name: /Jaipur home/ })).toBeVisible();
  const start = Date.now();
  await page.getByRole("radio", { name: /Jaipur home/ }).click();
  await expect(page.getByLabel("Sanctioned load (kW)")).toHaveValue("5");
  expect(Date.now() - start).toBeLessThan(3000);
  await page.getByRole("radio", { name: /Ajmer school/ }).click();
  await expect(page.getByLabel("Sanctioned load (kW)")).toHaveValue("50");
});

test("full planning flow: tariff, reality, tomorrow, plan, approve, cloud, replan", async ({ page }) => {
  await page.goto("/onboard");
  await page.getByRole("radio", { name: /Ajmer school/ }).click();
  await expect(page.getByLabel("Sanctioned load (kW)")).toHaveValue("50");

  await page.getByRole("link", { name: "Tariff", exact: true }).click();
  await expect(page.getByText("Category: Non-Domestic Service")).toBeVisible();
  await expect(page.getByText("Unverified").first()).toBeVisible();
  await expect(page.getByRole("cell", { name: "Total" })).toBeVisible();

  await page.getByRole("link", { name: "Reality", exact: true }).click();
  await expect(page.getByText("Calculator promise").first()).toBeVisible();
  for (const factor of ["Heat and system losses", "Dust soiling", "Slab position", "Time-of-Day pricing", "Export rules"]) {
    await expect(page.locator("li", { hasText: factor })).toBeVisible();
  }
  await expect(page.getByTestId("attribution")).toContainText("Open-Meteo");

  await page.getByRole("link", { name: "Tomorrow", exact: true }).click();
  await expect(page.getByTestId("cleaning-advice")).toContainText(/cleaning cost/);

  await page.getByRole("link", { name: "Plan", exact: true }).click();
  await expect(page.getByText("Plan cost tomorrow")).toBeVisible();
  await expect(page.getByLabel("Job timeline")).toContainText("Borewell pump");
  await page.getByRole("button", { name: "Create plan" }).click();
  await page.getByRole("button", { name: "Approve" }).first().click();
  await expect(page.locator("li", { hasText: "Approved" }).first()).toBeVisible();
  await expect(page.getByLabel("Alerts")).toContainText("Plan approved");

  await page.getByRole("button", { name: "Inject cloud" }).click();
  await expect(page.getByLabel("Alerts")).toContainText("Replan proposed");
  await expect(page.getByLabel("Alerts")).toContainText("Penalty warning");
  const replan = page.locator("li", { hasText: "replan" }).filter({ hasText: "Proposed" }).first();
  await expect(replan).toBeVisible();
  await replan.getByRole("button", { name: "Approve" }).click();
  await expect(page.locator("li", { hasText: "replan" }).filter({ hasText: "Approved" }).first()).toBeVisible();
  await expect(page.locator("li", { hasText: "Superseded" }).first()).toBeVisible();
});

test("battery cost slider re-plans", async ({ page }) => {
  await page.goto("/plan");
  await expect(page.getByText("Plan cost tomorrow")).toBeVisible();
  await page.getByLabel("Battery pack cost").fill("100000");
  await expect(page.getByTestId("cost-change")).toBeVisible();
});

test("calculated pages work and AI panels explain when the model is unavailable", async ({ page }) => {
  test.skip(await aiAvailable(page), "model available: covered by the advisor tests");
  await page.goto("/tariff");
  await expect(page.getByText(/AI explanations are unavailable/)).toBeVisible();
  await expect(page.getByText("Category: Non-Domestic Service")).toBeVisible();
  await page.goto("/onboard");
  await expect(page.getByText(/Bill reading is unavailable/)).toBeVisible();
  for (const path of ["/reality", "/tomorrow", "/plan", "/impact"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
  }
  await page.getByRole("button", { name: /Ask the Solar Advisor/ }).click();
  await expect(page.getByText(/Solar Advisor is unavailable/)).toBeVisible();
});

test.describe("Solar Advisor (needs Bedrock)", () => {
  test.beforeEach(async ({ page }) => {
    test.skip(!(await aiAvailable(page)), "no Bedrock access in this environment");
  });

  async function ask(page: Page, q: string) {
    await page.getByLabel("Ask the Solar Advisor").fill(q);
    await page.getByRole("button", { name: "Send" }).click();
    const reply = page.getByTestId("assistant-message").last();
    await expect(reply.getByRole("button", { name: "Helpful", exact: true })).toBeVisible({ timeout: 90_000 });
    return reply;
  }

  test("answers scheduling, bill, what-if and cleaning questions, and approves a plan from chat", async ({ page }) => {
    test.setTimeout(300_000);
    await page.goto("/advisor");
    await expect(await ask(page, "Should I run the borewell pump at 1 pm or 7 pm?")).toContainText(/pump/i);
    await expect(await ask(page, "Why is my bill high in May?")).toContainText(/May/);
    await expect((await ask(page, "What if I add a 5 kWh battery?")).getByTestId("what-if-card").first()).toBeVisible();
    await expect((await ask(page, "How should I clean my panels safely?")).getByRole("link", { name: /Guide:/ }).first()).toBeVisible();
    const proposal = await ask(page, "Please move the borewell pump to 11 am tomorrow.");
    await proposal.getByTestId("plan-card").first().getByRole("button", { name: "Approve" }).click();
    await expect(proposal.getByRole("status")).toContainText("Plan approved.");
  });
});
