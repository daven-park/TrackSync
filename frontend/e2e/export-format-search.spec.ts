import { expect, test } from "@playwright/test";

import { addTrack, finishedJob } from "./finished-job";

test("changes the comment format and searches tracks", async ({ page }) => {
  await finishedJob(page, "export-format-search");
  const tracks = page.getByRole("region", { name: "트랙 목록" });
  await addTrack(page, "00:00", "Hype Boy");
  await expect(tracks.getByText("Hype Boy", { exact: true })).toBeVisible();
  await addTrack(page, "00:01", "Sparks");

  await expect(tracks.getByRole("listitem")).toHaveCount(2);
  await page.getByRole("combobox", { name: "댓글 형식" }).selectOption({ label: "[00:00] 가수 - 제목" });
  const preview = page.locator('pre[aria-label="댓글 미리보기"]');
  await expect(preview).toHaveText(/^\[/);

  await page.getByRole("searchbox", { name: "트랙 검색" }).fill("sparks");
  await expect(tracks.getByRole("listitem")).toHaveCount(1);
  await expect(tracks.getByRole("listitem")).toContainText("Sparks");
});
