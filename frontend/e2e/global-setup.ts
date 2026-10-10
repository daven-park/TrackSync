import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

import { E2E_ENV, STORAGE_STATE_PATH } from "./e2e-env";

const REPO_ROOT = path.resolve(__dirname, "../..");

// Runs after the webServers are up: mints a session for the seeded test user (no Google involved)
// and saves it as the browser storage state every test starts from.
export default function globalSetup() {
  const token = execFileSync("uv", ["run", "python", "-m", "setlister.api.e2e_session"], {
    cwd: REPO_ROOT,
    env: { ...process.env, ...E2E_ENV, SETLISTER_E2E: "1" },
    encoding: "utf-8",
  }).trim();

  const storageState = {
    cookies: [
      {
        name: "setlister_session",
        value: token,
        domain: "localhost",
        path: "/",
        httpOnly: true,
        secure: false,
        sameSite: "Lax",
        expires: -1,
      },
    ],
    origins: [],
  };
  const file = path.resolve(__dirname, "..", STORAGE_STATE_PATH);
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, JSON.stringify(storageState), { mode: 0o600 });
}
