import { describe, expect, it, vi } from "vitest";

// next/font/google and next/font/local are Next.js build-time loaders, not real runtime
// functions -- they don't work under Vitest/Vite, so they are mocked here.
vi.mock("next/font/google", () => ({
  JetBrains_Mono: () => ({ variable: "--font-jetbrains-mono" }),
}));
vi.mock("next/font/local", () => ({ default: () => ({ variable: "--font-pretendard" }) }));

import { metadata } from "./layout";

describe("layout metadata", () => {
  it("titles the app TrackSync", () => {
    expect(metadata.title).toBe("TrackSync");
    expect(metadata.description).toBe("노래방송 다시보기의 셋리스트를 유튜브 댓글용 타임스탬프로");
  });
});
