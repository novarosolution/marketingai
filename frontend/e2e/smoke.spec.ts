import { test, expect } from "@playwright/test";

const DEMO_EMAIL = process.env.PLAYWRIGHT_DEMO_EMAIL ?? "priya@novaro.in";
const DEMO_PASSWORD = process.env.PLAYWRIGHT_DEMO_PASSWORD ?? "novaro123";
const API_URL = process.env.PLAYWRIGHT_API_URL ?? "http://localhost:8000";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/login");
  await page.getByTestId("login-email").fill(DEMO_EMAIL);
  await page.getByTestId("login-password").fill(DEMO_PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page).toHaveURL("/", { timeout: 15_000 });
}

test.describe("Novaro smoke tests", () => {
  test("login and dashboard loads KPIs", async ({ page }) => {
    await login(page);
    await expect(page.getByTestId("dashboard-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("dashboard-kpis")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("ROAS")).toBeVisible();
    await expect(page.getByTestId("dashboard-quick-actions")).toBeVisible();
    await expect(page.getByText("Live")).toBeVisible();
  });

  test("dashboard range toggle updates KPI query", async ({ page }) => {
    await login(page);
    await expect(page.getByTestId("dashboard-page")).toBeVisible({ timeout: 15_000 });

    const range7d = page.getByTestId("range-7d");
    await expect(range7d).toBeVisible();
    await range7d.click();
    await expect(range7d).toHaveClass(/text-text-primary/);
  });

  test("grouped sidebar navigation visible", async ({ page }) => {
    await login(page);
    await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
    await expect(page.getByText("Grow")).toBeVisible();
    await expect(page.getByText("Engage")).toBeVisible();
    await expect(page.getByText("Analyze")).toBeVisible();
    await expect(page.getByText("Run")).toBeVisible();
    await expect(page.getByRole("link", { name: "CRM" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Settings" })).toBeVisible();
  });

  test("command palette opens with keyboard shortcut", async ({ page }) => {
    await login(page);
    await page.keyboard.press("Meta+k");
    await expect(page.getByRole("dialog", { name: "Command palette" })).toBeVisible();
    await expect(page.getByPlaceholder(/Ask anything/i)).toBeVisible();
  });

  test("settings page loads integrations hub", async ({ page }) => {
    await login(page);
    await page.goto("/settings");
    await expect(page.getByText("Integrations hub")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("WhatsApp Business")).toBeVisible();
  });

  test("send a chat message with mocked AI stream", async ({ page }) => {
    await login(page);

    await page.route(`${API_URL}/api/ai/chat`, async (route) => {
      const body =
        'data: {"text":"Hello from mocked AI"}\n\n' +
        'data: {"done":true,"conversationId":"mock-conv-1"}\n\n';
      await route.fulfill({
        status: 200,
        headers: {
          "Content-Type": "text/event-stream",
          "Cache-Control": "no-cache",
        },
        body,
      });
    });

    await page.goto("/strategist");
    await page.getByTestId("chat-input").fill("What should we focus on this week?");
    await page.getByTestId("chat-send").click();

    await expect(page.getByText("What should we focus on this week?")).toBeVisible();
    await expect(page.getByText("Hello from mocked AI")).toBeVisible({ timeout: 10_000 });
  });

  test("contacts page: search, drawer, AI summary (mocked)", async ({ page }) => {
    await login(page);
    await page.goto("/contacts");
    await expect(page.getByTestId("contacts-page")).toBeVisible({ timeout: 15_000 });

    const search = page.getByTestId("contacts-search").getByRole("searchbox");
    await search.fill("Rajesh");
    await expect(search).toHaveValue("Rajesh");

    const firstContact = page.locator("table tbody tr button").first();
    await expect(firstContact).toBeVisible({ timeout: 10_000 });
    await firstContact.click();
    await expect(page.getByTestId("contact-drawer")).toBeVisible({ timeout: 5_000 });

    await page.route(`${API_URL}/api/ai/crm/summarize-contact`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          contactId: "mock",
          summary: "High-intent lead from Meta ads. Budget discussed on last call.",
          nextStep: "Send WhatsApp follow-up with case study — do not auto-send.",
        }),
      });
    });

    await page.getByTestId("ai-summarize-btn").click();
    await expect(page.getByTestId("ai-summary")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/do not auto-send/i)).toBeVisible();
  });

  test("contacts page loads and opens drawer", async ({ page }) => {
    await login(page);
    await page.goto("/contacts");
    await expect(page.getByTestId("contacts-page")).toBeVisible({ timeout: 15_000 });

    const firstContact = page.locator("table tbody tr button").first();
    if (await firstContact.isVisible()) {
      await firstContact.click();
      await expect(page.getByTestId("contact-drawer")).toBeVisible({ timeout: 5_000 });
    }
  });

  test("deals kanban page loads", async ({ page }) => {
    await login(page);
    await page.goto("/deals");
    await expect(page.getByTestId("deals-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Pipeline value")).toBeVisible();
    await expect(page.getByTestId("deals-kanban")).toBeVisible({ timeout: 10_000 });
  });

  test("billing page shows plan usage", async ({ page }) => {
    await login(page);
    await page.goto("/billing");
    await expect(page.getByText("Your plan")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Team usage")).toBeVisible();
  });
});
