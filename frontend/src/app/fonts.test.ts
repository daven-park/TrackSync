import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";

// next/font/google and next/font/local are Next.js build-time loaders, not real runtime
// functions -- they don't work under Vitest/Vite, so they are mocked here.
const loaded = vi.hoisted(() => ({ options: {} as Record<string, unknown> })); // what fonts.ts passed to the loader
vi.mock("next/font/local", () => ({
  default: (options: Record<string, unknown>) => {
    loaded.options = options;
    return { variable: "pretendard-variable" };
  },
}));
vi.mock("next/font/google", () => ({
  JetBrains_Mono: () => ({ variable: "jetbrains-variable" }),
}));

import { fontVariables } from "./fonts";

describe("fontVariables", () => {
  it("exports the Pretendard and JetBrains Mono variable classes together, points --font-sans at Pretendard and ships the OFL license", () => {
    expect(fontVariables).toBe("pretendard-variable jetbrains-variable");

    expect(loaded.options).toMatchObject({
      src: "./fonts/PretendardVariable.woff2",
      variable: "--font-pretendard",
      weight: "45 920",
      display: "swap",
    });
    expect(existsSync(join(__dirname, "fonts/PretendardVariable.woff2"))).toBe(true);

    const css = readFileSync(join(__dirname, "globals.css"), "utf8");
    const sans = /--font-sans:\s*([^;]+);/.exec(css)?.[1] ?? "";
    expect(sans.trim().startsWith("var(--font-pretendard)")).toBe(true);
    expect(css).not.toMatch(/plus-jakarta/i);

    const license = readFileSync(join(__dirname, "fonts/LICENSE-Pretendard.txt"), "utf8");
    expect(license).toContain("SIL OPEN FONT LICENSE Version 1.1");
  });
});
