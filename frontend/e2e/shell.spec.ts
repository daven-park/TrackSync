import { expect, test } from "@playwright/test";

test("the sidebar becomes a top menu without horizontal scroll at 375px", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");

  await expect(page.getByRole("link", { name: "업로드 & 분석" })).toBeVisible();
  await expect(page.getByText("분석 결과")).toBeVisible();

  // Stacked above the content instead of occupying a left column: it spans the whole viewport.
  const menu = await page.getByRole("navigation", { name: "주 메뉴" }).boundingBox();
  expect(menu?.width).toBe(375);

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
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
