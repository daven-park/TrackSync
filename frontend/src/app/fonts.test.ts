import { describe, expect, it, vi } from "vitest";

// next/font/google is a Next.js build-time loader, not a real runtime
// function -- it doesn't work under Vitest/Vite, so it's mocked here.
vi.mock("next/font/google", () => ({
  Plus_Jakarta_Sans: () => ({ variable: "jakarta-variable" }),
  JetBrains_Mono: () => ({ variable: "jetbrains-variable" }),
}));

import { fontVariables } from "./fonts";

describe("fontVariables", () => {
  it("exports the Plus Jakarta Sans and JetBrains Mono variable classes together", () => {
    expect(fontVariables).toBe("jakarta-variable jetbrains-variable");
  });
});
