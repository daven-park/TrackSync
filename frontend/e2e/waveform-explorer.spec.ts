import { expect, test } from "@playwright/test";

for (const width of [1280, 375]) {
  test(`waveform navigation and isolated track scrolling at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.route("https://*.mzstatic.com/**", route => route.fulfill({
      contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><circle cx="50" cy="50" r="48" fill="teal"/></svg>',
    }));
    await page.route("http://localhost:8000/jobs/129", route => route.fulfill({ json: {
      status: "done", progressText: "완료", progress: null, steps: [], updatedAt: "2026-12-26T00:00:00Z",
    } }));
    await page.route("http://localhost:8000/timeline/129", route => route.fulfill({ json: {
      platform: "upload", sourceTitle: "라이브 세션", sourceUrl: null, thumbnailUrl: null, channelName: null,
      durationSeconds: 1200, loudness: Array.from({ length: 1200 }, (_, i) => 20 + (i * 17) % 60),
      segments: [{ startTime: 0, endTime: 1200, label: "singing", confidence: null }],
      tracks: Array.from({ length: 30 }, (_, i) => ({
        id: i + 1, startTime: 40 * i, endTime: 40 * (i + 1), title: "Event Horizon", artist: "Younha",
        kind: "song", method: "manual", note: null, confidence: null,
      })),
    } }));
    await page.goto("/jobs/129");
    const panel = page.getByRole("region", { name: "감지 구간" });
    const previous = panel.getByRole("button", { name: "이전 구간" });
    await expect(previous).toBeDisabled();
    await panel.getByRole("button", { name: "다음 구간" }).click();
    await expect(panel).toContainText("05:00 – 15:00");
    await previous.click();
    await expect(panel).toContainText("00:00 – 10:00");
    await panel.evaluate(el => el.scrollIntoView({ block: "center" }));
    for (const name of ["overview", "detail"]) {
      const wave = panel.getByTestId(`waveform-${name}`);
      const size = await wave.evaluate(el => el.clientWidth);
      for (const x of [4, size / 2, size - 4]) {
        await wave.hover({ position: { x, y: 20 } });
        await expect(wave.locator("img")).toHaveJSProperty("naturalWidth", 100);
        const bar = wave.locator("rect[data-hovered]");
        await expect(bar).toHaveCSS("stroke-width", "1.5px");
        await expect(bar).toHaveCSS("transform", /matrix\(1.18,/);
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      }
    }
    await panel.screenshot({ path: test.info().outputPath(`wave-${width}.png`) });
    const list = page.getByRole("region", { name: "트랙 목록" }).getByRole("list");
    await list.evaluate(el => el.scrollIntoView({ block: "center" }));
    await list.hover();
    const scrollY = () => page.evaluate(() => window.scrollY);
    const before = await scrollY();
    await page.mouse.wheel(0, 300);
    await expect.poll(() => list.evaluate(el => el.scrollTop)).toBeGreaterThan(0);
    await list.evaluate(el => { el.scrollTop = el.scrollHeight; });
    await page.mouse.wheel(0, 300);
    await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    expect(await scrollY()).toBe(before);
    await page.mouse.move(width - 3, 300);
    await page.mouse.wheel(0, -300);
    await expect.poll(scrollY).toBeLessThan(before);
  });
}
