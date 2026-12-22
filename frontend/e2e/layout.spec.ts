import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 1280, height: 720 } });

for (const path of ["/", "/tariff"]) {
  test(`desktop floating sidebar stays pinned while ${path} scrolls`, async ({ page }) => {
    await page.goto(path);
    const sidebar = page.locator(".ss-sidebar");
    await expect(sidebar).toBeVisible();
    await page.waitForTimeout(1500); // let data load so the page is taller than the viewport
    const scrollable = await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight);
    expect(scrollable).toBeGreaterThan(200);
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(200);
    const box = await sidebar.boundingBox();
    // Floating ornament: inset from the viewport edge, but pinned while content scrolls
    expect(Math.abs((box?.y ?? 99) - 16)).toBeLessThan(1);
    expect(Math.abs((box?.height ?? 0) - (720 - 32))).toBeLessThan(1);
  });
}
