import { afterEach, expect, it, vi } from "vitest";
import { fetchSettings, saveSettings, fetchRecentLives } from "./settings";

afterEach(() => vi.unstubAllGlobals());

it("reads and saves validated settings with credentials and maps status codes", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const youtubeChannelUrl of ["https://www.youtube.com/@Ine_Ch", null]) {
    const settings = { youtubeChannelUrl };
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => settings });
    expect(await fetchSettings()).toEqual(settings);
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/settings", { credentials: "include" });
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => settings });
    expect(await saveSettings(youtubeChannelUrl)).toEqual({ kind: "ok", settings });
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/settings", {
      method: "PUT", credentials: "include", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ youtubeChannelUrl }),
    });
  }
  for (const body of [null, {}, { youtubeChannelUrl: 1 }, { youtubeChannelUrl: undefined }]) {
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => body });
    expect(await fetchSettings()).toBeNull();
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => body });
    expect(await saveSettings("bad")).toEqual({ kind: "failed" });
  }
  for (const status of [201, 401, 422, 500]) {
    fetchMock.mockResolvedValueOnce({ status });
    expect(await fetchSettings()).toBeNull();
    fetchMock.mockResolvedValueOnce({ status });
    expect(await saveSettings(null)).toEqual({ kind: status === 422 ? "invalid" : "failed" });
  }
  for (const request of [fetchSettings, () => saveSettings(null)]) {
    fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
    expect(await request()).toEqual(request === fetchSettings ? null : { kind: "failed" });
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => { throw new SyntaxError("bad JSON"); } });
    expect(await request()).toEqual(request === fetchSettings ? null : { kind: "failed" });
  }
});

it("reads validated recent lives and distinguishes missing channels, signed-out and failed requests", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const video = { videoId: "abc", title: "다시보기", url: "https://www.youtube.com/watch?v=abc", thumbnailUrl: "https://example.com/abc.jpg", durationSeconds: 15158 };
  const nullable = { ...video, title: null, thumbnailUrl: null, durationSeconds: null };
  for (const items of [[video, nullable], []]) {
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => ({ channelSet: true, items }) });
    expect(await fetchRecentLives()).toEqual({ kind: "ok", items });
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/settings/recent-lives", { credentials: "include" });
  }
  fetchMock.mockResolvedValueOnce({ status: 200, json: async () => ({ channelSet: false, items: [] }) });
  expect(await fetchRecentLives()).toEqual({ kind: "noChannel" });
  const invalidItems = [
    null,
    ...[{ videoId: 1 }, { title: 1 }, { url: null }, { thumbnailUrl: 1 }, { durationSeconds: "1" }, { title: undefined }].map((overrides) => ({ ...video, ...overrides })),
  ];
  for (const body of [null, {}, { items: [] }, { channelSet: "false", items: [] }, { channelSet: null, items: [] }, { channelSet: true, items: null }, ...invalidItems.map((item) => ({ channelSet: true, items: [item] }))]) {
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => body });
    expect(await fetchRecentLives()).toEqual({ kind: "failed" });
  }
  for (const [status, kind] of [[401, "signedOut"], [502, "failed"], [500, "failed"], [201, "failed"]]) {
    fetchMock.mockResolvedValueOnce({ status });
    expect(await fetchRecentLives()).toEqual({ kind });
  }
  fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
  expect(await fetchRecentLives()).toEqual({ kind: "failed" });
  fetchMock.mockResolvedValueOnce({ status: 200, json: async () => { throw new SyntaxError("bad JSON"); } });
  expect(await fetchRecentLives()).toEqual({ kind: "failed" });
});
