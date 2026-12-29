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
      platform: width === 1280 ? "youtube" : "upload", sourceTitle: "라이브 세션",
      sourceUrl: width === 1280 ? "https://www.youtube.com/watch?v=stubbed" : null, thumbnailUrl: null, channelName: null,
      durationSeconds: 1200, loudness: Array.from({ length: 1200 }, (_, i) => i < 20 || i > 570 ? 100 : 20 + (i * 17) % 60),
      segments: [{ startTime: 0, endTime: 1200, label: "singing", confidence: null }],
      tracks: Array.from({ length: 30 }, (_, i) => ({
        id: i + 1, startTime: 40 * i, endTime: 40 * (i + 1), title: "Event Horizon", artist: "Younha",
        kind: "song", method: "manual", note: null, confidence: null,
      })),
    } }));
    await page.route("https://www.youtube.com/**", route => route.fulfill({ contentType: "application/javascript", body: "" }));
    await page.goto("/jobs/129");
    const panel = page.getByRole("region", { name: "감지 구간" });
    const side = page.getByRole("region", { name: "분석 결과" }).locator(":scope > div").last();
    const csv = await side.getByRole("button", { name: "CSV 받기" }).boundingBox();
    const share = await side.getByRole("button", { name: "공유하기" }).boundingBox();
    expect(share!.y).toBe(csv!.y);
    expect(share!.x).toBeGreaterThan(csv!.x);
    const sideTop = () => side.evaluate(el => el.scrollTop);
    if (width === 1280) {
      const player = page.getByRole("region", { name: "영상 플레이어" });
      await player.evaluate(el => el.scrollIntoView({ block: "start" }));
      await player.hover({ position: { x: 8, y: 16 } });
      const top = () => player.evaluate(el => el.getBoundingClientRect().top);
      const initial = await top();
      await page.mouse.wheel(0, 100);
      await expect.poll(top).toBeLessThanOrEqual(initial - 99);
      expect(await sideTop()).toBe(0);
      await panel.getByRole("heading", { name: "감지 구간" }).hover();
      const afterVideo = await top();
      await page.mouse.wheel(0, 100);
      await expect.poll(top).toBeLessThanOrEqual(afterVideo - 99);
      expect(await sideTop()).toBe(0);
    }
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
        const bounds = await bar.boundingBox();
        const frame = await wave.boundingBox();
        if (name === "overview") {
          const tip = await wave.getByTestId("overview-focus").boundingBox();
          const centre = bounds!.x + bounds!.width / 2;
          expect(Math.abs(tip!.x + tip!.width / 2 - centre)).toBeLessThan(0.5);
          expect(Math.abs(frame!.x + x - centre)).toBeLessThanOrEqual(4);
        }
        expect(bounds!.y).toBeGreaterThan(frame!.y + 1);
        expect(bounds!.y + bounds!.height).toBeLessThan(frame!.y + frame!.height - 1);
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      }
    }
    const scrollY = () => page.evaluate(() => window.scrollY);
    const atWave = await scrollY();
    await page.mouse.wheel(24, 12);
    await expect(panel).toContainText("05:00 – 15:00");
    await page.mouse.wheel(0, 1);
    await expect(panel).toContainText("10:00 – 20:00");
    await page.mouse.wheel(0, 100);
    await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    expect(await scrollY()).toBe(atWave);
    await page.mouse.wheel(0, -1);
    await expect(panel).toContainText("05:00 – 15:00");
    await page.mouse.wheel(0, -120);
    await expect(panel).toContainText("00:00 – 10:00");
    await panel.screenshot({ path: test.info().outputPath(`wave-${width}.png`) });
    const overview = panel.getByTestId("waveform-overview");
    const selection = panel.getByTestId("overview-window");
    const bounds = (await overview.boundingBox())!;
    const x = (ratio: number) => Math.round(bounds.x + bounds.width * ratio);
    const y = Math.round(bounds.y + bounds.height * 0.6);
    const checkCentre = async (ratio: number) => {
      await expect.poll(async () => {
        const box = (await selection.boundingBox())!;
        return Math.abs(box.x + box.width / 2 - x(ratio));
      }).toBeLessThan(1);
    };
    await page.mouse.click(x(0.39), y);
    await checkCentre(0.39);
    for (const [from, to] of [[0.9, 0.55], [0.4, 0.65]]) {
      await page.mouse.move(x(from), y);
      await page.mouse.down();
      await page.mouse.move(x(to), y, { steps: 5 });
      await checkCentre(to);
      await page.mouse.up();
      await checkCentre(to);
    }
    await page.mouse.click(x(0.99), y);
    await checkCentre(0.75);
    await page.mouse.click(x(0.01), y);
    await checkCentre(0.25);

    const checkRange = async (start: number, end: number) => {
      const svg = (await overview.locator("svg[data-waveform]").boundingBox())!;
      const line = (await overview.getByTestId("overview-range-line").boundingBox())!;
      expect(Math.abs(line.x - (svg.x + start * svg.width))).toBeLessThan(0.5);
      expect(Math.abs(line.x + line.width - (svg.x + end * svg.width))).toBeLessThan(0.5);
      const connector = (await overview.getByTestId("overview-connector").boundingBox())!;
      const lanes = (await panel.getByTestId("segment-lanes").boundingBox())!;
      expect(connector.x).toBe(lanes.x);
      expect(connector.width).toBe(lanes.width);
      expect(connector.y).toBe(line.y + line.height);
      expect(connector.y + connector.height).toBe(lanes.y);
    };
    await checkRange(0, 0.5);
    await panel.getByRole("button", { name: "다음 구간" }).click();
    await checkRange(0.25, 0.75);
    await panel.getByRole("button", { name: "확대" }).click();
    await checkRange(0.375, 0.625);
    await panel.screenshot({ path: test.info().outputPath(`range-${width}.png`) });
    await panel.getByRole("button", { name: "축소" }).click();
    await panel.getByRole("button", { name: "다음 구간" }).click();
    await checkRange(0.5, 1);
    await panel.getByRole("button", { name: "축소" }).click();
    await expect(selection).toHaveCount(0);

    const list = page.getByRole("region", { name: "트랙 목록" }).getByRole("list");
    await list.evaluate(el => el.scrollIntoView({ block: "center" }));
    await list.hover();
    const sideBefore = await sideTop();
    const before = await scrollY();
    await page.mouse.wheel(0, 300);
    await expect.poll(() => list.evaluate(el => el.scrollTop)).toBeGreaterThan(0);
    await list.evaluate(el => { el.scrollTop = el.scrollHeight; });
    await page.mouse.wheel(0, 300);
    await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    expect(await scrollY()).toBe(before);
    expect(await sideTop()).toBe(sideBefore);
    if (width === 1280) {
      expect(sideBefore).toBeGreaterThan(0);
      const box = await side.boundingBox();
      await page.mouse.move(box!.x + 6, box!.y + 100);
      await page.mouse.wheel(0, -200);
      await expect.poll(sideTop).toBeLessThan(sideBefore);
      expect(await scrollY()).toBe(before);
      await side.evaluate(el => { el.scrollTop = 0; });
      await page.mouse.wheel(0, -300);
      await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
      expect(await scrollY()).toBe(before);
      await side.evaluate(el => { el.scrollTop = el.scrollHeight; });
      await page.mouse.wheel(0, 300);
      await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
      expect(await scrollY()).toBe(before);
    }
    await page.mouse.move(width - 3, 300);
    await page.mouse.wheel(0, -300);
    await expect.poll(scrollY).toBeLessThan(before);
  });
}
