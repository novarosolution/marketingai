import { test as setup } from "@playwright/test";
import path from "path";
import {
  DEMO_EMAIL,
  DEMO_PASSWORD,
  DEMO_CLIENT_NAME,
  PORTAL_EMAIL,
  PORTAL_PASSWORD,
  selectClient,
} from "./helpers";

const AUTH_DIR = path.join(__dirname, ".auth");

setup("authenticate dashboard user", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("login-email").fill(DEMO_EMAIL);
  await page.getByTestId("login-password").fill(DEMO_PASSWORD);
  await Promise.all([
    page.waitForResponse(
      (res) => res.url().includes("/api/auth/login") && res.status() === 200
    ),
    page.getByTestId("login-submit").click(),
  ]);
  await page.waitForURL("/", { timeout: 30_000 });
  await page.getByTestId("command-center").waitFor({ timeout: 45_000 });
  await selectClient(page, DEMO_CLIENT_NAME);
  await page.context().storageState({ path: path.join(AUTH_DIR, "dashboard.json") });
});

setup("authenticate portal user", async ({ page }) => {
  await page.goto("/portal/login");
  await page.getByTestId("portal-login-email").fill(PORTAL_EMAIL);
  await page.getByTestId("portal-login-password").fill(PORTAL_PASSWORD);
  await Promise.all([
    page.waitForResponse(
      (res) => res.url().includes("/api/auth/portal/login") && res.status() === 200
    ),
    page.getByTestId("portal-login-submit").click(),
  ]);
  await page.waitForURL("/portal", { timeout: 30_000 });
  await page.getByTestId("portal-dashboard").waitFor({ timeout: 45_000 });
  await page.context().storageState({ path: path.join(AUTH_DIR, "portal.json") });
});
