import { test, expect } from "@playwright/test";

test.describe("Theme System (Light / Dark / System)", () => {
  test("Default theme is light and can toggle to dark and back", async ({ page }) => {
    await page.goto("/");

    // By default, documentElement does not have 'dark' class
    const html = page.locator("html");
    await expect(html).not.toHaveClass(/dark/);

    // Click icon toggle on Landing page
    const toggleBtn = page.getByRole("button", { name: "Toggle theme" });
    await expect(toggleBtn).toBeVisible();
    await toggleBtn.click();

    // Now dark mode is active
    await expect(html).toHaveClass(/dark/);

    // Click again to toggle back to light
    await toggleBtn.click();
    await expect(html).not.toHaveClass(/dark/);
  });
});
