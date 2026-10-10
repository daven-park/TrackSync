// @vitest-environment node
import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

describe("eslint config", () => {
  it("fails the lint on an explicit any", async () => {
    const config = await new ESLint().calculateConfigForFile("src/app/page.tsx");

    expect(config.rules?.["@typescript-eslint/no-explicit-any"]).toEqual([2]);
  });
});
