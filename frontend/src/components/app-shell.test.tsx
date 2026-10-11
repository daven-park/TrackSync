import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const navigation = vi.hoisted(() => ({ pathname: "/" }));
vi.mock("next/navigation", () => ({
  usePathname: () => navigation.pathname,
  useRouter: () => ({ push: vi.fn() }),
}));

import { AppShell } from "./app-shell";

function signedOut() {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));
}

describe("AppShell", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders only its children on the login page", () => {
    navigation.pathname = "/login";
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AppShell>
        <main>로그인 화면</main>
      </AppShell>,
    );

    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "주 메뉴" })).not.toBeInTheDocument();
    expect(screen.queryByRole("banner")).not.toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "TrackSync" })).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled(); // the top bar's sign-in check is not even started
  });

  it.each(["/", "/jobs/1"])("wraps %s in the sidebar and the top bar", async (pathname) => {
    navigation.pathname = pathname;
    signedOut();

    render(
      <AppShell>
        <main>본문</main>
      </AppShell>,
    );

    expect(screen.getByRole("navigation", { name: "주 메뉴" })).toBeInTheDocument();
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "로그인" })).toBeInTheDocument();
  });
});
