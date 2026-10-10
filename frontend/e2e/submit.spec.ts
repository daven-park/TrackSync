import { expect, test } from "@playwright/test";

// A silent 16 kHz mono 16-bit PCM wav, built here so no binary fixture is committed.
function silentWav(seconds: number): Buffer {
  const sampleRate = 16_000;
  const data = Buffer.alloc(seconds * sampleRate * 2);
  const header = Buffer.alloc(44);
  header.write("RIFF", 0);
  header.writeUInt32LE(36 + data.length, 4);
  header.write("WAVEfmt ", 8);
  header.writeUInt32LE(16, 16); // fmt chunk size
  header.writeUInt16LE(1, 20); // PCM
  header.writeUInt16LE(1, 22); // mono
  header.writeUInt32LE(sampleRate, 24);
  header.writeUInt32LE(sampleRate * 2, 28); // byte rate
  header.writeUInt16LE(2, 32); // block align
  header.writeUInt16LE(16, 34); // bits per sample
  header.write("data", 36);
  header.writeUInt32LE(data.length, 40);
  return Buffer.concat([header, data]);
}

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
