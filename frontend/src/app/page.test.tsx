import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SongsTable, getSongs } from "./page";

describe("getSongs", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns the parsed song list when the response is ok", async () => {
    const songs = [{ song_id: "s1", title: "Test Title", artist: "Test Artist" }];
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => songs,
      }),
    );

    await expect(getSongs()).resolves.toEqual(songs);
  });

  it("throws with the status code when the response is not ok", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 503 }));

    await expect(getSongs()).rejects.toThrow("failed to load songs: 503");
  });
});

describe("SongsTable", () => {
  it("renders a row per song when there is no error", () => {
    render(
      <SongsTable
        songs={[{ song_id: "s1", title: "Test Title", artist: "Test Artist" }]}
        error={null}
      />,
    );

    expect(screen.getByText("Test Title")).toBeInTheDocument();
    expect(screen.getByText("Test Artist")).toBeInTheDocument();
  });

  it("renders the error message instead of a table when error is set", () => {
    render(<SongsTable songs={[]} error="연결 실패" />);

    expect(screen.getByText("연결 실패")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
