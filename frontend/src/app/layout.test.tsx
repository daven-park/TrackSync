import { describe, expect, it, vi } from "vitest";

// next/font/google and next/font/local are Next.js build-time loaders, not real runtime
// functions -- they don't work under Vitest/Vite, so they are mocked here.
vi.mock("next/font/google", () => ({
  JetBrains_Mono: () => ({ variable: "--font-jetbrains-mono" }),
}));
vi.mock("next/font/local", () => ({ default: () => ({ variable: "--font-pretendard" }) }));

import { renderToStaticMarkup } from "react-dom/server";
import { THEME_INIT_SCRIPT } from "@/lib/theme-init";
import RootLayout, { metadata } from "./layout";

describe("layout metadata", () => {
  it("titles the app TrackSync", () => {
    expect(metadata.title).toBe("TrackSync");
    expect(metadata.description).toBe("노래방송 다시보기의 셋리스트를 유튜브 댓글용 타임스탬프로");
  });
});

vi.mock("@/components/app-shell", () => ({ AppShell: ({ children }: { children: React.ReactNode }) => <>{children}</> }));

it("runs the theme script in head and tolerates the attribute it adds", () => {
  const layout = RootLayout({ params: Promise.resolve({}), children: null });
  expect(layout.props.suppressHydrationWarning).toBe(true);
  const html = renderToStaticMarkup(layout);
  expect(html).toContain(`<head><script>${THEME_INIT_SCRIPT}</script></head>`);
  expect(html.indexOf("<head>")).toBeLessThan(html.indexOf("<body"));
});
