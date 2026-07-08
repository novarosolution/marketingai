import { test, expect } from "./dashboard-fixture";

const TEST_CLIENT = {
  name: "E2E Test Wellness",
  industry: "Healthcare",
  email: `setup-${Date.now()}@testwellness.in`,
  brandName: "Test Wellness Ahmedabad",
  city: "Ahmedabad",
  website: "https://example.com",
  oneLiner: "Trusted Ayurvedic wellness for Ahmedabad families.",
  tone: "warm, trustworthy, premium-clinical",
};

async function mockSetupWizardAi(page: import("@playwright/test").Page) {
  await page.route("**/api/clients/setup-wizard/*/suggest/website", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        suggestionId: "mock-suggest",
        oneLiner: TEST_CLIENT.oneLiner,
        description: "Outpatient clinic with detox programs.",
        mission: "Make Ayurveda accessible.",
        offerings: [{ name: "Seasonal Detox", description: "14-day program", currency: "INR" }],
        personas: [{ name: "Urban professional 30-45", location: "Ahmedabad" }],
        usps: ["Doctor-led care"],
        competitors: ["Local chains"],
        differentiator: "Doctor-led with WhatsApp follow-ups",
        voice: { tone: TEST_CLIENT.tone, doSay: ["doctor-led"], dontSay: ["miracle cure"] },
        goals: { goals: ["Grow detox leads"], priorityChannels: ["WhatsApp", "Instagram Reels"] },
        sourceExcerpt: "Example homepage text",
      }),
    });
  });

  await page.route("**/api/clients/setup-wizard/*/suggest/offerings", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        offerings: [{ name: "Detox Program", priceMin: 8999, priceMax: 14999, currency: "INR" }],
      }),
    });
  });

  await page.route("**/api/clients/setup-wizard/*/suggest/audience", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        personas: [{ name: "Families in Ahmedabad", location: "Ahmedabad" }],
        usps: ["Licensed doctors"],
        competitors: ["Competitor A"],
        differentiator: "Premium clinical trust",
      }),
    });
  });

  await page.route("**/api/clients/setup-wizard/*/suggest/voice", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        tone: TEST_CLIENT.tone,
        doSay: ["doctor-led", "evidence-informed"],
        dontSay: ["miracle cure"],
      }),
    });
  });

  await page.route("**/api/clients/setup-wizard/*/finish", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        clientId: "mock-finished-id",
        status: "active",
        contentItemsSeeded: 7,
        briefingId: "mock-briefing",
        dashboardCreated: true,
      }),
    });
  });
}

test.describe("Client setup wizard — happy path", () => {
  test("full guided setup with one test client", async ({ page }) => {
    await mockSetupWizardAi(page);

    await page.goto("/clients/setup");
    await expect(page.getByTestId("setup-wizard-start")).toBeVisible({ timeout: 15_000 });

    await page.getByTestId("start-new-setup").click();
    await expect(page.getByTestId("wizard-step-basics")).toBeVisible();

    await page.getByTestId("wizard-name").fill(TEST_CLIENT.name);
    await page.getByTestId("wizard-industry").fill(TEST_CLIENT.industry);
    await page.getByPlaceholder("Public-facing name").fill(TEST_CLIENT.brandName);
    await page.getByPlaceholder("Ahmedabad").fill(TEST_CLIENT.city);
    await page.getByPlaceholder("https://").fill(TEST_CLIENT.website);
    await page.getByTestId("wizard-email").fill(TEST_CLIENT.email);

    await page.getByTestId("wizard-save-continue").click();

    await expect(page.getByTestId("client-setup-wizard")).toBeVisible({ timeout: 20_000 });

    // About — AI draft then apply
    await expect(page.getByTestId("wizard-step-about")).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("wizard-website-url").fill(TEST_CLIENT.website);
    await page.getByTestId("wizard-ai-website").click();
    await expect(page.getByTestId("ai-suggestion-banner")).toBeVisible({ timeout: 10_000 });
    await page.getByRole("button", { name: /apply suggestions/i }).click();
    await expect(page.getByTestId("wizard-one-liner")).toHaveValue(TEST_CLIENT.oneLiner);
    await page.getByTestId("wizard-save-continue").click();

    // Offerings
    await expect(page.getByTestId("wizard-step-offerings")).toBeVisible();
    await page.getByRole("button", { name: /AI suggest offerings/i }).click();
    await page.getByTestId("wizard-save-continue").click();

    // Audience
    await expect(page.getByTestId("wizard-step-audience")).toBeVisible();
    await page.getByRole("button", { name: /AI suggest audience/i }).click();
    await page.getByTestId("wizard-save-continue").click();

    // Voice
    await expect(page.getByTestId("wizard-step-voice")).toBeVisible();
    await page.getByRole("button", { name: /AI suggest voice/i }).click();
    await expect(page.getByTestId("wizard-tone")).toHaveValue(TEST_CLIENT.tone);
    await page.getByTestId("wizard-save-continue").click();

    // Visuals — skip uploads in e2e
    await expect(page.getByTestId("wizard-step-visuals")).toBeVisible();
    await page.getByTestId("wizard-save-continue").click();

    // Goals
    await expect(page.getByTestId("wizard-step-goals")).toBeVisible();
    await page.getByTestId("wizard-goals").fill("Grow detox program leads\nImprove Google reviews");
    await page.getByTestId("wizard-save-continue").click();

    // Connect — skip
    await expect(page.getByTestId("wizard-step-connect")).toBeVisible();
    await page.getByRole("checkbox").check();
    await page.getByTestId("wizard-save-continue").click();

    // Portal — skip
    await expect(page.getByTestId("wizard-step-portal")).toBeVisible();
    await page.getByRole("checkbox").check();
    await page.getByTestId("wizard-save-continue").click();

    // Review & finish
    await expect(page.getByTestId("wizard-step-review")).toBeVisible();
    await expect(page.getByText(TEST_CLIENT.brandName)).toBeVisible();
    await page.getByRole("button", { name: /confirm & finish setup/i }).click();

    await expect(page).toHaveURL(/\/clients/, { timeout: 20_000 });
  });
});
