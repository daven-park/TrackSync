import { expect, type Page, test } from "@playwright/test";

import { silentWav } from "./silent-wav";

// Uploads a short file and waits until its analysis is over, so the page shows the track editor.
async function finishedJob(page: Page, prefix: string) {
  // data/e2e.db keeps jobs from earlier runs, so the name is unique per run.
  const name = `${prefix}-${Date.now()}.wav`;
  await page.goto("/");
  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("파일 선택").setInputFiles({ name, mimeType: "audio/wav", buffer: silentWav(3) });
  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  await expect(page.getByRole("region", { name: "분석 결과" })).toBeVisible({ timeout: 60_000 });
}

async function addTrack(page: Page, start: string, title: string) {
  const form = page.getByRole("form", { name: "트랙 추가" });
  await form.getByLabel("시작 시각").fill(start);
  await form.getByLabel("곡명").fill(title);
  await form.getByRole("button", { name: "추가" }).click();
}

test("keeps a manually added track after a reload", async ({ page }) => {
  await finishedJob(page, "tracks-add");
  const title = `곡 ${Date.now()}`;

  await addTrack(page, "0:01", title);
  const row = page.getByRole("listitem").filter({ hasText: title });
  await expect(row).toBeVisible();
  await expect(row.getByText("00:01")).toBeVisible();

  await page.reload();
  await expect(page.getByRole("listitem").filter({ hasText: title })).toBeVisible();
});

test("edits and deletes a track", async ({ page }) => {
  await finishedJob(page, "tracks-edit");
  const title = `곡 ${Date.now()}`;
  await addTrack(page, "0:01", title);
  await expect(page.getByRole("listitem").filter({ hasText: title })).toBeVisible();

  // Only the title changes; the server keeps the start time.
  await page.getByRole("button", { name: `${title} 수정` }).click();
  const renamed = `${title} 수정됨`;
  await page.getByRole("form", { name: `${title} 편집` }).getByLabel("곡명").fill(renamed);
  await page.getByRole("button", { name: "저장" }).click();
  const row = page.getByRole("listitem").filter({ hasText: renamed });
  await expect(row).toBeVisible();
  await expect(row.getByText("00:01")).toBeVisible();

  // A start time past the end of the 3 second file is refused by the server.
  await row.getByRole("button", { name: `${renamed} 수정` }).click();
  const form = page.getByRole("form", { name: `${renamed} 편집` });
  await form.getByLabel("시작 시각").fill("0:30");
  await form.getByRole("button", { name: "저장" }).click();
  await expect(form.getByRole("alert")).toHaveText("startTime must be less than the video duration");
  await form.getByRole("button", { name: "취소" }).click();

  await page.reload();
  await page.getByRole("button", { name: `${renamed} 삭제` }).click();
  await page.getByRole("group", { name: `${renamed} 삭제 확인` }).getByRole("button", { name: "삭제" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: renamed })).toHaveCount(0);

  await page.reload();
  await expect(page.getByRole("region", { name: "분석 결과" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: renamed })).toHaveCount(0);
});
