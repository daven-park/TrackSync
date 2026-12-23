import { expect, test } from "@playwright/test";

import { silentWav } from "./silent-wav";

test("shows the new home and opens a job from its row", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  const name = `home-${Date.now()}.wav`;
  await page.goto("/");

  await expect(page.getByRole("heading", {
    level: 1,
    name: "유튜브 라이브 다시보기에서 부른 곡의 타임라인을 자동으로 정리하세요",
    exact: true,
  })).toBeVisible();
  await expect(page.getByRole("region", { name: "분석 모델" }).getByRole("radio", { name: /Pro/ })).toBeDisabled();

  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("파일 선택").setInputFiles({ name, mimeType: "audio/wav", buffer: silentWav(3) });
  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  const resultUrl = page.url();

  await page.goto("/");
  const row = page.getByRole("region", { name: "최근 작업" }).getByRole("link").filter({ hasText: name });
  const cue = row.getByText("결과 보기 →");
  const containerWidth = () => row.evaluate((el) => {
    const card = el.parentElement?.parentElement;
    if (!card?.classList.contains("@container")) throw new Error("job list card is not the @container");
    return card.clientWidth;
  });

  await expect(row).toBeVisible();
  const narrow = await containerWidth();
  expect(narrow).toBeGreaterThanOrEqual(384);
  expect(narrow).toBeLessThan(1024);
  await expect(cue).toHaveCount(1);
  await expect(cue).toBeHidden();

  await page.setViewportSize({ width: 1440, height: 900 });
  await expect.poll(containerWidth).toBeGreaterThanOrEqual(1024);
  await expect(row).toBeVisible();
  await expect(cue).toBeVisible();
  await row.click();
  await expect(page).toHaveURL(resultUrl);
});
