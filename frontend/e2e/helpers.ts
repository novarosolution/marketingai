import { expect, type Page } from "@playwright/test";

export const DEMO_EMAIL = process.env.PLAYWRIGHT_DEMO_EMAIL ?? "chaudharykuldip453@gmail.com";
export const DEMO_PASSWORD = process.env.PLAYWRIGHT_DEMO_PASSWORD ?? "Kuldip@1027";
export const PORTAL_EMAIL = process.env.PLAYWRIGHT_PORTAL_EMAIL ?? "portal@sahajclinic.in";
export const PORTAL_PASSWORD = process.env.PLAYWRIGHT_PORTAL_PASSWORD ?? "client123";

/** Seeded demo slugs (see backend/app/seed.py). */
export const LANDING_SLUG = "sahaj-clinic-offer";
export const BOOKING_SLUG = "sahaj-clinic";

/** Sidebar is an `<aside>` (complementary), not a `<nav>`. */
export function mainNav(page: Page) {
  return page.getByRole("complementary", { name: "Main navigation" });
}

export async function loginDashboard(page: Page) {
  await page.goto("/login");
  await page.getByTestId("login-email").fill(DEMO_EMAIL);
  await page.getByTestId("login-password").fill(DEMO_PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page).toHaveURL("/", { timeout: 20_000 });
  await expect(page.getByTestId("dashboard-page")).toBeVisible({ timeout: 15_000 });
}

export async function loginPortal(page: Page) {
  await page.goto("/portal/login");
  await page.getByTestId("portal-login-email").fill(PORTAL_EMAIL);
  await page.getByTestId("portal-login-password").fill(PORTAL_PASSWORD);
  await page.getByTestId("portal-login-submit").click();
  await expect(page).toHaveURL(/\/portal\/?$/, { timeout: 20_000 });
}

/** Browser calls same-origin `/api/*` via Next.js rewrites — not the backend host. */
export async function mockAiChatStream(page: Page, text: string, conversationId = "mock-conv") {
  await page.route("**/api/ai/chat", async (route) => {
    await route.fulfill({
      status: 200,
      headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache" },
      body: `data: {"text":${JSON.stringify(text)}}\n\ndata: {"done":true,"conversationId":${JSON.stringify(conversationId)}}\n\n`,
    });
  });
}

export async function ensureClientSelected(page: Page) {
  await page.goto("/");
  await expect(page.getByTestId("dashboard-page")).toBeVisible({ timeout: 20_000 });
  const combo = page.getByRole("combobox", { name: "Select client" });
  if (await combo.isVisible()) {
    const options = combo.locator("option");
    const count = await options.count();
    if (count > 0) {
      const value = await combo.inputValue();
      if (!value) {
        await combo.selectOption({ index: 0 });
      }
    }
  }
  await page.waitForFunction(() => localStorage.getItem("novaro_client_id"));
}

export async function mockAiSummarizeContact(page: Page, summary: string, nextStep: string) {
  await page.route("**/api/ai/crm/summarize-contact", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        contactId: "mock",
        summary,
        nextStep,
      }),
    });
  });
}
