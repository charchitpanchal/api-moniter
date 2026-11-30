import { test, expect } from "@playwright/test";

test.describe("Settings & Notification Management", () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem("onboarding_dismissed", "true");
    });
    await page.goto("/login");
    await page.getByPlaceholder("developer@example.com").fill("testuser@api-monitor.com");
    await page.getByPlaceholder("••••••••••••").fill("Password123!");
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/.*dashboard/, { timeout: 10000 });
  });

  test("User can navigate to Settings tabs", async ({ page }) => {
    await page.getByRole("link", { name: "Settings", exact: true }).click();
    await expect(page).toHaveURL(/.*settings/);

    // Appearance tab
    await page.getByRole("button", { name: "Appearance & Theme" }).click();
    await expect(page.getByText("Appearance & Theme Preferences")).toBeVisible();

    // Password tab
    await page.getByRole("button", { name: "Password & Argon2id" }).click();
    await expect(page.getByText("Change Password", { exact: false })).toBeVisible();

    // Active Sessions tab
    await page.getByRole("button", { name: "Active Sessions" }).click();
    await expect(page.getByText("Active Sessions", { exact: false }).first()).toBeVisible();
  });

  test("User can navigate to Notifications page", async ({ page }) => {
    await page.getByRole("link", { name: "Notifications", exact: true }).click();
    await expect(page).toHaveURL(/.*notifications/);

    await expect(page.getByText("Slack Integration").or(page.getByText("Slack"))).toBeVisible();
    await expect(page.getByText("Discord Integration").or(page.getByText("Discord"))).toBeVisible();
  });
});
