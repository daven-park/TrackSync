import { execFileSync } from "node:child_process";
import path from "node:path";

import { expect, test } from "@playwright/test";

import { E2E_ENV } from "./e2e-env";

const REPO_ROOT = path.resolve(__dirname, "../..");

// The e2e backend receives E2E_ENV, so what the pipeline resolves under it is where an AC-14 upload lands.
test("points the pipeline at the e2e data root", () => {
  const root = execFileSync(
    "uv",
    ["run", "python", "-c", "from setlister.ingest.pipeline import DATA_ROOT; print(DATA_ROOT)"],
    { cwd: REPO_ROOT, env: { ...process.env, ...E2E_ENV }, encoding: "utf-8" },
  ).trim();

  expect(path.normalize(root)).toBe(path.normalize("data/e2e-sources"));
});

test("git-ignores the e2e data root", () => {
  // Exits non-zero (and throws) when the path is not ignored.
  execFileSync("git", ["check-ignore", "-q", "data/e2e-sources/1/upload/clip.wav"], { cwd: REPO_ROOT });
});
