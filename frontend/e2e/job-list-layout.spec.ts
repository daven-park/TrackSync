import { expect, test, type Locator, type Page } from "@playwright/test";

const thumbnailUrl = "https://i.ytimg.com/vi/e2e/hqdefault.jpg";
const thumbnail = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGMoMl3xHwAEuwJPMjiq1gAAAABJRU5ErkJggg==",
  "base64",
);

const titles = [
  "공백이 있는 긴 한글 제목으로 작업 목록의 읽기 쉬운 줄바꿈을 확인합니다. ".repeat(3).slice(0, 80),
  "가".repeat(120),
  "TrackSync123".repeat(10),
  null,
  "짧은 제목",
];

const jobs = titles.map((title, index) => ({
  jobId: index + 1,
  title,
  platform: "youtube",
  thumbnailUrl: title === null ? null : thumbnailUrl,
  status: "done",
  progress: null,
  trackCount: 4,
  durationSeconds: 125,
  createdAt: "2026-10-10T12:05:00Z",
  updatedAt: "2026-10-10T12:07:00Z",
}));

async function boxOf(locator: Locator) {
  const box = await locator.boundingBox();
  if (!box) throw new Error(`Expected a visible box for ${locator}`);
  return box;
}

async function checkLayout(page: Page, path: string, regionName: string, width: number) {
  await page.setViewportSize({ width, height: 900 });
  await page.goto(path);
  const region = page.getByRole("region", { name: regionName });
  const rows = region.getByRole("link", { name: /#\d+/ });
  await expect(rows).toHaveCount(jobs.length);
  if (width >= 768) {
    await expect(page.getByRole("navigation", { name: "주 메뉴" })).toBeVisible();
  }
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  const documentWidth = await page.evaluate(() => {
    const { scrollWidth, clientWidth } = document.documentElement;
    return { scrollWidth, clientWidth };
  });
  expect(documentWidth.scrollWidth, "document scroll width").toBeLessThanOrEqual(documentWidth.clientWidth);

  for (const [index, job] of jobs.entries()) {
    const row = rows.nth(index);
    const title = row.locator("p[title]");
    await expect(title).toHaveText(job.title ?? "제목 없음");
    const titleBox = await boxOf(title);
    const lineHeight = await title.evaluate((element) => parseFloat(getComputedStyle(element).lineHeight));
    expect(titleBox.width, `job #${job.jobId} title width`).toBeGreaterThanOrEqual(160);
    expect(titleBox.height, `job #${job.jobId} title height`).toBeLessThanOrEqual(2 * lineHeight + 1);

    if (job.thumbnailUrl !== null) {
      const image = row.locator("img");
      await image.scrollIntoViewIfNeeded();
      await expect(image).toHaveJSProperty("naturalWidth", 1);
      const imageBox = await boxOf(image);
      expect(Math.abs(imageBox.height - imageBox.width * 9 / 16), `job #${job.jobId} thumbnail height error`)
        .toBeLessThanOrEqual(1);
    }
  }
}

test("keeps job titles readable at every width", async ({ page }) => {
  test.setTimeout(90_000);
  await page.route(
    (url) => url.hostname !== "localhost" || !["3000", "8000"].includes(url.port),
    (route) => route.abort(),
  );
  await page.route((url) => url.port === "8000" && url.pathname === "/jobs", (route) => route.fulfill({
    json: { total: jobs.length, jobs },
    headers: {
      "access-control-allow-origin": "http://localhost:3000",
      "access-control-allow-credentials": "true",
    },
  }));
  await page.route("https://i.ytimg.com/**", (route) => route.fulfill({
    contentType: "image/png",
    body: thumbnail,
  }));

  for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
    await test.step(`Recent jobs at ${width}px`, () => checkLayout(page, "/", "최근 작업", width));
  }
  for (const width of [1024, 1440]) {
    await test.step(`All jobs at ${width}px`, () => checkLayout(page, "/jobs", "전체 작업", width));
  }
});
