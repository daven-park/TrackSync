import { expect, test } from "@playwright/test";

import { finishedJob } from "./finished-job";

test("shows the home overview and opens the full job history", async ({ page }) => {
  await finishedJob(page, "home-extras");
  await page.goto("/");

  await expect(page.getByRole("status")).toContainText("분석 서버 연결됨");
  const stats = page.getByRole("region", { name: "내 기록", exact: true });
  await expect(stats).toBeVisible();
  await expect(stats.getByText("지금까지 정리한 곡", { exact: true })).toBeVisible();
  await expect(stats.getByText("분석한 영상", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: "전체 기록", exact: true }).click();

  await expect(page).toHaveURL(/\/jobs$/);
  await expect(page.getByRole("heading", { level: 1, name: "전체 작업 기록", exact: true })).toBeVisible();
  const jobs = page.getByRole("region", { name: "전체 작업", exact: true });
  await expect(jobs.getByRole("link").filter({ hasText: "home-extras-" }).first()).toBeVisible();
});
