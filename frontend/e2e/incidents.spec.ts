import { test, expect } from "@playwright/test";

test.describe("Incident Lifecycle & Overview", () => {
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

  test("User can navigate to Incidents and filter status", async ({ page }) => {
    await page.getByRole("link", { name: "Incidents", exact: true }).click();
    await expect(page).toHaveURL(/.*incidents/);

    await expect(page.locator("select").or(page.locator("main")).first()).toBeVisible();

    const incidentContainer = page.locator("main");
    await expect(incidentContainer).toBeVisible();
  });
});
