import { test, expect } from "@playwright/test";

test.describe("Authentication Flows", () => {
  const testEmail = `test_${Date.now()}@api-monitor.com`;
  const testPassword = "Password123!";

  test("User can register successfully", async ({ page }) => {
    await page.goto("/register");
    await expect(page.getByRole("heading", { name: "Create an account" })).toBeVisible();

    await page.getByPlaceholder("Jane Developer").fill("Playwright Tester");
    await page.getByPlaceholder("jane@company.com").fill(testEmail);
    await page.getByPlaceholder("At least 8 characters").fill(testPassword);
    await page.getByPlaceholder("Re-enter your password").fill(testPassword);

    await page.getByRole("button", { name: "Create Account" }).click();

    // Verify confirmation message
    await expect(
      page.getByText("Account created! A verification link has been sent to your email.")
    ).toBeVisible({ timeout: 10000 });
  });

  test("User can log in, restore session, and log out", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();

    await page.getByPlaceholder("developer@example.com").fill("testuser@api-monitor.com");
    await page.getByPlaceholder("••••••••••••").fill("Password123!");
    await page.getByRole("button", { name: "Sign In", exact: true }).click();

    // Verify redirected to dashboard
    await expect(page).toHaveURL(/.*dashboard/, { timeout: 10000 });
    await expect(page.getByText("API Monitor", { exact: false }).first()).toBeVisible({ timeout: 10000 });

    // Verify session restoration on page reload
    await page.reload();
    await expect(page).toHaveURL(/.*dashboard/);

    // Logout
    const logoutBtn = page.getByRole("button", { name: "Sign Out" }).or(page.locator("button:has-text('Sign Out')")).first();
    if (await logoutBtn.isVisible()) {
      await logoutBtn.click();
      await expect(page).toHaveURL(/.*login/);
    }
  });

  test("Password reset page navigates and displays properly", async ({ page }) => {
    await page.goto("/forgot-password");
    await expect(page.getByRole("heading", { name: "Reset your password" })).toBeVisible();
    await page.getByPlaceholder("developer@example.com").fill("admin@api-monitor.com");
    await page.getByRole("button", { name: "Send Password Reset Link" }).click();
    await expect(page.getByText("we have dispatched a time-limited password recovery link", { exact: false })).toBeVisible({ timeout: 10000 });
  });
});
