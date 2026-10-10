import { describe, expect, it, vi } from "vitest";

// next/font/google is a Next.js build-time loader, not a real runtime
// function -- it doesn't work under Vitest/Vite, so it's mocked here.
vi.mock("next/font/google", () => ({
  Plus_Jakarta_Sans: () => ({ variable: "--font-plus-jakarta-sans" }),
  JetBrains_Mono: () => ({ variable: "--font-jetbrains-mono" }),
}));

import { metadata } from "./layout";

describe("layout metadata", () => {
  it("titles the app TrackSync", () => {
    expect(metadata.title).toBe("TrackSync");
    expect(metadata.description).toBe("노래방송 다시보기의 셋리스트를 유튜브 댓글용 타임스탬프로");
  });
});
