import { expect, test, type Locator, type Page } from "@playwright/test";

import { isRecord } from "../src/lib/guards";
import type { YtPlayerOptions } from "../src/lib/youtube";
import { finishedJob } from "./finished-job";

const sourceTitle = "공백없는긴방송제목TrackSyncLive".repeat(12);

async function showCandidates(page: Page) {
  await page.addInitScript(() => {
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
        seekTo(seconds: number) {
          this.currentTime = seconds;
        }
        pauseVideo() {
          this.options.events.onStateChange?.({ data: 2 });
        }
        playVideo() {
          this.options.events.onStateChange?.({ data: 1 });
        }
        getCurrentTime() { return this.currentTime; }
      },
    };
  });

  await finishedJob(page, "result-layout-widths");
  const url = page.url();
  const jobId = url.split("/").pop();
  await page.route(
    (request) => request.port === "8000" && request.pathname === `/timeline/${jobId}`,
    async (route) => {
      const real = await route.fetch();
      const body: unknown = await real.json();
      if (!isRecord(body)) throw new Error("Expected a timeline object");
      await route.fulfill({ response: real, json: {
        ...body,
        sourceTitle,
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
}

async function rightEdge(locator: Locator) {
  const box = await locator.boundingBox();
  if (!box) throw new Error(`Missing layout box for ${locator}`);
  return box.x + box.width;
}

test("fits 121 candidates at every width in both themes", async ({ page }) => {
  test.setTimeout(120_000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await showCandidates(page);
  const cards = page.getByRole("region", { name: "트랙 목록" }).getByRole("listitem");
  await expect(cards).toHaveCount(121);
  const title = page.locator("h1").filter({ hasText: sourceTitle });
  await expect(title).toHaveText(sourceTitle);
  await page.evaluate(() => document.fonts.ready.then(() => undefined));

  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
      await test.step(`${colorScheme} ${width}px`, async () => {
        await page.setViewportSize({ width, height: 900 });
        await expect(page.getByRole("region", { name: "후보 안내" })).toBeVisible();
        await expect(title).toBeVisible();
        for (const element of [page.locator("html"), title]) {
          const overflow = await element.evaluate((el) => el.scrollWidth - el.clientWidth);
          expect(overflow, element.toString()).toBeLessThanOrEqual(0);
        }
        for (const card of [cards.first(), cards.last()]) {
          const edge = await rightEdge(card);
          for (const name of ["제목 없음 수정", "제목 없음 삭제"]) {
            const button = card.getByRole("button", { name, exact: true });
            expect(await rightEdge(button), button.toString()).toBeLessThanOrEqual(edge);
          }
        }
      });
    }
  }
  expect(errors).toEqual([]);
});
