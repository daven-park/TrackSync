import { expect, test } from "@playwright/test";

test("shows activity until the server reports chunks and identifies songs on both waveforms", async ({ page }) => {
  const labels = ["대기열 등록", "다운로드", "오디오 추출", "세그먼트 생성"];
  let stage = 1;
  await page.route("http://localhost:8000/jobs/123", (route) => route.fulfill({ json: {
    status: ["queued", "downloading", "extracting_audio", "segmenting", "done"][stage],
    progressText: ["대기 중", "다운로드 중", "오디오 추출 중", "분석 중 (2/5)", "완료"][stage],
    progress: stage === 3 ? { done: 2, total: 5 } : null,
    steps: labels.map((label, index) => ({ label, done: index < stage })),
    updatedAt: "2026-12-26T00:00:00Z",
  } }));
  await page.route("http://localhost:8000/timeline/123", (route) => route.fulfill({ json: {
    platform: "youtube", sourceTitle: "라이브 세션", sourceUrl: null, thumbnailUrl: null, channelName: null,
    durationSeconds: 1200, loudness: Array.from({ length: 1200 }, (_, i) => (i * 17) % 100),
    segments: [{ startTime: 0, endTime: 600, label: "singing", confidence: null }],
    tracks: [{ id: 1, startTime: 120, endTime: 540, title: "별빛", artist: "하늘",
      kind: "song", method: "manual", note: null, confidence: null }],
  } }));

  await page.goto("/jobs/123");
  const panel = page.getByRole("region", { name: "진행 상황" });
  const bar = panel.getByRole("progressbar");
  await expect(panel.getByRole("status")).toContainText("2 / 4단계");
  await expect.poll(() => bar.evaluate(el => el.getAnimations({ subtree: true }).some(a =>
    a instanceof CSSAnimation && a.animationName === "job-sweep"))).toBe(true);
  await panel.screenshot({ path: test.info().outputPath("downloading.png") });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect.poll(() => bar.evaluate(el => el.getAnimations({ subtree: true }).length)).toBe(0);
  stage = 2;
  await expect(panel.getByRole("status")).toContainText("오디오 추출 중", { timeout: 10000 });
  stage = 3;
  await expect(bar).toHaveAttribute("aria-valuetext", "40%", { timeout: 10000 });
  stage = 4;
  for (const [name, fraction] of [["overview", 0.25], ["detail", 0.5]] as const) {
    const waveform = page.getByTestId(`waveform-${name}`);
    await expect(waveform).toBeVisible({ timeout: 10000 });
    const box = await waveform.boundingBox();
    if (!box) throw new Error("Missing waveform");
    await waveform.hover({ position: { x: box.width * fraction, y: 15 } });
    await expect(waveform.getByText("별빛 · 하늘")).toBeVisible();
    await expect(waveform).toContainText("05:00");
  }
  await page.getByRole("region", { name: "감지 구간" }).screenshot({ path: test.info().outputPath("song.png") });
});
