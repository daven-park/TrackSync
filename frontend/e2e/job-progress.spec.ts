import { expect, test } from "@playwright/test";

import { silentWav } from "./silent-wav";

test("follows a submitted job until it finishes", async ({ page }) => {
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
  await expect(page.getByText("처리가 끝났어요")).toBeVisible({ timeout: 60_000 });
  await expect(header.getByText("완료", { exact: true })).toBeVisible();
  await expect(header.getByText(/^분석 완료 \d{4}\.\d{2}\.\d{2} \d{2}:\d{2}$/)).toBeVisible();
});

test("shows not found for a non-numeric job id", async ({ page }) => {
  const response = await page.goto("/jobs/abc");

  expect(response?.status()).toBe(404);
});
