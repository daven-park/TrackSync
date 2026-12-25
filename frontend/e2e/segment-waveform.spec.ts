import { expect, test } from "@playwright/test";

import { isRecord } from "../src/lib/guards";
import { overviewBarCount } from "../src/lib/waveform";
import type { YtPlayerOptions } from "../src/lib/youtube";
import { finishedJob } from "./finished-job";

type YtCall = { method: "seekTo" | "playVideo" | "getCurrentTime"; seconds?: number; allowSeekAhead?: boolean };

declare global {
  interface Window {
    __ytCalls: YtCall[];
  }
}

test("explores the loudness waveform, zoom and track markers", async ({ page }) => {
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
  await finishedJob(page, "segment-waveform");
  const jobId = page.url().split("/").pop();
  await page.route(
    (url) => url.port === "8000" && url.pathname === `/timeline/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body: unknown = await real.json();
      if (!isRecord(body)) throw new Error("Expected a timeline object");
      expect(body.loudness).toEqual([0, 0, 0]);
      await route.fulfill({ response: real, json: {
        ...body,
        platform: "youtube",
        sourceUrl: "https://www.youtube.com/watch?v=stubbed",
        durationSeconds: 1200,
        loudness: Array.from({ length: 1200 }, (_, i) => (i * 7) % 100),
        tracks: [{
          id: 1, startTime: 300, endTime: 600, title: "사건의 지평선", artist: "윤하",
          note: null, confidence: null, kind: "song", method: "manual",
        }],
        segments: [
          { startTime: 0, endTime: 600, label: "singing", confidence: null },
          { startTime: 600, endTime: 900, label: "talk", confidence: null },
          { startTime: 900, endTime: 1000, label: "humming", confidence: null },
          { startTime: 1000, endTime: 1200, label: "bgm", confidence: null },
        ],
      } });
    },
  );
  await page.reload();
  await expect(page.getByRole("region", { name: "영상 플레이어" }).locator("iframe")).toBeVisible();
  const timeline = page.getByRole("region", { name: "감지 구간" });
  await expect(timeline).toBeVisible();
  const overview = timeline.getByRole("img", { name: "전체 음량 파형" });
  await expect(overview).toBeVisible();
  await expect(timeline.getByRole("img", { name: "상세 음량 파형" })).toBeVisible();
  const width = await timeline.getByTestId("waveform-overview").evaluate((element) => Math.round(element.getBoundingClientRect().width));
  await expect(overview.locator("rect")).toHaveCount(overviewBarCount(width));
  await timeline.getByRole("button", { name: "확대" }).click();
  await expect(timeline.getByText("5분", { exact: true })).toBeVisible();
  await expect(timeline.getByTestId("waveform-detail").locator("xpath=following-sibling::div[1]").locator("span").last()).toHaveText("07:30");
  await timeline.getByRole("button", { name: "축소" }).click();
  await expect(timeline.getByText("10분", { exact: true })).toBeVisible();
  await timeline.getByRole("button", { name: "사건의 지평선 05:00", exact: true }).click();
  await expect.poll(() => page.evaluate(() => window.__ytCalls.some((call) => call.method === "seekTo" && call.seconds === 300))).toBe(true);
});

test("scrubs, seeks from the overview and markers without extra player calls", async ({ page }) => {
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
  await finishedJob(page, "segment-waveform");
  const jobId = page.url().split("/").pop();
  await page.route(
    (url) => url.port === "8000" && url.pathname === `/timeline/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body: unknown = await real.json();
      if (!isRecord(body)) throw new Error("Expected a timeline object");
      expect(body.loudness).toEqual([0, 0, 0]);
      await route.fulfill({ response: real, json: {
        ...body,
        platform: "youtube",
        sourceUrl: "https://www.youtube.com/watch?v=stubbed",
        durationSeconds: 3600,
        loudness: Array.from({ length: 3600 }, (_, i) => i % 100),
        tracks: [{
          id: 1, startTime: 300, endTime: 600, title: "사건의 지평선", artist: "윤하",
          note: null, confidence: null, kind: "song", method: "manual",
        }],
        segments: [
          { startTime: 0, endTime: 600, label: "singing", confidence: null },
          { startTime: 600, endTime: 900, label: "talk", confidence: null },
          { startTime: 900, endTime: 1000, label: "humming", confidence: null },
          { startTime: 1000, endTime: 3600, label: "bgm", confidence: null },
        ],
      } });
    },
  );
  await page.reload();
  await expect(page.getByRole("region", { name: "영상 플레이어" }).locator("iframe")).toBeVisible();
  const timeline = page.getByRole("region", { name: "감지 구간" });
  await expect(timeline).toBeVisible();
  const seekCalls = () => page.evaluate(() => window.__ytCalls.filter((call) => call.method === "seekTo"));
  await expect(page.locator("audio, video")).toHaveCount(0);
  const detail = timeline.getByTestId("waveform-detail");
  await detail.scrollIntoViewIfNeeded();
  const box = await detail.boundingBox();
  if (!box) throw new Error("Expected a visible detail waveform");
  const y = box.y + box.height / 2;
  await page.mouse.move(box.x + box.width / 4, y);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.75, y, { steps: 8 });
  expect(await seekCalls()).toHaveLength(0);
  await page.mouse.up();
  await expect.poll(seekCalls).toHaveLength(1);

  await timeline.getByTestId("waveform-overview").click();
  await expect.poll(seekCalls).toHaveLength(2);
  await timeline.getByRole("button", { name: "사건의 지평선 00:05:00", exact: true }).click();
  await expect.poll(seekCalls).toHaveLength(3);
  expect((await seekCalls())[2].seconds).toBe(300);
  await expect(page.locator("audio, video")).toHaveCount(0);
});
