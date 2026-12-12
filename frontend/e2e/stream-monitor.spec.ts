import { expect, test } from "@playwright/test";
import { isRecord } from "../src/lib/guards";

let monitorId: number | undefined;

test.afterEach(async ({ page }) => {
  if (monitorId === undefined) return;
  const jobId = monitorId;
  await page.request.post(`http://localhost:8000/monitors/${jobId}/stop`);
  await expect.poll(async () => {
    const response = await page.request.get(`http://localhost:8000/jobs/${jobId}`);
    const body: unknown = await response.json();
    return isRecord(body) ? body.status : "recording";
  }, { timeout: 60_000 }).not.toBe("recording");
  monitorId = undefined;
});

test("records a live stream, stops it and opens the finished result", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/monitor");
  await page.getByLabel("라이브 주소", { exact: true }).fill("https://www.youtube.com/watch?v=e2eLive0001");
  await page.getByRole("checkbox", { name: "본인 방송이거나 허락받은 방송이에요" }).check();
  const started = page.waitForResponse((response) =>
    response.url() === "http://localhost:8000/monitors" && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "모니터 시작", exact: true }).click();
  const response = await started;
  expect(response.status()).toBe(201);
  const body: unknown = await response.json();
  if (!isRecord(body) || typeof body.jobId !== "number") throw new Error("Missing monitor job ID");
  monitorId = body.jobId;
  const recording = page.getByRole("region", { name: "녹화 중인 모니터", exact: true });
  await expect(recording).toBeVisible();
  await expect(recording.getByText("녹화 중", { exact: true })).toBeVisible();
  await expect.poll(async () => Number(await recording.getByRole("progressbar", { name: "녹화 시간" }).getAttribute("aria-valuenow")), { timeout: 20_000 }).toBeGreaterThanOrEqual(5);
  await recording.getByRole("button", { name: "중지하고 분석", exact: true }).click();
  const row = page.getByRole("region", { name: "지난 모니터", exact: true }).getByRole("listitem")
    .filter({ has: page.locator(`a[href="/jobs/${monitorId}"]`) });
  await expect(row.getByText("직접 중지", { exact: false })).toBeVisible({ timeout: 60_000 });
  await row.getByRole("link", { name: "결과 보기", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`/jobs/${monitorId}$`));
  await expect(page.getByRole("region", { name: "분석 결과", exact: true })).toBeVisible({ timeout: 60_000 });
});
