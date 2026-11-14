import { expect, test } from "@playwright/test";

import { addTrack, finishedJob } from "./finished-job";

// Reading the clipboard back needs both permissions in the browser context.
test.use({ permissions: ["clipboard-read", "clipboard-write"] });

test("copies a manually added track as a YouTube comment line", async ({ page }) => {
  await finishedJob(page, "manual-tracklist");
  const title = `곡 ${Date.now()}`;
  await addTrack(page, "0:01", title);
  await expect(page.getByRole("listitem").filter({ hasText: title })).toBeVisible();

  await page.getByRole("button", { name: "전체 복사" }).click();

  await expect(page.getByRole("status")).toHaveText("클립보드에 복사했어요");
  // The file is 3 seconds long, so the times are MM:SS.
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(`00:01 ${title}`);
});

test("copies a track's note in the exported comment", async ({ page }) => {
  await finishedJob(page, "manual-tracklist-note");
  const title = `곡 ${Date.now()}`;
  await addTrack(page, "0:01", title);
  await expect(page.getByRole("listitem").filter({ hasText: title })).toBeVisible();

  await page.getByRole("button", { name: `${title} 수정` }).click();
  const note = "감동 레전드 구간 😭";
  await page.getByRole("form", { name: `${title} 편집` }).getByLabel("메모").fill(note);
  await page.getByRole("button", { name: "저장" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: title })).toContainText(note);

  await page.getByRole("button", { name: "전체 복사" }).click();

  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(`00:01 ${title} (${note})`);
});
