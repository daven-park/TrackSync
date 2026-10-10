// Test-only values for the e2e backend and the session CLI. They live here and nowhere in `src/`:
// a normal run must never see this secret or this database (specs/007, R1/R5).
export const E2E_ENV = {
  SETLISTER_DATABASE_URL: "sqlite:///data/e2e.db",
  SETLISTER_JWT_SECRET: "e2e-only-secret-not-for-production-use",
};

export const STORAGE_STATE_PATH = "e2e/.auth/user.json";
