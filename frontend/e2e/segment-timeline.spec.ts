import { expect, test } from "@playwright/test";

import { isRecord } from "../src/lib/guards";
import type { YtPlayerOptions } from "../src/lib/youtube";
import { finishedJob } from "./finished-job";

type YtCall = { method: "seekTo" | "playVideo" | "getCurrentTime"; seconds?: number; allowSeekAhead?: boolean };

declare global {
  interface Window {
    __ytCalls: YtCall[];
  }
}

test("seeks the player from the segment timeline and shows the measured shares", async ({ page }) => {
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
  await finishedJob(page, "segment-timeline");
  const jobId = page.url().split("/").pop();
  await page.route(
    (url) => url.port === "8000" && url.pathname === `/timeline/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body: unknown = await real.json();
      if (!isRecord(body)) throw new Error("Expected a timeline object");
      await route.fulfill({ response: real, json: {
        ...body,
        loudness: null,
        platform: "youtube",
        sourceUrl: "https://www.youtube.com/watch?v=stubbed",
        durationSeconds: 1200,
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
  await expect(timeline.locator("dl > div")).toHaveText([
    /완곡 가창\s*50%/, /짧은 허밍\/후렴\s*8%/, /대화\/소통\s*25%/, /BGM\s*17%/,
  ]);
  await expect(timeline.getByTestId("segment-bar")).toBeVisible();
  await expect(timeline.getByRole("img", { name: /음량 파형/ })).toHaveCount(0);
  await timeline.getByTestId("segment-bar").click();
  await expect.poll(() => page.evaluate(() => window.__ytCalls.some((call) => call.method === "seekTo"))).toBe(true);
  const seek = await page.evaluate(() => window.__ytCalls.find((call) => call.method === "seekTo"));
  expect(seek?.seconds).toBeGreaterThanOrEqual(570);
  expect(seek?.seconds).toBeLessThanOrEqual(630);
});
