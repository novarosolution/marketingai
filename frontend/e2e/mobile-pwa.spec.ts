import { test, expect } from "@playwright/test";

test.describe("Mobile PWA experience", () => {
  test.use({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
  });

  test("manifest and service worker are served", async ({ page }) => {
    const manifest = await page.request.get("/manifest.webmanifest");
    expect(manifest.ok()).toBeTruthy();
    const json = await manifest.json();
    expect(json.display).toBe("standalone");
    expect(json.name).toContain("Novaro");

    const sw = await page.request.get("/sw.js");
    expect(sw.ok()).toBeTruthy();
    expect(await sw.text()).toContain("novaro");
  });

  test("command center loads on mobile with nav and install prompt area", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("command-center")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("mobile-nav")).toBeVisible();
    await expect(page.getByTestId("command-center-ask")).toBeVisible();
    await expect(page.getByRole("link", { name: /Home/i })).toBeVisible();
  });

  test("approvals queue works on mobile", async ({ page }) => {
    await page.goto("/approvals");
    await expect(page.getByTestId("approvals-page")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("mobile-nav")).toBeVisible();
    const cards = page.getByTestId("approval-proposal-card");
    const count = await cards.count();
    if (count > 0) {
      await expect(cards.first()).toBeVisible();
    }
  });

  test("strategist chat input with mic and attach on mobile", async ({ page }) => {
    await page.goto("/strategist");
    await expect(page.getByTestId("strategist-page")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("chat-input")).toBeVisible();
    await expect(page.getByTestId("chat-mic")).toBeVisible();
    await expect(page.getByTestId("chat-attach")).toBeVisible();
    await expect(page.getByTestId("chat-camera")).toBeVisible();
  });

  test("mobile menu slide-in opens from More tab", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("mobile-nav-more").click();
    await expect(page.getByTestId("mobile-menu")).toBeVisible();
  });

  test("push API exposes VAPID public key", async ({ request }) => {
    const res = await request.get("/api/push/vapid-public-key");
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    expect(body).toHaveProperty("publicKey");
    expect(body).toHaveProperty("configured");
  });
});
