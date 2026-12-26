import { expect, test } from "@playwright/test";

import { silentWav } from "./silent-wav";

test("follows a submitted job until it finishes", async ({ page }) => {
  // specs/028 AC-15: an upload job has no thumbnailUrl/channelName, so the result screen takes the
  // placeholder/hidden paths for the whole run -- it should stay console-clean doing so.
  const consoleErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("pageerror", (error) => consoleErrors.push(error.message));

  // data/e2e.db keeps jobs from earlier runs, so the name is unique per run.
  const name = `progress-${Date.now()}.wav`;
  await page.goto("/");
  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("파일 선택").setInputFiles({ name, mimeType: "audio/wav", buffer: silentWav(3) });
  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);

  const header = page.getByRole("region", { name: "작업 요약" });
  await expect(header.getByRole("heading", { level: 1, name })).toBeVisible();
  // The stub processor finishes a short file within seconds; the page polls every four.
  await expect(page.getByRole("region", { name: "분석 결과" })).toBeVisible({ timeout: 60_000 });
  await expect(header.getByText("완료", { exact: true })).toBeVisible();
  await expect(header.getByText(/^분석 완료 \d{4}\.\d{2}\.\d{2} \d{2}:\d{2}$/)).toBeVisible();
  expect(consoleErrors).toEqual([]);
});

test("shows chunk progress while a job is segmenting", async ({ page }) => {
  const name = `segmenting-${Date.now()}.wav`;
  await page.goto("/");
  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("파일 선택").setInputFiles({ name, mimeType: "audio/wav", buffer: silentWav(3) });
  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  const jobId = page.url().split("/").pop();

  // The stub processor finishes in seconds, so a real segmenting job cannot be held still. Keep the real job and
  // timeline, and rewrite only the status answer into "2 of 5 chunks done, the first three stages finished".
  await page.route(
    (url) => url.port === "8000" && url.pathname === `/jobs/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body = await real.json();
      const finished = ["대기열 등록", "다운로드", "오디오 추출"];
      await route.fulfill({
        response: real,
        json: {
          ...body,
          status: "segmenting",
          progressText: "분석 중 (2/5)",
          steps: [...finished.map((label) => ({ label, done: true })), { label: "세그먼트 생성", done: false }],
          progress: { done: 2, total: 5 },
        },
      });
    },
  );
  await page.reload();

  const panel = page.getByRole("region", { name: "진행 상황" });
  await expect(panel.getByText("분석 중 (2/5)")).toBeVisible();
  const bar = panel.getByRole("progressbar");
  await expect(bar).toHaveAttribute("aria-valuenow", "2");
  await expect(bar).toHaveAttribute("aria-valuemax", "5");
  await expect(panel.getByRole("img", { name: "완료" })).toHaveCount(3);
  const active = panel.getByRole("listitem").filter({ hasText: "세그먼트 생성" });
  await expect(active).toHaveAttribute("aria-current", "step");
  await expect(active.getByRole("img", { name: "진행 중" })).toBeVisible();
  await expect(panel.getByRole("status")).toContainText("40%");
});

test("shows not found for a non-numeric job id", async ({ page }) => {
  const response = await page.goto("/jobs/abc");

  expect(response?.status()).toBe(404);
});
