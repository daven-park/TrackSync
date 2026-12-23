import { expect, test, type Locator, type Page } from "@playwright/test";

import { isRecord } from "../src/lib/guards";
import type { YtPlayerOptions } from "../src/lib/youtube";
import { STORAGE_STATE_PATH } from "./e2e-env";
import { finishedJob } from "./finished-job";

declare global {
  interface Window {
    __playbackCalls: string[];
  }
}

async function showCandidates(page: Page, errors: string[], jobUrl?: string) {
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.addInitScript(() => {
    window.__playbackCalls = [];
    window.YT = {
      PlayerState: { PLAYING: 1 },
      Player: class {
        private currentTime = 0;
        private iframe = document.createElement("iframe");
        constructor(elementId: string, private options: YtPlayerOptions) {
          const target = document.getElementById(elementId);
          if (!target) throw new Error("Missing YouTube player target");
          this.iframe.title = "YouTube offline stub";
          this.iframe.width = options.width;
          this.iframe.height = options.height;
          target.replaceWith(this.iframe);
          void Promise.resolve().then(() => options.events.onReady?.({ target: this }));
        }
        destroy() { this.iframe.remove(); }
        seekTo(seconds: number, allowSeekAhead: boolean) {
          this.currentTime = seconds;
          window.__playbackCalls.push(`seekTo(${seconds},${allowSeekAhead})`);
        }
        pauseVideo() {
          window.__playbackCalls.push("pauseVideo");
          this.options.events.onStateChange?.({ data: 2 });
        }
        playVideo() {
          window.__playbackCalls.push("playVideo");
          this.options.events.onStateChange?.({ data: 1 });
        }
        getCurrentTime() { return this.currentTime; }
      },
    };
  });

  if (!jobUrl) await finishedJob(page, "result-playback-toggle");
  const url = jobUrl ?? page.url();
  const jobId = url.split("/").pop();
  await page.route(
    (request) => request.port === "8000" && request.pathname === `/timeline/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body: unknown = await real.json();
      if (!isRecord(body)) throw new Error("Expected a timeline object");
      await route.fulfill({ response: real, json: {
        ...body,
        platform: "youtube",
        sourceUrl: "https://www.youtube.com/watch?v=stubbed",
        durationSeconds: 121 * 30,
        tracks: Array.from({ length: 121 }, (_, i) => ({
          id: i + 1, startTime: i * 30, endTime: (i + 1) * 30,
          title: null, artist: null, kind: "song", method: "segment",
          confidence: (7 + i % 15) / 100,
          note: i === 0 ? "가창 구간과 곡명을 다시 확인해 주세요. ".repeat(8) : null,
        })),
      } });
    },
  );
  await page.goto(url);
  const list = page.getByRole("region", { name: "트랙 목록" });
  const controls = list.locator('[role="button"]');
  await expect(controls).toHaveCount(121);
  await expect(controls.first()).toHaveAccessibleName("제목 없음 재생");
  return controls;
}

async function expectPlaying(control: Locator) {
  await expect(control).toHaveAccessibleName("제목 없음 일시정지");
  await expect(control.getByText("재생 중", { exact: true })).toBeVisible();
}

test("toggles a candidate between play, pause and resume", async ({ page }) => {
  const errors: string[] = [];
  const controls = await showCandidates(page, errors);
  const summary = page.getByRole("region", { name: "후보 안내" });
  await expect(summary).toContainText("가창 후보 121개 · 곡명 미확인 121개");
  await expect(summary).toContainText("곡명은 트랙의 수정 버튼(연필)을 눌러 직접 입력해요.");
  await expect(summary).toContainText("곡명이 없는 트랙은 댓글 복사와 TXT에서 빠져요. CSV에는 모두 들어가요.");
  await expect(controls.getByText("곡명 미확인", { exact: true })).toHaveCount(121);
  const first = controls.first();
  const second = controls.nth(1);
  const calls = () => page.evaluate(() => window.__playbackCalls);
  const start = ["seekTo(0,true)", "playVideo"];
  await first.click();
  await expectPlaying(first);
  expect(await calls()).toEqual(start);
  await first.click();
  await expect(first).toHaveAccessibleName("제목 없음 이어서 재생");
  await expect(first.getByText("일시정지됨")).toBeVisible();
  expect(await calls()).toEqual([...start, "pauseVideo"]);
  await first.click();
  await expectPlaying(first);
  const resumed = [...start, "pauseVideo", "playVideo"];
  expect(await calls()).toEqual(resumed);

  await expect(second).toHaveAccessibleName("제목 없음 재생");
  await second.press("Space");
  await expectPlaying(second);
  await expect(first).toHaveAccessibleName("제목 없음 재생");
  const switched = [...resumed, "seekTo(30,true)", "playVideo"];
  expect(await calls()).toEqual(switched);
  await second.press("Enter");
  await expect(second).toHaveAccessibleName("제목 없음 이어서 재생");
  await expect(second.getByText("일시정지됨")).toBeVisible();
  expect(await calls()).toEqual([...switched, "pauseVideo"]);
  expect(errors).toEqual([]);
});

test("stills the equalizer for reduced motion and shows pause on touch", async ({ page, browser }) => {
  const errors: string[] = [];
  await page.emulateMedia({ reducedMotion: "reduce" });
  const first = (await showCandidates(page, errors)).first();
  await first.click();
  await expectPlaying(first);
  await page.mouse.move(0, 0);
  const bars = first.getByTestId("equalizer").locator("span");
  await expect(bars.first()).toBeVisible();
  expect(await bars.evaluateAll((els) => els.map((el) => getComputedStyle(el).animationName)))
    .toEqual(["none", "none", "none"]);

  const mobile = await browser.newContext({
    storageState: STORAGE_STATE_PATH,
    hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 },
  });
  try {
    const touch = await mobile.newPage();
    const control = (await showCandidates(touch, errors, page.url())).first();
    await control.tap();
    await expectPlaying(control);
    await control.blur();
    await expect(control.locator("svg.lucide-pause")).toBeVisible();
    await expect(control.getByTestId("equalizer")).toBeHidden();
    expect(errors).toEqual([]);
  } finally {
    await mobile.close();
  }
});
