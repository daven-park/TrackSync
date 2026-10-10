import { expect, test, type Locator } from "@playwright/test";

test("puts the logo and account action on one row and both menu items on the next at 375px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");

  const logout = page.getByRole("button", { name: "로그아웃" });
  await expect(logout).toBeVisible();
  const box = async (locator: Locator) => {
    const found = await locator.boundingBox();
    if (!found) throw new Error("element has no box");
    return found;
  };
  const logo = await box(page.getByRole("img", { name: "TrackSync" }));
  const account = await box(logout);
  const upload = await box(page.getByRole("link", { name: "업로드 & 분석" }));
  const results = await box(page.getByText("분석 결과"));
  const topbar = await box(page.getByRole("banner"));
  const content = await box(page.getByRole("heading", { level: 1 }));

  // Row 1: the logo and the account action overlap vertically; the top bar is that row, not a third one.
  expect(logo.y).toBeLessThan(account.y + account.height);
  expect(account.y).toBeLessThan(logo.y + logo.height);
  expect(topbar.y + topbar.height).toBeLessThanOrEqual(upload.y);
  // Row 2: both menu items side by side, below row 1.
  expect(Math.abs(upload.y - results.y)).toBeLessThanOrEqual(1);
  expect(results.x).toBeGreaterThan(upload.x + upload.width - 1);
  expect(upload.y).toBeGreaterThanOrEqual(Math.max(logo.y + logo.height, account.y + account.height));
  // Everything after the menu row is page content: the header is exactly two rows.
  expect(content.y).toBeGreaterThanOrEqual(upload.y + upload.height);

  await expect(page.getByText("e2e@example.com")).toBeHidden();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBe(0);
});

test("keeps the sidebar on the left and the email in the top bar at 1280px", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");

  const sidebar = page.getByRole("navigation", { name: "주 메뉴" });
  const box = await sidebar.boundingBox();
  expect(box?.x).toBe(0);
  expect(box?.width).toBe(280);
  await expect(sidebar.getByRole("img", { name: "TrackSync" })).toBeVisible();

  const topbar = page.getByRole("banner");
  await expect(topbar.getByText("e2e@example.com")).toBeVisible();
  await expect(topbar.getByRole("button", { name: "로그아웃" })).toBeVisible();
});
