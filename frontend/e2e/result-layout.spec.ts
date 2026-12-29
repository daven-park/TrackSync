import { expect, test } from "@playwright/test";

import { addTrack, finishedJob } from "./finished-job";

test.use({ permissions: ["clipboard-read", "clipboard-write"] });

test("shows the upload result cards and focuses the add form before copying a track", async ({ page }) => {
  await finishedJob(page, "result-layout");
  const area = page.getByRole("region", { name: "분석 결과" });
  await expect(area).not.toHaveClass(/grid/);
  await expect(area.getByRole("region", { name: "영상 플레이어" })).toHaveCount(0);
  await expect(area.getByRole("region", { name: "지금 재생 중" })).toHaveCount(0);
  const cards = area.getByRole("region");
  await expect(cards).toHaveCount(2);
  expect(await cards.evaluateAll((elements) => elements.map((element) => element.getAttribute("aria-label")))).toEqual([
    "유튜브 댓글용 타임스탬프",
    "트랙 목록",
  ]);

  const preview = area.getByRole("region", { name: "유튜브 댓글용 타임스탬프" }).getByLabel("댓글 미리보기");
  await expect(preview).toHaveCount(0);
  const csv = area.getByRole("button", { name: "CSV 받기" });
  await expect(csv.locator("..").locator("xpath=following-sibling::*[1]")).toHaveText("공유하기");
  await area.getByRole("button", { name: "직접 곡 추가", exact: true }).click();
  await expect(area.getByRole("form", { name: "트랙 추가" }).getByLabel("시작 시각")).toBeFocused();

  const title = `곡 ${Date.now()}`;
  await addTrack(page, "0:01", title);
  await expect(area.getByRole("listitem").filter({ hasText: title })).toBeVisible();
  await expect(area.getByRole("button", { name: "전체 복사", exact: true })).toHaveCount(1);
  await area.getByRole("button", { name: "전체 복사", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("클립보드에 복사했어요");
  await expect(preview).toContainText(`00:01 ${title}`);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(await preview.textContent());
});
