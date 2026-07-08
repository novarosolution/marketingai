import { test, expect } from "./portal-fixture";

test.describe("Client portal", () => {
  test("portal dashboard loads", async ({ page }) => {
    await expect(page.getByTestId("portal-dashboard")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/welcome|revenue|leads/i).first()).toBeVisible();
  });

  test("portal invoices page", async ({ page }) => {
    await page.goto("/portal/invoices");
    await expect(page.getByTestId("portal-invoices")).toBeVisible({ timeout: 15_000 });
  });

  test("portal approvals page", async ({ page }) => {
    await page.goto("/portal/approvals");
    await expect(page.getByTestId("portal-approvals")).toBeVisible({ timeout: 15_000 });
  });

  test("portal reports page", async ({ page }) => {
    await page.goto("/portal/reports");
    await expect(page.getByTestId("portal-reports")).toBeVisible({ timeout: 15_000 });
  });

  test("portal messages page", async ({ page }) => {
    await page.goto("/portal/messages");
    await expect(page.getByTestId("portal-messages")).toBeVisible({ timeout: 15_000 });
  });
});
