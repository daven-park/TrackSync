import { afterEach, describe, expect, it, vi } from "vitest";

import { createTrack, isTrack, isTrackList, sortTracks, type Track } from "./tracks";

function track(overrides: Partial<Track> = {}): Track {
  return {
    id: 1,
    startTime: 874,
    endTime: 1096,
    title: "사건의 지평선",
    artist: "윤하",
    confidence: null,
    method: "manual",
    ...overrides,
  };
}

describe("track guards", () => {
  it("narrows track bodies", () => {
    expect(isTrack(track())).toBe(true);
    expect(isTrack(track({ endTime: null, title: null, artist: null, confidence: 0.9, method: "embedding" }))).toBe(true);
    expect(isTrack(track({ method: "segment" }))).toBe(true);
    expect(isTrackList([track(), track({ id: 2 })])).toBe(true);
    expect(isTrackList([])).toBe(true);

    const bad: unknown[] = [
      null,
      "track",
      { ...track(), id: "1" },
      { ...track(), startTime: "874" },
      { ...track(), endTime: "1096" },
      { ...track(), title: 5 },
      { ...track(), artist: 5 },
      { ...track(), confidence: "0.9" },
      { ...track(), method: "human" },
      { ...track(), method: undefined },
    ];
    for (const value of bad) expect(isTrack(value), JSON.stringify(value)).toBe(false);
    expect(isTrackList(track())).toBe(false);
    expect(isTrackList([track(), { id: 2 }])).toBe(false);
  });
});

describe("sortTracks", () => {
  it("sorts by start time then id", () => {
    const late = track({ id: 1, startTime: 900 });
    const sameB = track({ id: 5, startTime: 100 });
    const sameA = track({ id: 3, startTime: 100 });
    const input = [late, sameB, sameA];

    expect(sortTracks(input).map((t) => t.id)).toEqual([3, 5, 1]);
    expect(input.map((t) => t.id)).toEqual([1, 5, 3]); // the input is left alone
  });
});

function reply(body: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

describe("createTrack", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("posts a new track", async () => {
    const created = track({ id: 7 });
    const fetchMock = vi.fn().mockResolvedValue(reply(created, 201));
    vi.stubGlobal("fetch", fetchMock);

    const result = await createTrack(3, { startTime: 874, title: "사건의 지평선" });

    expect(result).toEqual({ kind: "ok", track: created });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://localhost:8000/jobs/3/tracks");
    expect(init).toMatchObject({ method: "POST", credentials: "include", headers: { "Content-Type": "application/json" } });
    expect(JSON.parse(init.body)).toEqual({ startTime: 874, title: "사건의 지평선" });
  });

  it("reports validation and other failures", async () => {
    const body = { startTime: 874, title: "x" };
    const answer = (response: unknown) => {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
      return createTrack(3, body);
    };

    expect(await answer(reply({ detail: "endTime must be greater than startTime" }, 422))).toEqual({
      kind: "invalid",
      message: "endTime must be greater than startTime",
    });
    expect(await answer(reply({ detail: [{ loc: ["body", "title"], msg: "too short" }] }, 422))).toEqual({
      kind: "invalid",
      message: "입력값을 확인해 주세요",
    });
    expect(await answer(reply({ detail: 5 }, 422))).toEqual({ kind: "failed" });
    expect(await answer(reply(null, 422))).toEqual({ kind: "failed" });
    expect(await answer(reply({ detail: "boom" }, 500))).toEqual({ kind: "failed" });
    expect(await answer(reply({ id: 1 }, 201))).toEqual({ kind: "failed" }); // a body that is not a track
    expect(await answer({ ok: true, status: 201, json: async () => Promise.reject(new SyntaxError("bad json")) })).toEqual({
      kind: "failed",
    });

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    expect(await createTrack(3, body)).toEqual({ kind: "failed" });
  });
});
