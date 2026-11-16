// @vitest-environment node
import { describe, expect, it } from "vitest";
import { E2E_ENV } from "../../e2e/e2e-env";

describe("E2E_ENV", () => {
  it("blanks the Google credentials so a developer's shell never reaches the e2e backend", () => {
    expect(E2E_ENV.GOOGLE_CLIENT_ID).toBe("");
    expect(E2E_ENV.GOOGLE_CLIENT_SECRET).toBe("");
  });
});
