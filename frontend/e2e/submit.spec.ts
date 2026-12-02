import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";

import { expect, test } from "@playwright/test";

import type { YtPlayerOptions } from "../src/lib/youtube";
import { addTrack } from "./finished-job";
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

test("linked file upload plays the submitted YouTube video", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.addInitScript(() => {
    window.YT = {
      PlayerState: { PLAYING: 1 },
      Player: class {
        private iframe = document.createElement("iframe");
        private currentTime = 0;

        constructor(elementId: string, options: YtPlayerOptions) {
          const target = document.getElementById(elementId);
          if (!target) throw new Error("Missing player target");
          this.iframe.title = "YouTube offline stub";
          this.iframe.width = options.width;
          this.iframe.height = options.height;
          this.iframe.dataset.videoId = options.videoId;
          this.iframe.srcdoc = "<p>YouTube player stub</p>";
          target.replaceWith(this.iframe);
          queueMicrotask(() => options.events.onReady?.({ target: this }));
        }

        seekTo(seconds: number) {
          this.currentTime = seconds;
          this.iframe.dataset.seekSeconds = String(seconds);
        }

        playVideo() {
          this.iframe.dataset.playing = "true";
        }

        getCurrentTime() {
          return this.currentTime;
        }

        destroy() {
          this.iframe.remove();
        }
      },
    };
  });
  await page.goto("/");
  await page.getByRole("tab", { name: "파일 업로드" }).click();
  await page.getByLabel("YouTube 재생 링크 (선택)").fill("https://youtu.be/YXcQtsZGdYc?t=60");
  await page
    .getByLabel("파일 선택")
    .setInputFiles({ name: "linked-replay.wav", mimeType: "audio/wav", buffer: silentWav(3) });

  const screenshots = resolve("..", ".agent-reports", "073-screenshots");
  await mkdir(screenshots, { recursive: true });
  await page.setViewportSize({ width: 375, height: 900 });
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.getByText("결과에서 영상을 재생하려면", { exact: false })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: resolve(screenshots, "upload-mobile-light.png"), fullPage: true });

  await page.getByRole("button", { name: "분석 시작" }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  const player = page.getByRole("region", { name: "영상 플레이어" });
  const iframe = player.locator("iframe");
  await expect(iframe).toHaveAttribute("data-video-id", "YXcQtsZGdYc", { timeout: 20_000 });
  await addTrack(page, "0:01", "연결 검증");
  await page.getByRole("button", { name: "연결 검증 재생" }).click();
  await expect(iframe).toHaveAttribute("data-seek-seconds", "1");
  await expect(iframe).toHaveAttribute("data-playing", "true");

  for (const { name, width, colorScheme } of [
    { name: "result-light", width: 1280, colorScheme: "light" },
    { name: "result-dark", width: 1280, colorScheme: "dark" },
    { name: "result-mobile-dark", width: 375, colorScheme: "dark" },
  ] as const) {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ colorScheme });
    await expect(iframe).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: resolve(screenshots, name + ".png"), fullPage: true });
  }
  expect(errors).toEqual([]);
});
