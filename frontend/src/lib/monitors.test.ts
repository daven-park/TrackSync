import { afterEach, expect, it, vi } from "vitest";
import { API_URL } from "./auth";
import { fetchMonitors, startMonitor, stopMonitor, STOP_REASON_LABEL } from "./monitors";

afterEach(() => vi.unstubAllGlobals());

const monitor = {
  jobId: 41, url: "https://www.youtube.com/watch?v=liveStream1", title: "노래방송",
  channelName: "Ine", thumbnailUrl: null, status: "recording", startedAt: "2026-12-05T12:00:00Z",
  endedAt: null, stopReason: null, detectedSegments: 2, lastDetectedSeconds: null, maxSeconds: 28800,
};

it("fetches monitors with credentials and validates every response field", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const items of [[], [monitor], ...["ended", "stopped", "limit", "interrupted"].map((stopReason) => [{
    ...monitor, title: null, channelName: null, thumbnailUrl: "https://img/live.jpg", status: "done",
    endedAt: "2026-12-05T13:00:00Z", stopReason, lastDetectedSeconds: 1834,
  }])]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ items })));
    expect(await fetchMonitors()).toEqual({ kind: "ok", items });
    expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/monitors`, { credentials: "include" });
  }
  const invalidFields = {
    jobId: "41", url: null, title: 1, channelName: 1, thumbnailUrl: 1, status: "unknown",
    startedAt: null, endedAt: 1, stopReason: "unknown", detectedSegments: "2", lastDetectedSeconds: "1", maxSeconds: null,
  };
  for (const body of [null, {}, { items: {} }, { items: [null] },
    ...Object.entries(invalidFields).map(([key, value]) => ({ items: [{ ...monitor, [key]: value }] })),
  ]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body)));
    expect(await fetchMonitors()).toEqual({ kind: "failed" });
  }
  for (const [status, kind] of [[401, "signedOut"], [500, "failed"], [201, "failed"]]) {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: Number(status) }));
    expect(await fetchMonitors()).toEqual({ kind });
  }
  fetchMock.mockResolvedValueOnce(new Response("invalid JSON"));
  expect(await fetchMonitors()).toEqual({ kind: "failed" });
  fetchMock.mockRejectedValueOnce(new TypeError("offline"));
  expect(await fetchMonitors()).toEqual({ kind: "failed" });
  expect(STOP_REASON_LABEL).toEqual({ ended: "방송 종료", stopped: "직접 중지", limit: "8시간 도달", interrupted: "서버 재시작" });
});

it("starts and stops monitors with the contracted status results and requests", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(monitor), { status: 201 }));
  expect(await startMonitor(monitor.url)).toEqual({ kind: "ok", monitor });
  expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/monitors`, {
    method: "POST", credentials: "include", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url: monitor.url, consent: true }),
  });
  for (const detail of ["consent is required", "invalid YouTube URL", "not a live stream"]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ detail }), { status: 422 }));
    expect(await startMonitor(monitor.url)).toEqual({ kind: "invalid", detail });
  }
  for (const [status, kind] of [[409, "busy"], [403, "unverified"], [401, "failed"], [500, "failed"], [200, "failed"]]) {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: Number(status) }));
    expect(await startMonitor(monitor.url)).toEqual({ kind });
  }
  for (const body of [null, {}, { detail: 42 }]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body), { status: 422 }));
    expect(await startMonitor(monitor.url)).toEqual({ kind: "failed" });
  }
  fetchMock.mockResolvedValueOnce(new Response("{}", { status: 201 }));
  expect(await startMonitor(monitor.url)).toEqual({ kind: "failed" });
  fetchMock.mockResolvedValueOnce(new Response("invalid JSON", { status: 201 }));
  expect(await startMonitor(monitor.url)).toEqual({ kind: "failed" });
  fetchMock.mockRejectedValueOnce(new TypeError("offline"));
  expect(await startMonitor(monitor.url)).toEqual({ kind: "failed" });
  for (const status of [202, 200, 401, 404, 409, 500]) {
    fetchMock.mockResolvedValueOnce(new Response(null, { status }));
    expect(await stopMonitor(41)).toBe(status === 202);
    expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/monitors/41/stop`, { method: "POST", credentials: "include" });
  }
  fetchMock.mockRejectedValueOnce(new TypeError("offline"));
  expect(await stopMonitor(41)).toBe(false);
});
