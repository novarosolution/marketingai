import { test, expect } from "./dashboard-fixture";
import {
  BOOKING_SLUG,
  LANDING_SLUG,
  mockAiChatStream,
} from "./helpers";

/**
 * Cross-module flows A–E (UI smoke). Backend integration tests live in
 * backend/tests/test_flows.py.
 */

test.describe("Flow A — lead to customer", () => {
  test("public form submit shows success on landing page", async ({ page }) => {
    await page.goto(`/p/${LANDING_SLUG}`);
    await expect(page.getByTestId("public-form")).toBeVisible({ timeout: 20_000 });

    const unique = `flow-a-${Date.now()}@test.in`;
    await page.getByPlaceholder("Your name").fill("Flow A Lead");
    await page.getByPlaceholder("you@company.com").fill(unique);
    await page.getByPlaceholder("98XXXXXXXX").fill("9876543210");
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Submit" }).click();

    await expect(page.getByText(/thank|success|whatsapp|24 hours/i).first()).toBeVisible({
      timeout: 15_000,
    });
  });

  test("CRM shows contacts after lead capture", async ({ page }) => {
    await page.goto("/contacts");
    await expect(page.getByTestId("contacts-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("table tbody tr").first()).toBeVisible({ timeout: 10_000 });
  });
});

test.describe("Flow B — strategy to campaigns", () => {
  test("strategist chat + campaigns page reachable", async ({ page }) => {
    await mockAiChatStream(page, "Draft Meta + Google campaigns for Q3 growth.", "flow-b");

    await page.goto("/strategist");
    await page.getByTestId("chat-input").fill("Create a festive growth strategy");
    await page.getByTestId("chat-send").click();
    await expect(page.getByText(/draft meta/i)).toBeVisible({ timeout: 10_000 });

    await page.goto("/campaigns");
    await expect(page.getByText(/campaign/i).first()).toBeVisible({ timeout: 15_000 });
  });
});

test.describe("Flow C — content to social", () => {
  test("content planner and social publish pages load", async ({ page }) => {
    await page.goto("/content");
    await expect(page.getByText(/content|planner|week/i).first()).toBeVisible({
      timeout: 15_000,
    });
    await page.goto("/social");
    await expect(page.getByText(/social|publish|account/i).first()).toBeVisible({
      timeout: 15_000,
    });
  });
});

test.describe("Flow D — client onboarding", () => {
  test("clients page opens setup wizard", async ({ page }) => {
    await page.goto("/clients/setup");
    await expect(page.getByTestId("clients-setup-page")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("start-new-setup")).toBeVisible();
  });
});

test.describe("Flow E — daily briefing", () => {
  test("strategist receives briefing-style AI response (mocked)", async ({ page }) => {
    await mockAiChatStream(
      page,
      "Daily briefing: 2 proposals need approval. Act on WhatsApp follow-ups — do not auto-send.",
      "flow-e"
    );

    await page.goto("/strategist");
    await page.getByTestId("chat-input").fill("Give me today's briefing");
    await page.getByTestId("chat-send").click();
    await expect(page.getByText(/briefing|proposals|do not auto-send/i)).toBeVisible({
      timeout: 10_000,
    });
  });
});

test.describe("Flow A extension — booking slug reachable", () => {
  test("public booking page loads for seeded slug", async ({ page }) => {
    await page.goto(`/book/${BOOKING_SLUG}`);
    await expect(page.getByTestId("booking-page")).toBeVisible({ timeout: 20_000 });
  });
});
