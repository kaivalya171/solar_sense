import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 1280, height: 720 } });

for (const path of ["/", "/tariff"]) {
  test(`desktop sidebar stays fixed while ${path} scrolls`, async ({ page }) => {
    await page.goto(path);
    const sidebar = page.locator(".ss-sidebar");
    await expect(sidebar).toBeVisible();
    await page.waitForTimeout(1500); // let data load so the page is taller than the viewport
    const scrollable = await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight);
    expect(scrollable).toBeGreaterThan(200);
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(200);
    const box = await sidebar.boundingBox();
    expect(Math.abs(box?.y ?? 99)).toBeLessThan(1);
    expect(Math.abs((box?.height ?? 0) - 720)).toBeLessThan(1);
  });
}
