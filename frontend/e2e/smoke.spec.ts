import { test, expect } from "./dashboard-fixture";
import { mainNav, mockAiChatStream, mockAiSummarizeContact, ensureClientSelected } from "./helpers";

test.describe("Novaro smoke tests", () => {
  test("dashboard loads KPIs", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("dashboard-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("dashboard-kpis")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("kpi-leads")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("dashboard-kpis").getByText("Leads")).toBeVisible();
    await expect(page.getByTestId("dashboard-quick-actions")).toBeVisible();
    await expect(page.getByLabel(/live data — auto-refreshes/i)).toBeVisible();
  });

  test("dashboard range toggle updates KPI query", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("dashboard-page")).toBeVisible({ timeout: 15_000 });

    const range7d = page.getByTestId("range-7d");
    await expect(range7d).toBeVisible();
    await range7d.click();
    await expect(range7d).toHaveClass(/text-text-primary/);
  });

  test("grouped sidebar navigation visible", async ({ page }) => {
    await page.goto("/");
    await expect(mainNav(page)).toBeVisible();
    await expect(page.getByText("Grow")).toBeVisible();
    await expect(page.getByText("Engage")).toBeVisible();
    await expect(page.getByText("Analyze")).toBeVisible();
    await expect(page.getByText("Run")).toBeVisible();
    await expect(page.getByRole("link", { name: "CRM" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Settings" })).toBeVisible();
  });

  test("command palette opens with keyboard shortcut", async ({ page }) => {
    await page.goto("/");
    const mod = process.platform === "darwin" ? "Meta" : "Control";
    await page.keyboard.press(`${mod}+k`);
    await expect(page.getByRole("dialog", { name: "Command palette" })).toBeVisible();
    await expect(page.getByPlaceholder(/Ask anything/i)).toBeVisible();
  });

  test("settings page loads integrations hub", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Integrations hub" })).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.getByText("WhatsApp Business")).toBeVisible();
  });

  test("send a chat message with mocked AI stream", async ({ page }) => {
    await mockAiChatStream(page, "Hello from mocked AI", "mock-conv-1");

    await page.goto("/strategist");
    await page.getByTestId("chat-input").fill("What should we focus on this week?");
    await page.getByTestId("chat-send").click();

    await expect(page.getByRole("paragraph").filter({ hasText: "What should we focus on this week?" })).toBeVisible();
    await expect(page.getByText("Hello from mocked AI")).toBeVisible({ timeout: 10_000 });
  });

  test("contacts page: search, drawer, AI summary (mocked)", async ({ page }) => {
    await page.goto("/contacts");
    await expect(page.getByTestId("contacts-page")).toBeVisible({ timeout: 15_000 });

    const search = page.getByTestId("contacts-search").getByRole("searchbox");
    await search.fill("Rajesh");
    await expect(search).toHaveValue("Rajesh");

    const firstContact = page.locator("table tbody tr button").first();
    await expect(firstContact).toBeVisible({ timeout: 10_000 });
    await firstContact.click();
    await expect(page.getByTestId("contact-drawer")).toBeVisible({ timeout: 5_000 });

    await mockAiSummarizeContact(
      page,
      "High-intent lead from Meta ads. Budget discussed on last call.",
      "Send WhatsApp follow-up with case study — do not auto-send."
    );

    await page.getByTestId("ai-summarize-btn").click();
    await expect(page.getByTestId("ai-summary")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/do not auto-send/i)).toBeVisible();
  });

  test("contacts page loads and opens drawer", async ({ page }) => {
    await page.goto("/contacts");
    await expect(page.getByTestId("contacts-page")).toBeVisible({ timeout: 15_000 });

    const firstContact = page.locator("table tbody tr button").first();
    if (await firstContact.isVisible()) {
      await firstContact.click();
      await expect(page.getByTestId("contact-drawer")).toBeVisible({ timeout: 5_000 });
    }
  });

  test("deals pipeline: KPIs, rotting alerts, kanban, drawer", async ({ page }) => {
    await ensureClientSelected(page);
    await page.goto("/deals");
    await expect(page.getByTestId("deals-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Weighted forecast")).toBeVisible();
    const kanban = page.getByTestId("deals-kanban");
    if (await kanban.isVisible().catch(() => false)) {
      await expect(kanban).toBeVisible();
    } else {
      await page.getByRole("button", { name: "Board" }).click();
      await expect(kanban).toBeVisible({ timeout: 15_000 });
    }

    const firstCard = page.locator("[data-testid^='deal-card-']").first();
    if (await firstCard.isVisible()) {
      await firstCard.click();
      await expect(page.getByTestId("deal-drawer")).toBeVisible({ timeout: 5_000 });
    }

    await page.getByRole("button", { name: "List" }).click();
    await expect(page.getByTestId("deals-search")).toBeVisible();
  });

  test("funnels page: search, flow, stats", async ({ page }) => {
    await page.goto("/funnels");
    await expect(page.getByTestId("funnels-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("funnels-search")).toBeVisible();

    const search = page.getByTestId("funnels-search").getByRole("searchbox");
    await search.fill("Lead");
    await expect(search).toHaveValue("Lead");

    const flow = page.getByTestId("funnel-flow");
    if (await flow.isVisible()) {
      await expect(flow).toBeVisible();
      const step = page.locator("[data-testid^='funnel-step-']").first();
      if (await step.isVisible()) {
        await expect(step).toBeVisible();
      }
    }
  });

  test("opportunities page: filters and scan", async ({ page }) => {
    await ensureClientSelected(page);
    await page.goto("/growth/opportunities");
    await expect(page.getByTestId("opportunities-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("opportunities-filters")).toBeVisible();
  });

  test("forms page: tabs and search", async ({ page }) => {
    await ensureClientSelected(page);
    await page.goto("/forms");
    await expect(page.getByTestId("forms-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("forms-search")).toBeVisible();
    await expect(page.getByTestId("forms-tab-builder")).toBeVisible();
  });

  test("inbox page: threads and search", async ({ page }) => {
    await ensureClientSelected(page);
    await page.goto("/inbox");
    await expect(page.getByTestId("inbox-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("inbox-search")).toBeVisible();
  });

  test("social page: tabs visible", async ({ page }) => {
    await ensureClientSelected(page);
    await page.goto("/social");
    await expect(page.getByTestId("social-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("social-tab-compose")).toBeVisible();
  });

  test("workflows page: search toolbar", async ({ page }) => {
    await ensureClientSelected(page);
    await page.goto("/workflows");
    await expect(page.getByTestId("workflows-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("workflows-search")).toBeVisible();
  });

  test("billing page shows plan usage", async ({ page }) => {
    await page.goto("/billing");
    await expect(page.getByText("Your plan")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Team usage")).toBeVisible();
  });
});
