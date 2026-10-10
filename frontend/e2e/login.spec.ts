import { expect, test } from "@playwright/test";

test.use({ storageState: { cookies: [], origins: [] } });

test("login page shows a Google login link when logged out", async ({ page }) => {
  await page.goto("/login");

  await expect(page.getByRole("link", { name: "Google 계정으로 계속하기" })).toBeVisible();
});
