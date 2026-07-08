import { test, expect } from "@playwright/test";
import { BOOKING_SLUG, LANDING_SLUG } from "./helpers";

test.describe("Public pages", () => {
  test("agency login page renders branded form", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByTestId("login-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("login-form")).toBeVisible();
  });

  test("landing page /p/[slug] renders hero and form", async ({ page }) => {
    await page.goto(`/p/${LANDING_SLUG}`);
    await expect(page.getByTestId("landing-page-view")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("public-form")).toBeVisible({ timeout: 10_000 });
  });

  test("booking page /book/[slug] loads services", async ({ page }) => {
    await page.goto(`/book/${BOOKING_SLUG}`);
    await expect(page.getByTestId("booking-page")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("booking-service").first()).toBeVisible();
  });

  test("report share page /r/[token] shows PDF link", async ({ page }) => {
    await page.route("**/api/public/reports/demo-report-token", async (route) => {
      if (route.request().method() !== "GET" || route.request().url().includes("/pdf")) {
        await route.continue();
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          brandName: "Demo Clinic",
          title: "Performance Report",
          range: "30d",
          logoUrl: "",
          primaryColor: "#2a6bff",
          accentColor: "#22d3ff",
          hideVendorBranding: true,
        }),
      });
    });
    await page.goto("/r/demo-report-token");
    await expect(page.getByTestId("public-report-page")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("report-view-pdf")).toBeVisible();
  });

  test("portal login page renders", async ({ page }) => {
    await page.goto("/portal/login");
    await expect(page.getByTestId("portal-login-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("portal-login-form")).toBeVisible();
  });
});
