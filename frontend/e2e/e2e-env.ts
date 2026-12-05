// Test-only values for the e2e backend and the session CLI. They live here and nowhere in `src/`:
// a normal run must never see this secret or this database (specs/007, R1/R5).
export const E2E_ENV = {
  SETLISTER_DATABASE_URL: "sqlite:///data/e2e.db",
  SETLISTER_JWT_SECRET: "e2e-only-secret-not-for-production-use",
  // Uploads run the real pipeline, which writes and deletes `<root>/<job id>`: keep it off the dev data/sources (specs/009).
  SETLISTER_DATA_ROOT: "data/e2e-sources",
  SETLISTER_MAIL_OUTBOX: "data/e2e-mail",
  SETLISTER_FAKE_CHANNEL_STREAMS: JSON.stringify({ entries: [{ id: "e2e-live-1", title: "E2E 노래방송 다시보기", duration: 3, thumbnails: [] }] }),
  // CI has no PANNs checkpoint, and an upload must still reach `done` (specs/018 R5).
  SETLISTER_SEGMENT_CLASSIFIER: "stub",
  SETLISTER_FAKE_LIVE: "1",
  // Never real Google credentials: the login button must lead to the "not configured" message here (specs/031 R7).
  GOOGLE_CLIENT_ID: "",
  GOOGLE_CLIENT_SECRET: "",
};

export const STORAGE_STATE_PATH = "e2e/.auth/user.json";
