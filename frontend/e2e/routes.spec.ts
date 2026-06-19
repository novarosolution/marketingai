import { test, expect, ensureDashboardSession } from "./dashboard-fixture";
import { ensureClientSelected, mainNav } from "./helpers";

/** Primary + secondary dashboard routes from nav.ts */
const DASHBOARD_ROUTES: { path: string; testId?: string; heading?: RegExp }[] = [
  { path: "/", testId: "dashboard-page" },
  { path: "/strategist", heading: /strategist|chat/i },
  { path: "/agency", testId: "agency-page" },
  { path: "/contacts", testId: "contacts-page" },
  { path: "/deals", testId: "deals-page" },
  { path: "/funnels", heading: /funnel|step|conversion/i },
  { path: "/forms", heading: /form|dpdp|client/i },
  { path: "/email", testId: "email-campaigns-page" },
  { path: "/inbox", heading: /inbox|message|whatsapp/i },
  { path: "/social", heading: /social|publish|account/i },
  { path: "/workflows", heading: /workflow|automation/i },
  { path: "/analytics", heading: /analytics|channel|metric/i },
  { path: "/seo", heading: /seo|keyword|rank/i },
  { path: "/ads", heading: /ads|campaign|roas/i },
  { path: "/reviews", heading: /review|rating/i },
  { path: "/appointments", heading: /appointment|calendar|booking/i },
  { path: "/invoices", heading: /invoice|payment/i },
  { path: "/tasks", heading: /task/i },
  { path: "/clients", heading: /client/i },
  { path: "/settings", heading: /settings|integration|team/i },
  { path: "/growth/opportunities", heading: /opportunit|growth/i },
  { path: "/clients/setup", heading: /setup|wizard|onboard/i },
  { path: "/clients/profile", heading: /profile|brand|client/i },
  { path: "/founder", heading: /founder|agency health/i },
  { path: "/founder/readiness", heading: /readiness|checklist|setup/i },
  { path: "/campaigns", heading: /campaign/i },
  { path: "/content", heading: /content|planner|week/i },
  { path: "/studio", heading: /studio|creative/i },
  { path: "/landing-pages", heading: /landing|page/i },
  { path: "/dashboards", heading: /dashboard/i },
  { path: "/reports", heading: /report/i },
  { path: "/billing", heading: /plan|billing|usage/i },
];

test.describe("Dashboard routes", () => {
  test("all primary routes load after login", async ({ page }) => {
    test.setTimeout(180_000);
    await ensureClientSelected(page);

    for (const route of DASHBOARD_ROUTES.filter((r) => r.path !== "/")) {
      await page.goto(route.path);
      if (page.url().includes("/login")) {
        await ensureDashboardSession(page);
        await page.goto(route.path);
      }
      await expect(mainNav(page)).toBeVisible({
        timeout: 20_000,
      });
      if (route.testId) {
        await expect(page.getByTestId(route.testId)).toBeVisible({ timeout: 15_000 });
      } else if (route.heading) {
        await expect(page.getByText(route.heading).first()).toBeVisible({ timeout: 15_000 });
      }
      await expect(page.locator("body")).not.toContainText("Application error");
    }
  });
});
