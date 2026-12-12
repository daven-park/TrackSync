import { expect, test, type Page } from "@playwright/test";

// The login page is not inside the app shell (specs/025): no menu, no top bar, and the intro panel's logo is the only one.
async function expectNoShell(page: Page) {
  await expect(
    page.getByRole("heading", { name: "노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "Google 계정으로 계속하기" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "주 메뉴" })).toHaveCount(0);
  await expect(page.getByRole("banner")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "로그인" })).toHaveCount(0);
  await expect(page.getByRole("img", { name: "TrackSync" })).toHaveCount(1);
}

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("login page has no sidebar, top bar or sign-in link and one logo at 1280px", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/login");

    await expectNoShell(page);
  });

  test("login page has no shell and no horizontal overflow at 375px", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto("/login");

    await expectNoShell(page);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBe(0);
  });

  test("explains a missing Google configuration after the button is pressed", async ({ page }) => {
    await page.goto("/login");

    await page.getByRole("link", { name: "Google 계정으로 계속하기" }).click();

    await expect(page).toHaveURL("/login?error=not_configured");
    // Next.js has its own `role="alert"` route announcer, so pick ours by its text.
    await expect(page.getByRole("alert").filter({ hasText: "Google 로그인이 아직 설정되지 않았어요" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Google 계정으로 계속하기" })).toBeVisible();
  });

  test("login page shows the Google sign-in link pointing at the backend and the email form", async ({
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
    await expect(page.getByRole("form", { name: "이메일로 로그인" })).toBeVisible();
  });
});

test("signed-in users are sent home from the login page", async ({ page }) => {
  await page.goto("/login");

  await expect(page).toHaveURL("/");
  await expect(page.getByRole("link", { name: "Google 계정으로 계속하기" })).toHaveCount(0);
});

test("logging out lands on a login page without the shell", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "주 메뉴" })).toBeVisible();

  await page.getByRole("button", { name: "로그아웃" }).click();

  await expect(page).toHaveURL("/login");
  await expectNoShell(page);
});
