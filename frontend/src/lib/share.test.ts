import { afterEach, expect, it, vi } from "vitest";

import { createShare, deleteShare, fetchShare, fetchSharedTimeline, shareUrl } from "./share";

afterEach(() => vi.unstubAllGlobals());

it("reads, creates and deletes a share", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const { request, method } of [
    { request: fetchShare, method: "GET" },
    { request: createShare, method: "POST" },
  ]) {
    for (const token of ["t", null]) {
      fetchMock.mockResolvedValueOnce({ status: 200, json: async () => ({ token }) });
      expect(await request(7)).toEqual({ kind: "ok", token });
      expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs/7/share", { method, credentials: "include" });
    }
    fetchMock.mockResolvedValueOnce({ status: 500 });
    expect(await request(7)).toEqual({ kind: "failed" });
    for (const body of [null, {}, { token: 1 }]) {
      fetchMock.mockResolvedValueOnce({ status: 200, json: async () => body });
      expect(await request(7)).toEqual({ kind: "failed" });
    }
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => { throw new SyntaxError("bad json"); } });
    expect(await request(7)).toEqual({ kind: "failed" });
    fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
    expect(await request(7)).toEqual({ kind: "failed" });
  }

  fetchMock.mockResolvedValueOnce({ status: 204 });
  expect(await deleteShare(7)).toBe(true);
  expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs/7/share", { method: "DELETE", credentials: "include" });
  for (const status of [200, 500]) {
    fetchMock.mockResolvedValueOnce({ status });
    expect(await deleteShare(7)).toBe(false);
  }
  fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
  expect(await deleteShare(7)).toBe(false);
});

it("builds the share url from the origin", () => {
  expect(shareUrl("abc")).toBe(`${window.location.origin}/shared/abc`);
});

it("fetches a shared timeline without credentials", async () => {
  const timeline = {
    sourceTitle: "240518 노래방송",
    platform: "youtube",
    channelName: "아이네 Ch.",
    durationSeconds: 15158.0,
    tracks: [
      { kind: "chapter", startTime: 0.0, endTime: null, title: "오프닝", artist: null, note: null },
      { kind: "song", startTime: 872.0, endTime: 1094.0, title: "사건의 지평선", artist: "윤하", note: null },
    ],
  };
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockResolvedValueOnce({ status: 200, json: async () => timeline });
  expect(await fetchSharedTimeline("a/b? c")).toEqual({ kind: "ok", timeline });
  expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/shared/a%2Fb%3F%20c", { method: "GET" });

  const nullable = { sourceTitle: null, platform: null, channelName: null, durationSeconds: null, tracks: [] };
  fetchMock.mockResolvedValueOnce({ status: 200, json: async () => nullable });
  expect(await fetchSharedTimeline("t")).toEqual({ kind: "ok", timeline: nullable });
  const withNote = { ...timeline, platform: "upload", tracks: [{ ...timeline.tracks[1], note: "메모" }] };
  fetchMock.mockResolvedValueOnce({ status: 200, json: async () => withNote });
  expect(await fetchSharedTimeline("t")).toEqual({ kind: "ok", timeline: withNote });

  fetchMock.mockResolvedValueOnce({ status: 404 });
  expect(await fetchSharedTimeline("missing")).toEqual({ kind: "notFound" });
  fetchMock.mockResolvedValueOnce({ status: 500 });
  expect(await fetchSharedTimeline("t")).toEqual({ kind: "failed" });
  const invalidTracks = [
    null,
    ...[{ kind: "talk" }, { startTime: "0" }, { endTime: "1" }, { title: null }, { artist: 1 }, { note: 1 }]
      .map((overrides) => ({ ...timeline.tracks[0], ...overrides })),
  ];
  const invalidBodies = [
    null,
    ...[{ sourceTitle: 1 }, { platform: "other" }, { channelName: 1 }, { durationSeconds: "1" }, { tracks: null }]
      .map((overrides) => ({ ...timeline, ...overrides })),
    ...invalidTracks.map((track) => ({ ...timeline, tracks: [track] })),
  ];
  for (const body of invalidBodies) {
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => body });
    expect(await fetchSharedTimeline("t")).toEqual({ kind: "failed" });
  }
  fetchMock.mockResolvedValueOnce({ status: 200, json: async () => { throw new SyntaxError("bad json"); } });
  expect(await fetchSharedTimeline("t")).toEqual({ kind: "failed" });
  fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
  expect(await fetchSharedTimeline("t")).toEqual({ kind: "failed" });
});
