import { expect, test } from "@playwright/test";

import { finishedJob } from "./finished-job";

for (const width of [1280, 375]) {
  test(`keeps the result thumbnail fixed-size at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const errors: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(message.text());
    });
    page.on("pageerror", (error) => errors.push(error.message));
    await finishedJob(page, "thumbnail");
    const jobId = page.url().split("/").pop();
    const thumbnailUrl = "https://thumbnail.example.test/video.svg";
    await page.route(thumbnailUrl, (route) => route.fulfill({
      contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"><rect width="640" height="360" fill="purple"/></svg>',
    }));
    // Keep the real completed upload job; only the metadata and external thumbnail are fixtures.
    await page.route(`http://localhost:8000/timeline/${jobId}`, (route) => route.fulfill({
      json: {
        segments: [], tracks: [], sourceTitle: "썸네일 크기 확인", platform: "youtube",
        sourceUrl: "https://www.youtube.com/watch?v=fixture", thumbnailUrl,
        channelName: "검증 채널", durationSeconds: 3,
      },
    }));
    await page.reload();
    const header = page.getByRole("region", { name: "작업 요약" });
    await expect(header.getByText("검증 채널")).toBeVisible();
    const thumbnail = header.getByRole("img", { name: "영상 썸네일" });
    await expect(thumbnail).toHaveJSProperty("naturalWidth", 640);
    await expect(thumbnail).toHaveCSS("width", "120px");
    await expect(thumbnail).toHaveCSS("height", "68px");
    if (width === 375) {
      const imageBox = await thumbnail.boundingBox();
      const titleBox = await header.getByRole("heading", { level: 1 }).boundingBox();
      expect(imageBox).not.toBeNull();
      expect(titleBox).not.toBeNull();
      if (imageBox && titleBox) expect(imageBox.y + imageBox.height).toBeLessThanOrEqual(titleBox.y);
    }
    expect(errors).toEqual([]);
  });
}
