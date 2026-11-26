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
    track = TrackRecord(source_id=int(sys.argv[1]), start_time=0, end_time=2, method=TrackMethod.SEGMENT)
    session.add(track)
    session.flush()
    save_track_suggestions(session, track, [
        Song(song_id="first", title="별빛", artist="가수 A"),
        Song(song_id="second", title="푸른 밤", artist="가수 B"),
        Song(song_id="third", title="꿈의 끝", artist="가수 C"),
    ])
    session.commit()
`;

test("confirms a suggested song and keeps it after reloading", async ({ page }, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.emulateMedia({ colorScheme: "light" });
  await finishedJob(page, "song-suggestions");
  const jobId = new URL(page.url()).pathname.split("/").at(-1) ?? "";
  execFileSync("uv", ["run", "python", "-c", seedSuggestions, jobId], {
    cwd: resolve(".."),
    env: { ...process.env, ...E2E_ENV, PYTHONUTF8: "1" },
  });

  await page.reload();
  const tracks = page.getByRole("region", { name: "트랙 목록" });
  await tracks.getByText("추천 곡 3개").click();
  const button = tracks.getByRole("button", { name: "선택한 곡 확정" });
  await expect(button).toBeDisabled();
  await page.screenshot({ path: testInfo.outputPath("recommendations-light.png"), fullPage: true });

  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 375, height: 812 });
  const choice = tracks.getByRole("radio", { name: /푸른 밤.*가수 B/ });
  await choice.check();
  await expect(button).toBeEnabled();
  await page.screenshot({ path: testInfo.outputPath("recommendations-dark-375.png"), fullPage: true });

  await button.click();
  await expect(tracks.getByText("푸른 밤", { exact: true })).toBeVisible();
  await expect(tracks.getByText("추천 곡 3개")).toHaveCount(0);
  await page.reload();
  await expect(tracks.getByText("푸른 밤", { exact: true })).toBeVisible();
  await expect(tracks.getByText("가수 B", { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});
