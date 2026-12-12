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

test("copies and edits a chapter alongside songs", async ({ page }) => {
  await finishedJob(page, "manual-chapter");
  const title = `노래 ${Date.now()}`;
  await addTrack(page, "0:01", title);
  await expect(page.getByRole("listitem").filter({ hasText: title })).toBeVisible();
  await page.getByRole("button", { name: "챕터 추가", exact: true }).click();
  const form = page.getByRole("form", { name: "챕터 추가" });
  await expect(form.getByLabel("아티스트")).toHaveCount(0);
  await form.getByLabel("시작 시각").fill("0:00");
  await form.getByLabel("챕터 제목").fill("오프닝");
  await form.getByRole("button", { name: "추가", exact: true }).click();
  await expect(page.getByRole("listitem").first()).toContainText("🎙️ 오프닝");

  await page.reload();
  await page.getByRole("button", { name: "오프닝 수정", exact: true }).click();
  const edit = page.getByRole("form", { name: "오프닝 편집" });
  await expect(edit.getByLabel("아티스트")).toHaveCount(0);
  await edit.getByLabel("챕터 제목").fill("라이브 시작");
  await edit.getByLabel("메모").fill("환영합니다");
  await edit.getByRole("button", { name: "저장" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("🎙️ 라이브 시작");
  await expect(page.getByRole("region", { name: "작업 요약" })).toContainText("총 1곡");
  await page.getByRole("button", { name: "전체 복사", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("클립보드에 복사했어요");
  const clipboard = await page.evaluate(() => navigator.clipboard.readText());
  expect(clipboard.replaceAll("\r\n", "\n")).toBe(`00:00 🎙️ 라이브 시작 (환영합니다)\n00:01 ${title}`);

  await page.getByRole("button", { name: "라이브 시작 삭제", exact: true }).click();
  await page.getByRole("group", { name: "라이브 시작 삭제 확인" }).getByRole("button", { name: "삭제", exact: true }).click();
  await expect(page.getByRole("listitem")).toHaveCount(1);
  await page.reload();
  await expect(page.getByRole("listitem").filter({ hasText: "라이브 시작" })).toHaveCount(0);
  await expect(page.getByRole("listitem").filter({ hasText: title })).toBeVisible();
});
