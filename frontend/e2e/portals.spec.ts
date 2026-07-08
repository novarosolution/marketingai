import { test, expect } from "./dashboard-fixture";

test.describe("Agency portal (team dashboard)", () => {
  test("agency overview loads for sub-account", async ({ page }) => {
    await page.goto("/agency");
    await expect(page.getByTestId("agency-page")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText(/client|health|overview/i).first()).toBeVisible();
  });
});
