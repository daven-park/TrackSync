import { expect, test } from "@playwright/test";

import { silentWav } from "./silent-wav";

test("shows the file just submitted at the top of the list", async ({ page }) => {
  // data/e2e.db keeps jobs from earlier runs, so the name is unique per run.
  const name = `history-${Date.now()}.wav`;
  await page.goto("/");
  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("파일 선택").setInputFiles({ name, mimeType: "audio/wav", buffer: silentWav(3) });
  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);

  await page.goto("/");

  const list = page.getByRole("region", { name: "최근 작업" });
  await expect(list.getByText(/^총 \d+건$/)).toBeVisible();
  // The row is a link; it is the newest, so it comes first. Whether the job has finished is not checked.
  // Exclude the full history link.
  await expect(list.getByRole("link").filter({ hasNotText: "전체 기록" }).first()).toContainText(name);
});
