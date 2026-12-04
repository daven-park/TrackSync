import { afterEach, expect, it, vi } from "vitest";
import { API_URL } from "./auth";
import { fetchServerStatus } from "./server-status";

afterEach(() => vi.unstubAllGlobals());

it("checks the server with the existing health rules", async () => {
  for (const [status, body, expected] of [
    [200, { status: "ok" }, "connected"],
    [500, { status: "ok" }, "down"],
    [201, { status: "ok" }, "down"],
    [200, { status: "down" }, "down"],
    [200, {}, "down"],
    [200, null, "down"],
  ] as const) {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
    vi.stubGlobal("fetch", fetchMock);
    expect(await fetchServerStatus()).toBe(expected);
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith(`${API_URL}/health`);
  }
});

it("reports down when fetching or decoding fails", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  expect(await fetchServerStatus()).toBe("down");
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("invalid JSON", { status: 200 })));
  expect(await fetchServerStatus()).toBe("down");
});
