import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Topbar } from "./topbar";

describe("Topbar", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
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
});
