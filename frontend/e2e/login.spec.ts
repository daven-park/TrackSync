import { expect, test } from "@playwright/test";

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("login page shows the Google sign-in link pointing at the backend and no inputs", async ({
    page,
  }) => {
    await page.goto("/login");

    await expect(
      page.getByRole("heading", { name: "노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요" }),
    ).toBeVisible();
    await expect(page.getByRole("link", { name: "Google 계정으로 계속하기" })).toHaveAttribute(
      "href",
      "http://localhost:8000/auth/google/login",
    );
    await expect(page.locator("input")).toHaveCount(0);
  });
});

test("signed-in users are sent home from the login page", async ({ page }) => {
  await page.goto("/login");

  await expect(page).toHaveURL("/");
  await expect(page.getByRole("link", { name: "Google 계정으로 계속하기" })).toHaveCount(0);
});
