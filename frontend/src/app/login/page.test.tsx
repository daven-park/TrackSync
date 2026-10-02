import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import LoginPage from "./page";

describe("LoginPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows a loading state before the auth check resolves", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockReturnValue(new Promise(() => {})), // never resolves
    );

    render(<LoginPage />);

    expect(screen.getByText("확인 중...")).toBeInTheDocument();
  });

  it("shows a Google login link when not authenticated", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false }));

    render(<LoginPage />);

    expect(await screen.findByText("Google로 로그인")).toBeInTheDocument();
  });

  it("shows the user's email and a logout button when authenticated", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ id: 1, email: "user@example.com" }),
      }),
    );

    render(<LoginPage />);

    expect(await screen.findByText("user@example.com로 로그인됨")).toBeInTheDocument();
    expect(screen.getByText("로그아웃")).toBeInTheDocument();
  });

  it("logs out and reverts to the login link when the logout button is clicked", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ id: 1, email: "user@example.com" }) })
      .mockResolvedValueOnce({ ok: true });
    vi.stubGlobal("fetch", fetchMock);

    render(<LoginPage />);

    const logoutButton = await screen.findByText("로그아웃");
    fireEvent.click(logoutButton);

    expect(await screen.findByText("Google로 로그인")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenLastCalledWith(
      "http://localhost:8000/auth/logout",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
