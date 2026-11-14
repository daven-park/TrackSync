import { expect, type Page } from "@playwright/test";

import { silentWav } from "./silent-wav";

// Uploads a short file and waits until its analysis is over, so the page shows the track editor.
export async function finishedJob(page: Page, prefix: string) {
  // data/e2e.db keeps jobs from earlier runs, so the name is unique per run.
  const name = `${prefix}-${Date.now()}.wav`;
  await page.goto("/");
  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("파일 선택").setInputFiles({ name, mimeType: "audio/wav", buffer: silentWav(3) });
  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  await expect(page.getByRole("region", { name: "분석 결과" })).toBeVisible({ timeout: 60_000 });
}

export async function addTrack(page: Page, start: string, title: string) {
  const form = page.getByRole("form", { name: "트랙 추가" });
  await form.getByLabel("시작 시각").fill(start);
  await form.getByLabel("곡명").fill(title);
  await form.getByRole("button", { name: "추가", exact: true }).click();
}
