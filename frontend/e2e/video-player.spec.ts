import { mkdir } from "node:fs/promises";

import { expect, test } from "@playwright/test";

import { isRecord } from "../src/lib/guards";
import type { YtPlayerOptions } from "../src/lib/youtube";
import { addTrack, finishedJob } from "./finished-job";

type YtCall = { method: "seekTo" | "playVideo" | "getCurrentTime"; seconds?: number; allowSeekAhead?: boolean };

declare global {
  interface Window {
    __ytCalls: YtCall[];
  }
}

test("shows a youtube player and seeks it when a track row is clicked", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
  await page.addInitScript(() => {
    window.__ytCalls = [];
    window.YT = {
      PlayerState: { PLAYING: 1 },
      Player: class {
        private currentTime = 0;
        private iframe: HTMLIFrameElement;
        constructor(elementId: string, private options: YtPlayerOptions) {
          const target = document.getElementById(elementId);
          if (!target) throw new Error("Missing YouTube player target");
          this.iframe = document.createElement("iframe");
          this.iframe.title = "YouTube offline stub";
          this.iframe.width = options.width;
          this.iframe.height = options.height;
          this.iframe.style.border = "0";
          this.iframe.style.display = "block";
          this.iframe.srcdoc = '<html lang="en"><body style="margin:0;height:100vh;display:grid;place-items:center;background:#171717;color:white;font:14px sans-serif">YouTube player stub — no network</body></html>';
          target.replaceWith(this.iframe);
          void Promise.resolve().then(() => options.events.onReady?.({ target: this }));
        }
        destroy() { this.iframe.remove(); }
        seekTo(seconds: number, allowSeekAhead: boolean) {
          this.currentTime = seconds;
          window.__ytCalls.push({ method: "seekTo", seconds, allowSeekAhead });
        }
        pauseVideo() { this.options.events.onStateChange?.({ data: 2 }); }
        playVideo() {
          window.__ytCalls.push({ method: "playVideo" });
          this.options.events.onStateChange?.({ data: 1 });
        }
        getCurrentTime() {
          window.__ytCalls.push({ method: "getCurrentTime" });
          return this.currentTime;
        }
      },
    };
  });
  await finishedJob(page, "video-player");
  await addTrack(page, "0:01", "사건의 지평선");
  await expect(page.getByText("사건의 지평선", { exact: true })).toBeVisible();
  const jobId = page.url().split("/").pop();
  await page.route(
    (url) => url.port === "8000" && url.pathname === `/timeline/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body: unknown = await real.json();
      if (!isRecord(body)) throw new Error("Expected a timeline object");
      await route.fulfill({ response: real, json: { ...body, platform: "youtube", sourceUrl: "https://www.youtube.com/watch?v=stubbed" } });
    },
  );
  await page.reload();
  await expect(page.getByRole("region", { name: "영상 플레이어" })).toBeVisible();
  await expect(page.getByText("재생 중", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "사건의 지평선 재생" }).click();
  await expect.poll(() => page.evaluate(() => window.__ytCalls)).toContainEqual({ method: "seekTo", seconds: 1, allowSeekAhead: true });
  expect(await page.evaluate(() => window.__ytCalls)).toContainEqual({ method: "playVideo" });
  await expect(page.getByText("재생 중", { exact: true })).toBeVisible();
  const nowPlaying = page.getByRole("region", { name: "지금 재생 중" });
  await expect(nowPlaying).toContainText("NOW PLAYING");
  await expect(nowPlaying).toContainText("사건의 지평선");

  await mkdir("/tmp/setlister-029", { recursive: true });
  for (const state of [
    { name: "light", colorScheme: "light", width: 1280 },
    { name: "dark", colorScheme: "dark", width: 1280 },
    { name: "mobile-light", colorScheme: "light", width: 375 },
    { name: "mobile-dark", colorScheme: "dark", width: 375 },
  ] as const) {
    await page.emulateMedia({ colorScheme: state.colorScheme });
    await page.setViewportSize({ width: state.width, height: 900 });
    const player = page.getByRole("region", { name: "영상 플레이어" });
    const box = await player.boundingBox();
    const iframe = await player.locator("iframe").boundingBox();
    if (!box || !iframe) throw new Error("Player dimensions unavailable");
    expect(box.width / box.height).toBeCloseTo(16 / 9, 1);
    expect(iframe.width).toBeCloseTo(box.width, 0);
    expect(iframe.height).toBeCloseTo(box.height, 0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: `/tmp/setlister-029/${state.name}.png`, fullPage: true });
  }
  expect(errors).toEqual([]);
});

test("shows no video player for an upload job", async ({ page }) => {
  await finishedJob(page, "video-player-upload");
  await expect(page.getByRole("region", { name: "영상 플레이어" })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "분석 결과" })).not.toHaveClass(/lg:grid-cols/);
  await expect(page.getByRole("region", { name: "지금 재생 중" })).toHaveCount(0);
  await mkdir("/tmp/setlister-029", { recursive: true });
  await page.setViewportSize({ width: 375, height: 900 });
  await page.emulateMedia({ colorScheme: "light" });
  await page.screenshot({ path: "/tmp/setlister-029/upload-mobile-light.png", fullPage: true });
});
