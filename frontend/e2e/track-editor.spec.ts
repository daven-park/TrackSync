import { expect, test } from "@playwright/test";

import { addTrack, finishedJob } from "./finished-job";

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

  // A start time past the end of the 3 second file is refused by the server, and the page says so in Korean.
  await row.getByRole("button", { name: `${renamed} 수정` }).click();
  const form = page.getByRole("form", { name: `${renamed} 편집` });
  await form.getByLabel("시작 시각").fill("0:30");
  await form.getByRole("button", { name: "저장" }).click();
  await expect(form.getByRole("alert")).toHaveText("시작 시각이 영상 길이를 넘어요");
  await form.getByRole("button", { name: "취소" }).click();

  await page.reload();
  await page.getByRole("button", { name: `${renamed} 삭제` }).click();
  await page.getByRole("group", { name: `${renamed} 삭제 확인` }).getByRole("button", { name: "삭제" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: renamed })).toHaveCount(0);

  await page.reload();
  await expect(page.getByRole("region", { name: "분석 결과" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: renamed })).toHaveCount(0);
});
