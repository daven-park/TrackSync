import { afterEach, expect, it, vi } from "vitest";
import { API_URL } from "./auth";
import { fetchNotifications, markAllRead, NOTIFICATION_TEXT } from "./notifications";

afterEach(() => vi.unstubAllGlobals());

const notice = { id: 41, kind: "job_done", jobId: 12, jobTitle: "240518 노래방송", createdAt: "2026-12-05T01:02:03Z", read: false };
const list = { unreadCount: 3, items: [notice] };

it("accepts stream_song notifications and shows the detection text", async () => {
  const body = { unreadCount: 1, items: [{ ...notice, kind: "stream_song" }] };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(body))));
  const result = await fetchNotifications();
  expect(result).toEqual(body);
  if (result) {
    expect(NOTIFICATION_TEXT[result.items[0].kind]).toBe("실시간 모니터가 노래 구간을 감지했어요");
  }
});

it("fetches and checks the notification list", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const body of [list, { unreadCount: 0, items: [] }, {
    unreadCount: 1, items: [notice, { ...notice, kind: "job_partial", jobTitle: null, read: true }, { ...notice, kind: "job_failed" }],
  }]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body)));
    expect(await fetchNotifications()).toEqual(body);
    expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/notifications`, { credentials: "include" });
  }
  const invalid = [
    null, {}, { ...list, unreadCount: "3" }, { ...list, items: null }, { ...list, items: {} },
    ...[null, { ...notice, id: "41" }, { ...notice, kind: "unknown" }, { ...notice, jobId: "12" },
      { ...notice, jobTitle: 1 }, { ...notice, createdAt: null }, { ...notice, read: "false" }]
      .map((item) => ({ ...list, items: [item] })),
  ];
  for (const body of invalid) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body)));
    expect(await fetchNotifications()).toBeNull();
  }
  for (const status of [401, 500, 201]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(list), { status }));
    expect(await fetchNotifications()).toBeNull();
  }
  fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  expect(await fetchNotifications()).toBeNull();
  fetchMock.mockResolvedValueOnce(new Response("invalid JSON"));
  expect(await fetchNotifications()).toBeNull();
  expect(NOTIFICATION_TEXT).toEqual({ job_done: "분석이 끝났어요", job_partial: "일부만 분석했어요", job_failed: "분석에 실패했어요", stream_song: "실시간 모니터가 노래 구간을 감지했어요" });
});

it("posts read-all and only accepts 204", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const status of [204, 200, 401, 500]) {
    fetchMock.mockResolvedValueOnce(new Response(null, { status }));
    expect(await markAllRead()).toBe(status === 204);
    expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/notifications/read-all`, { method: "POST", credentials: "include" });
  }
  fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  expect(await markAllRead()).toBe(false);
});
