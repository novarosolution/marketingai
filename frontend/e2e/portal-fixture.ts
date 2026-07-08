import { test as base } from "@playwright/test";
import { ensurePortalSession } from "./dashboard-fixture";

export const test = base.extend({
  page: async ({ page }, use) => {
    await ensurePortalSession(page);
    await use(page);
  },
});

export { expect } from "@playwright/test";
