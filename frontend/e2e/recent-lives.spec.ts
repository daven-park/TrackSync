import { expect, test } from "@playwright/test";

import { finishedJob } from "./finished-job";

test.afterEach(async ({ page }) => {
  const response = await page.request.put("http://localhost:8000/settings", {
    data: { youtubeChannelUrl: null },
  });
  expect(response.status()).toBe(200);
});

test("saves a channel and analyses a recent live", async ({ page }) => {
  await finishedJob(page, "recent-lives");
  const jobPath = new URL(page.url()).pathname;
  const jobId = jobPath.match(/^\/jobs\/(\d+)$/)?.[1];
  if (!jobId) throw new Error("Missing finished job id");

  await page.goto("/settings");
  await page.getByLabel("채널 주소", { exact: true }).fill("https://www.youtube.com/@e2e");
  await page.getByRole("button", { name: "저장", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("채널을 저장했어요");

  await page.route("http://localhost:8000/jobs/youtube", async (route) => {
    expect(route.request().method()).toBe("POST");
    expect(route.request().postDataJSON()).toEqual({ url: "https://www.youtube.com/watch?v=e2e-live-1" });
    await route.fulfill({ status: 202, json: { jobId: Number(jobId), status: "done" } });
  });
  await page.goto("/");
  await page.getByRole("tab", { name: "YouTube 링크", exact: true }).click();
  await expect(page.getByText("최근 내 라이브", { exact: true })).toBeVisible();
  const chip = page.getByRole("button", { name: "E2E 노래방송 다시보기 분석하기", exact: true });
  await expect(chip).toBeVisible();
  await expect(chip).toContainText("00:03");
  await chip.click();

  await expect(page).toHaveURL(new RegExp(`${jobPath}$`));
  await expect(page.getByRole("region", { name: "분석 결과" })).toBeVisible();
});
