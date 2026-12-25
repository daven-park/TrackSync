import { expect, test, type Page } from "@playwright/test";

import { isRecord } from "../src/lib/guards";
import type { YtPlayerOptions } from "../src/lib/youtube";
import { finishedJob } from "./finished-job";

type YtCall = { method: "seekTo" | "playVideo" | "getCurrentTime"; seconds?: number; allowSeekAhead?: boolean };

declare global {
  interface Window {
    __ytCalls: YtCall[];
  }
}

async function showOverlap(page: Page, durationSeconds: number | null) {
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
  await finishedJob(page, "segment-overlap");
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
        durationSeconds,
        loudness: Array.from({ length: 1200 }, (_, i) => (i * 7) % 100),
        tracks: [],
        segments: [
          { startTime: 0, endTime: 600, label: "singing", confidence: null },
          { startTime: 300, endTime: 700, label: "talk", confidence: null },
          { startTime: 650, endTime: 800, label: "bgm", confidence: null },
          { startTime: 900, endTime: 950, label: "humming", confidence: null },
        ],
      } });
    },
  );
  await page.reload();
  await expect(page.getByRole("region", { name: "영상 플레이어" }).locator("iframe")).toBeVisible();
  const timeline = page.getByRole("region", { name: "감지 구간" });
  await expect(timeline).toBeVisible();
  return timeline;
}

test("shows overlapping segments, unclassified time and seeks with the primary button", async ({ page }) => {
  const timeline = await showOverlap(page, 1200);
  await expect(timeline.locator("dl > div")).toHaveText([
    /완곡 가창\s*50%/, /짧은 허밍\/후렴\s*4%/, /대화\/소통\s*4%/, /BGM\s*13%/, /미분류\s*29%/,
  ]);
  await expect(timeline.getByText("영상 길이 기준", { exact: true })).toBeVisible();
  await expect(timeline.locator("[data-lane]")).toHaveCount(4);

  const detail = timeline.getByTestId("waveform-detail");
  const position = await detail.evaluate((element) => ({
    x: element.clientWidth * 0.75, y: element.clientHeight / 2,
  }));
  await detail.hover({ position });
  await expect(detail.getByText("완곡 가창 + 대화/소통")).toBeVisible();
  const seeks = () => page.evaluate(() => window.__ytCalls.filter((call) => call.method === "seekTo"));
  await detail.click({ button: "right", position });
  expect(await seeks()).toHaveLength(0);
  await detail.click({ button: "left", position });
  await expect.poll(seeks).toHaveLength(1);

  await page.setViewportSize({ width: 320, height: 800 });
  await expect.poll(() => page.evaluate(() =>
    document.documentElement.scrollWidth - document.documentElement.clientWidth
  )).toBeLessThanOrEqual(0);
});

test("shows dashes without a video length", async ({ page }) => {
  const timeline = await showOverlap(page, null);
  await expect(timeline.locator("dd").filter({ hasText: /^—$/ })).toHaveCount(4);
  await expect(timeline.getByText("영상 길이를 몰라 비율을 계산하지 않았어요", { exact: true })).toBeVisible();
});

test.describe("touch gestures", () => {
  test.use({ viewport: { width: 375, height: 800 }, hasTouch: true, isMobile: true });

  test("tells a touch long press from a tap and a drag", async ({ page }) => {
    const timeline = await showOverlap(page, 1200);
    const cdp = await page.context().newCDPSession(page);
    const seekCount = () => page.evaluate(() =>
      window.__ytCalls.filter((call) => call.method === "seekTo").length
    );

    async function gesture(target: "detail" | "overview", start: number, hold: number, end?: number) {
      const waveform = timeline.getByTestId(`waveform-${target}`);
      await waveform.scrollIntoViewIfNeeded();
      const box = await waveform.boundingBox();
      if (!box) throw new Error(`Missing ${target} waveform`);
      const at = (fraction: number) => [{
        x: box.x + box.width * fraction, y: box.y + box.height / 2, id: 1,
      }];
      const before = await seekCount();
      await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: at(start) });
      if (hold) await page.waitForTimeout(hold);
      if (end !== undefined) {
        for (let i = 1; i <= 10; i += 1) {
          await cdp.send("Input.dispatchTouchEvent", {
            type: "touchMove", touchPoints: at(start + (end - start) * i / 10),
          });
        }
      }
      await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      await page.waitForTimeout(1500);
      return (await seekCount()) - before;
    }

    expect(await gesture("detail", 0.5, 0)).toBe(1);
    expect(await gesture("detail", 0.5, 900)).toBe(0);
    expect(await gesture("overview", 0.05, 900)).toBe(0);
    expect(await gesture("detail", 0.2, 700, 0.6)).toBe(1);
    expect(await page.evaluate(() => window.scrollX)).toBe(0);
  });
});
