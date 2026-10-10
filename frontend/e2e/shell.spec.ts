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
