import { test, expect } from "@playwright/test";

test.describe("GitHub Repositories & API Discovery", () => {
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

  test("User can navigate to Repositories and open Connection Wizard", async ({ page }) => {
    await page.getByRole("complementary").getByRole("link", { name: "Repositories", exact: true }).click();
    await expect(page).toHaveURL(/.*repositories/);
    await expect(page.getByRole("heading", { name: "Connected GitHub Repositories" })).toBeVisible();

    // Open Wizard
    await page.getByRole("button", { name: /Import Repository|Connect Your First Repository/i }).first().click();
    await expect(page.getByRole("heading", { name: "Connect GitHub Repository" })).toBeVisible();
    await expect(page.getByText("Public Repository URL")).toBeVisible();
    await expect(page.getByText("Private Repository (GitHub App)")).toBeVisible();

    // Close Wizard
    await page.getByRole("button", { name: "Close" }).click();
  });

  test("User can navigate to API Discovery inventory and filter", async ({ page }) => {
    await page.getByRole("link", { name: "API Discovery", exact: true }).click();
    await expect(page).toHaveURL(/.*discovery/);
    await expect(page.getByRole("heading", { name: "Discovered API Inventory" })).toBeVisible();
    await expect(page.getByPlaceholder("Search path, summary, or operation...")).toBeVisible();
  });
});
