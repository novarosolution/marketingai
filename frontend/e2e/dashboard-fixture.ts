import { test as base, expect, type Page } from "@playwright/test";
import {
  DEMO_EMAIL,
  DEMO_PASSWORD,
  PORTAL_EMAIL,
  PORTAL_PASSWORD,
  ensureClientSelected,
} from "./helpers";

async function loginDashboard(page: Page) {
  await page.goto("/login");
  await page.getByTestId("login-email").fill(DEMO_EMAIL);
  await page.getByTestId("login-password").fill(DEMO_PASSWORD);
  await page.getByTestId("login-submit").click();
  await page.waitForURL("/", { timeout: 30_000 });
}

async function loginPortal(page: Page) {
  await page.goto("/portal/login");
  await page.getByTestId("portal-login-email").fill(PORTAL_EMAIL);
  await page.getByTestId("portal-login-password").fill(PORTAL_PASSWORD);
  await page.getByTestId("portal-login-submit").click();
  await page.waitForURL("/portal", { timeout: 30_000 });
}

export async function ensureDashboardSession(page: Page) {
  await page.goto("/");
  if (!(await page.getByTestId("command-center").isVisible().catch(() => false))) {
    await loginDashboard(page);
    await page.goto("/");
  }
  await expect(page.getByTestId("command-center")).toBeVisible({ timeout: 20_000 });
}

export async function ensurePortalSession(page: Page) {
  await page.goto("/portal");
  await page.waitForLoadState("domcontentloaded");
  if (!(await page.getByTestId("portal-dashboard").isVisible().catch(() => false))) {
    await loginPortal(page);
    await page.goto("/portal");
  }
  await expect(page.getByTestId("portal-dashboard")).toBeVisible({ timeout: 25_000 });
}

export const test = base.extend({
  page: async ({ page }, use) => {
    await ensureDashboardSession(page);
    await ensureClientSelected(page);
    await use(page);
  },
});

export { expect } from "@playwright/test";
