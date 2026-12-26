import type { ComponentProps } from "react";
import Link from "next/link";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/link", () => ({
  default: vi.fn(({ prefetch, ...props }: ComponentProps<"a"> & { prefetch?: boolean }) => (
    <a {...props} data-prefetch={String(prefetch)} />
  )),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/server-status", () => ({ fetchServerStatus: vi.fn().mockResolvedValue("connected") }));
vi.mock("./notification-bell", () => ({ NotificationBell: () => <button type="button">알림</button> }));

import { fetchServerStatus } from "@/lib/server-status";
import { Topbar } from "./topbar";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM, FOCUS, ICON } from "./ui";

const ME_RESPONSE = { ok: true, json: async () => ({ id: 1, email: "user@example.com" }) };

describe("Topbar", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    push.mockClear();
  });

  it("shows the server status, upgrade link, bell and profile when signed in", async () => {
    for (const [connection, label, dot] of [
      ["connected", "분석 서버 연결됨", "bg-tertiary"],
      ["down", "분석 서버에 연결할 수 없어요", "bg-error"],
    ] as const) {
      vi.mocked(fetchServerStatus).mockResolvedValueOnce(connection);
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(ME_RESPONSE));
      const { unmount } = render(<Topbar />);
      expect(screen.getByTestId("server-status")).toHaveTextContent("분석 서버 확인 중");
      expect(screen.getByTestId("server-status").firstElementChild).toHaveClass("bg-outline");
      await screen.findByText(label);
      const status = screen.getByTestId("server-status");
      expect(status).not.toHaveAttribute("role");
      expect(status).toHaveClass("hidden", "lg:inline-flex", "items-center", "gap-2", "rounded-full", "border", "border-outline-variant", "bg-surface-container-low", "px-3", "py-1", "text-xs");
      expect(status.firstElementChild).toHaveClass("size-2", "rounded-full", dot);
      expect(status.firstElementChild).toHaveAttribute("aria-hidden", "true");
      expect(status).toHaveClass(connection === "down" ? "text-error" : "text-on-surface");
      expect(screen.getByRole("banner")).toHaveClass("justify-between");
      const upgrade = screen.getByRole("link", { name: "PRO 업그레이드" });
      expect(upgrade).toHaveAttribute("href", "/pricing");
      expect(upgrade).toHaveClass("inline-flex", "h-9", "items-center", "gap-1.5", "rounded-lg", "bg-primary-container", "px-3", "text-sm", "font-semibold", "text-on-primary-container", ...FOCUS.split(" "));
      expect(upgrade.querySelector("svg")).toHaveClass("lucide-sparkles", ...ICON.split(" "));
      expect(screen.getByText("PRO 업그레이드")).toHaveClass("hidden", "sm:inline");
      expect(screen.getByRole("button", { name: "알림" })).toBeInTheDocument();
      const settings = screen.getByRole("link", { name: "설정" });
      expect(settings).toHaveAttribute("href", "/settings");
      expect(settings).toHaveClass(...BUTTON_OUTLINE_SM.split(" "), "px-2");
      expect(settings.querySelector("svg")).toHaveClass("lucide-settings", ...ICON.split(" "));
      expect(screen.getByRole("button", { name: "알림" }).nextElementSibling).toBe(settings);
      expect(screen.getByText("U")).toHaveClass("hidden", "sm:grid", "size-8", "shrink-0", "place-items-center", "rounded-full", "bg-primary-container");
      expect(screen.getByText("U")).not.toHaveClass("grid");
      expect(screen.getByText("U")).toHaveAttribute("aria-hidden", "true");
      expect(screen.getByText("user@example.com").parentElement).toHaveClass("hidden", "lg:flex", "flex-col", "leading-tight");
      expect(screen.getByText("Free 플랜")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "로그아웃" })).toBeInTheDocument();
      expect(upgrade.parentElement).toHaveClass("flex", "items-center", "gap-2", "md:gap-3");
      unmount();
    }
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));
    render(<Topbar />);
    await screen.findByRole("link", { name: "로그인" });
    expect(screen.queryByRole("link", { name: "PRO 업그레이드" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "알림" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "설정" })).not.toBeInTheDocument();
    expect(screen.queryByText("Free 플랜")).not.toBeInTheDocument();
  });

  it("keeps the server status and the email for lg and up so the top bar fits from 768px", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(ME_RESPONSE));
    render(<Topbar />);

    const emailAndPlan = (await screen.findByText("user@example.com")).parentElement;
    const status = screen.getByTestId("server-status");
    expect(status).toHaveClass("hidden", "lg:inline-flex");
    expect(status).not.toHaveClass("md:inline-flex");
    expect(status.className).not.toMatch(/(?:^|\s)md:/);
    expect(emailAndPlan).toHaveClass("hidden", "lg:flex", "flex-col", "leading-tight");
    expect(emailAndPlan).not.toHaveClass("md:flex");
    expect(emailAndPlan?.className).not.toMatch(/(?:^|\s)md:/);

    const upgrade = screen.getByRole("link", { name: "PRO 업그레이드" });
    expect(screen.getByText("PRO 업그레이드")).toHaveClass("hidden", "sm:inline");
    expect(screen.getByText("U")).toHaveClass("hidden", "sm:grid");
    expect(screen.getByText("로그아웃")).toHaveClass("hidden", "sm:inline");
    expect(upgrade.parentElement).toHaveClass("flex", "items-center", "gap-2", "md:gap-3");
  });

  it("keeps the action group at the end of the top bar when the server status is hidden", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(ME_RESPONSE));
    const { unmount } = render(<Topbar />);
    const emailAndPlan = (await screen.findByText("user@example.com")).parentElement;
    const group = screen.getByRole("link", { name: "PRO 업그레이드" }).parentElement;
    const forbidden = /(?:^|\s)(?:ml-auto|mr-auto|me-auto|justify-\S+|overflow-\S+|truncate|whitespace-nowrap|min-w-0)(?:\s|$)/;
    const headerClasses = "col-start-2 row-start-1 flex items-center justify-between gap-4 bg-surface px-3 pt-3 md:h-16 md:border-b md:border-outline-variant md:px-6 md:pt-0";

    expect(group).toHaveClass("ms-auto", "flex", "items-center", "gap-2", "md:gap-3");
    expect(group?.className).not.toMatch(forbidden);
    expect(screen.getByRole("banner").className).toBe(headerClasses);
    expect(screen.getByTestId("server-status")).toHaveClass("hidden", "lg:inline-flex");
    expect(emailAndPlan).toHaveClass("hidden", "lg:flex");
    unmount();

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));
    render(<Topbar />);
    const signedOutGroup = (await screen.findByRole("link", { name: "로그인" })).parentElement;
    expect(signedOutGroup).toHaveClass("ms-auto", "flex", "items-center", "gap-2", "md:gap-3");
    expect(signedOutGroup?.className).not.toMatch(forbidden);
    expect(screen.getByRole("banner").className).toBe(headerClasses);
  });

  it("disables prefetch on the upgrade link", async () => {
    vi.mocked(Link).mockClear();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(ME_RESPONSE));
    render(<Topbar />);

    await screen.findByRole("link", { name: "PRO 업그레이드" });
    expect(vi.mocked(Link).mock.calls.some(([props]) => props.href === "/pricing" && props.prefetch === false)).toBe(true);
  });

  it("shows the signed-in user's email and a logout button", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ id: 1, email: "user@example.com" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<Topbar />);

    expect(await screen.findByText("user@example.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "로그아웃" })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/auth/me", {
      credentials: "include",
    });
  });

  it("styles the sign-out and sign-in buttons with the shared small button classes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(ME_RESPONSE));
    const { unmount } = render(<Topbar />);
    const signOut = await screen.findByRole("button", { name: "로그아웃" });

    expect(signOut).toHaveAttribute("aria-label", "로그아웃");
    expect(signOut).toHaveClass("px-2", "sm:px-3");
    expect(signOut.querySelector("span")).toHaveTextContent("로그아웃");
    expect(signOut.querySelector("span")).toHaveClass("hidden", "sm:inline");
    expect(signOut.querySelector("svg")).toHaveClass("lucide-log-out", ...ICON.split(" "));
    expect(signOut).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
    expect(signOut).toHaveClass("focus-visible:outline-secondary");
    unmount();

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));
    render(<Topbar />);
    const signIn = await screen.findByRole("link", { name: "로그인" });

    expect(signIn).toHaveClass(...BUTTON_PRIMARY_SM.split(" "));
    expect(screen.getByRole("banner")).toHaveClass("bg-surface");
  });

  it("shows no user when the /auth/me body has the wrong shape", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({ detail: "unexpected" }) }),
    );

    await act(async () => {
      render(<Topbar />);
    });

    expect(screen.queryByRole("button", { name: "로그아웃" })).not.toBeInTheDocument();
  });

  it("shows nothing but an empty placeholder while the auth check is pending", () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {}))); // never resolves

    render(<Topbar />);

    expect(screen.queryByRole("link", { name: "로그인" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "로그아웃" })).not.toBeInTheDocument();
  });

  it.each([
    ["401", vi.fn().mockResolvedValue({ ok: false, status: 401 })],
    ["a network error", vi.fn().mockRejectedValue(new TypeError("Failed to fetch"))],
    [
      "a body of the wrong shape",
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({ detail: "unexpected" }) }),
    ],
  ])("shows a sign-in link when /auth/me answers with %s", async (_label, fetchMock) => {
    vi.stubGlobal("fetch", fetchMock);

    render(<Topbar />);

    expect(await screen.findByRole("link", { name: "로그인" })).toHaveAttribute("href", "/login");
    expect(screen.queryByRole("button", { name: "로그아웃" })).not.toBeInTheDocument();
  });

  it("posts to /auth/logout and goes to /login when the logout button is clicked", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(ME_RESPONSE).mockResolvedValueOnce({ ok: true });
    vi.stubGlobal("fetch", fetchMock);
    render(<Topbar />);

    fireEvent.click(await screen.findByRole("button", { name: "로그아웃" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/login"));
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/auth/logout", {
      method: "POST",
      credentials: "include",
    });
  });

  it("still goes to /login when the logout request fails", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(ME_RESPONSE)
      .mockRejectedValueOnce(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);
    render(<Topbar />);

    fireEvent.click(await screen.findByRole("button", { name: "로그아웃" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/login"));
  });
});

vi.mock("./theme-toggle", () => ({ ThemeToggle: () => <button type="button">테마</button> }));

it("puts the theme toggle first in the actions for every sign-in state", async () => {
  try {
    for (const [response, name] of [[ME_RESPONSE, "PRO 업그레이드"], [{ ok: false, status: 401 }, "로그인"]] as const) {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
      const { unmount } = render(<Topbar />);
      const link = await screen.findByRole("link", { name });
      const toggle = screen.getByRole("button", { name: "테마" });
      expect(link.previousElementSibling).toBe(toggle);
      expect(toggle.previousElementSibling).toBeNull();
      expect(toggle.parentElement).toHaveClass("max-sm:gap-1");
      expect(toggle.parentElement).toHaveClass("max-sm:[&_.px-2]:px-2");
      unmount();
    }
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    render(<Topbar />);
    await screen.findByText("분석 서버 연결됨");
    expect(screen.getByRole("button", { name: "테마" })).toBeVisible();
    expect(screen.queryByRole("link")).toBeNull();
  } finally {
    vi.unstubAllGlobals();
  }
});
