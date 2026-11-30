import { test, expect } from "@playwright/test";

test.describe("Monitor Management & Probing", () => {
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

  test("User can navigate to Monitors, view list, and trigger manual check", async ({ page }) => {
    await page.getByRole("link", { name: "Monitors", exact: true }).click();
    await expect(page).toHaveURL(/.*monitors/);

    const searchInput = page.getByPlaceholder("Filter by name or target URL...");
    await expect(searchInput).toBeVisible();

    const addBtn = page.getByRole("button", { name: "New Monitor" });
    await expect(addBtn).toBeVisible();

    const checkBtns = page.locator("button[title*='Check now']").or(page.locator("button:has-text('Check')"));
    if (await checkBtns.count() > 0) {
      await checkBtns.first().click();
      await expect(searchInput).toBeVisible();
    }
  });
});
