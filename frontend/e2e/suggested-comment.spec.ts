import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

import { expect, test } from "@playwright/test";

import { E2E_ENV } from "./e2e-env";
import { finishedJob } from "./finished-job";

const seedSuggestions = `
import os
import sys
from setlister.catalog.models import Song
from setlister.db.database import SessionLocal
from setlister.db.models import TrackMethod, TrackRecord
from setlister.tracklist.service import save_track_suggestions

assert os.environ["SETLISTER_DATABASE_URL"] == "sqlite:///data/e2e.db"
with SessionLocal() as session:
    first = TrackRecord(source_id=int(sys.argv[1]), start_time=10, end_time=12, method=TrackMethod.SEGMENT)
    second = TrackRecord(source_id=int(sys.argv[1]), start_time=20, end_time=22, method=TrackMethod.SEGMENT)
    session.add_all([first, second])
    session.flush()
    save_track_suggestions(session, first, [
        Song(song_id="first", title="별빛", artist="가수 A"),
        Song(song_id="second", title="푸른 밤", artist="가수 B"),
        Song(song_id="third", title="꿈의 끝", artist="가수 C"),
    ], [0.91, 0.55, 0.50])
    save_track_suggestions(session, second, [
        Song(song_id="fourth", title="새벽", artist="가수 D"),
        Song(song_id="fifth", title="노을", artist="가수 E"),
        Song(song_id="sixth", title="바다", artist="가수 F"),
    ], [0.72, 0.60, 0.40])
    session.commit()
`;

test("shows the closest suggestions and adds confident ones to the comment", async ({ page }, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.emulateMedia({ colorScheme: "light" });
  await page.setViewportSize({ width: 1280, height: 900 });
  await finishedJob(page, "suggested-comment");
  const jobId = new URL(page.url()).pathname.split("/").at(-1) ?? "";
  execFileSync("uv", ["run", "python", "-c", seedSuggestions, jobId], {
    cwd: resolve(".."),
    env: { ...process.env, ...E2E_ENV, PYTHONUTF8: "1" },
  });

  await page.reload();
  const rows = page.getByRole("region", { name: "트랙 목록" }).getByRole("listitem");
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0).getByText("추천", { exact: true })).toBeVisible();
  await expect(rows.nth(0).getByText("별빛", { exact: true }).first()).toBeVisible();
  await expect(rows.nth(0).locator("p").filter({ hasText: /^가수 A$/ })).toBeVisible();
  await expect(rows.nth(0).locator("p").filter({ hasText: /^점수 0\.91$/ })).toBeVisible();
  await expect(rows.nth(1).getByText("추천", { exact: true })).toBeVisible();
  await expect(rows.nth(1).getByText("새벽", { exact: true }).first()).toBeVisible();
  await expect(rows.nth(1).locator("p").filter({ hasText: /^가수 D$/ })).toBeVisible();
  const lowConfidence = rows.nth(1).locator("p").filter({ hasText: "점수 0.72 · 확신 낮음" });
  await expect(lowConfidence).toBeVisible();
  await expect(lowConfidence.locator("..")).toHaveClass(/opacity-60/);

  const checkbox = page.getByRole("checkbox", { name: "추천 곡 포함" });
  const preview = page.getByLabel("댓글 미리보기");
  await expect(checkbox).toBeChecked();
  await expect(preview).toHaveText("00:10 가수 A - 별빛");
  await expect(preview).not.toContainText("새벽");
  await page.screenshot({ path: testInfo.outputPath("suggested-comment-light-1280.png"), fullPage: true });

  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 375, height: 812 });
  await page.screenshot({ path: testInfo.outputPath("suggested-comment-dark-375.png"), fullPage: true });
  await checkbox.uncheck();
  await expect(checkbox).not.toBeChecked();
  await expect(preview).toHaveCount(0);
  expect(errors).toEqual([]);
});
