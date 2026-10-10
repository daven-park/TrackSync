import { expect, test } from "@playwright/test";

import { silentWav } from "./silent-wav";

test("uploading a wav file opens its result page", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page
    .getByLabel("파일 선택")
    .setInputFiles({ name: "silence.wav", mimeType: "audio/wav", buffer: silentWav(3) });
  await expect(page.getByText(/^silence\.wav · /)).toBeVisible();
  await page.getByRole("button", { name: "분석 시작" }).click();

  await expect(page).toHaveURL(/\/jobs\/\d+$/);
});
