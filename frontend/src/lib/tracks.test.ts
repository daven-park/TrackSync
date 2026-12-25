import { afterEach, describe, expect, it, vi } from "vitest";

import { createTrack, deleteTrack, isTrack, isTrackList, matchesTrackQuery, singingSeconds, sortTracks, trackAtTime, type Track, updateTrack } from "./tracks";

function track(overrides: Partial<Track> = {}): Track {
  return {
    id: 1,
    startTime: 874,
    endTime: 1096,
    title: "사건의 지평선",
    artist: "윤하",
    note: null,
    confidence: null,
    kind: "song", method: "manual",
    ...overrides,
  };
}

it("matches a track by title or artist", () => {
  expect(matchesTrackQuery(track(), "윤하")).toBe(true);
  expect(matchesTrackQuery(track(), " 지평선 ")).toBe(true);
  expect(matchesTrackQuery(track({ artist: "Yunha" }), "YUNHA")).toBe(true);
  expect(matchesTrackQuery(track({ title: "Hype Boy", artist: null }), "HYPE")).toBe(true);
  expect(matchesTrackQuery(track(), "없는곡")).toBe(false);
  expect(matchesTrackQuery(track({ artist: null }), "윤하")).toBe(false);
  expect(matchesTrackQuery(track({ title: null }), "윤하")).toBe(false);
  for (const value of [track(), track({ artist: null }), track({ title: null, artist: null })]) {
    expect(matchesTrackQuery(value, "")).toBe(true);
    expect(matchesTrackQuery(value, "   ")).toBe(true);
  }
});

describe("track guards", () => {
  it("narrows track bodies", () => {
    expect(isTrack(track())).toBe(true);
    expect(isTrack(track({ endTime: null, title: null, artist: null, confidence: 0.9, method: "embedding" }))).toBe(true);
    expect(isTrack(track({ kind: "song", method: "segment" }))).toBe(true);
    expect(isTrack(track({ note: "감동 레전드 구간 😭" }))).toBe(true);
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
      { ...track(), note: 5 },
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

describe("singingSeconds", () => {
  it("sums the lengths of tracks that have an end", () => {
    const tracks = [
      track({ id: 1, startTime: 100, endTime: 3700 }),
      track({ id: 2, startTime: 4000, endTime: 6880 }),
      track({ id: 3, startTime: 7000, endTime: null }),
    ];
    expect(singingSeconds(tracks)).toBe(6480);
    expect(singingSeconds([track({ endTime: null })])).toBe(0);
    expect(singingSeconds([])).toBe(0);
  });
});

describe("trackAtTime", () => {
  it("finds the track playing at a given time", () => {
    const withEnd = track({ id: 1, startTime: 100, endTime: 200 });
    const noEndWithNext = track({ id: 2, startTime: 200, endTime: null });
    const lastNoEnd = track({ id: 3, startTime: 300, endTime: null });
    const tracks = [lastNoEnd, withEnd, noEndWithNext]; // out of order: trackAtTime must sort itself

    // before the first track starts
    expect(trackAtTime(tracks, 50, null)).toBeNull();
    // inside a track that has an end time
    expect(trackAtTime(tracks, 150, null)?.id).toBe(1);
    // at its end boundary: the next track (endTime is exclusive)
    expect(trackAtTime(tracks, 200, null)?.id).toBe(2);
    // no end time, but a next track: extends up to (not including) the next track's start
    expect(trackAtTime(tracks, 250, null)?.id).toBe(2);
    expect(trackAtTime(tracks, 299, null)?.id).toBe(2);
    // the last track, no end time, duration known: extends to the duration
    expect(trackAtTime(tracks, 300, 400)?.id).toBe(3);
    expect(trackAtTime(tracks, 399, 400)?.id).toBe(3);
    expect(trackAtTime(tracks, 400, 400)).toBeNull();
    // the last track, no end time, duration unknown: extends forever
    expect(trackAtTime(tracks, 100_000, null)?.id).toBe(3);
    // no tracks at all
    expect(trackAtTime([], 10, null)).toBeNull();
  });
});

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

  it("shows Korean messages for the known validation errors", async () => {
    const known = [
      ["endTime must be greater than startTime", "끝 시각은 시작 시각보다 늦어야 해요"],
      ["startTime must be less than the video duration", "시작 시각이 영상 길이를 넘어요"],
      ["endTime must not exceed the video duration", "끝 시각이 영상 길이를 넘어요"],
    ];
    for (const [detail, message] of known) {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply({ detail }, 422)));
      expect(await createTrack(3, { startTime: 874, title: "x" })).toEqual({ kind: "invalid", message });
    }
  });

  it("never passes an unknown server string through", async () => {
    // Anything the table does not know, even a name that exists on every object, gets the generic message.
    for (const detail of ["something new went wrong", "constructor", "toString", ""]) {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(reply({ detail }, 422)));
      expect(await createTrack(3, { startTime: 874, title: "x" })).toEqual({ kind: "invalid", message: "입력값을 확인해 주세요" });
    }
  });

  it("reports validation and other failures", async () => {
    const body = { startTime: 874, title: "x" };
    const answer = (response: unknown) => {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
      return createTrack(3, body);
    };

    expect(await answer(reply({ detail: "endTime must be greater than startTime" }, 422))).toEqual({
      kind: "invalid",
      message: "끝 시각은 시작 시각보다 늦어야 해요",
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

describe("updateTrack", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("patches only the given keys", async () => {
    const saved = track({ title: "새 제목" });
    const fetchMock = vi.fn().mockResolvedValue(reply(saved));
    vi.stubGlobal("fetch", fetchMock);

    expect(await updateTrack(3, 7, { title: "새 제목" })).toEqual({ kind: "ok", track: saved });
    expect(await updateTrack(3, 7, { endTime: null, artist: null })).toEqual({ kind: "ok", track: saved });

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://localhost:8000/jobs/3/tracks/7");
    expect(init).toMatchObject({ method: "PATCH", credentials: "include" });
    expect(JSON.parse(init.body)).toEqual({ title: "새 제목" }); // a key that is left out stays as it is
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ endTime: null, artist: null }); // null clears it
  });
});

describe("deleteTrack", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("deletes a track", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 204 });
    vi.stubGlobal("fetch", fetchMock);

    expect(await deleteTrack(3, 7)).toBe(true);
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/3/tracks/7", {
      method: "DELETE",
      credentials: "include",
    });

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 404 }));
    expect(await deleteTrack(3, 7)).toBe(false);

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    expect(await deleteTrack(3, 7)).toBe(false);
  });
});

describe("track kinds", () => {
  it("narrows track kinds", () => {
    expect(isTrack({ ...track(), kind: "song" })).toBe(true);
    expect(isTrack({ ...track(), kind: "chapter", artist: null })).toBe(true);
    expect(isTrack({ ...track(), kind: "talk" })).toBe(false);
    expect(isTrack({ ...track(), kind: undefined })).toBe(false);
    expect(isTrack({ ...track(), kind: null })).toBe(false);
  });
});

describe("chapter statistics", () => {
  it("excludes chapters from singing time", () => {
    expect(singingSeconds([
      track({ startTime: 0, endTime: 90, kind: "chapter", artist: null }),
      track({ startTime: 100, endTime: 160 }),
      track({ endTime: null }),
    ])).toBe(60);
  });
});

it("validates optional song suggestions in timeline tracks", () => {
  const good = { id: "choice", title: "추천곡", artist: "가수" };
  expect(isTrack({ ...track(), suggestions: [good] })).toBe(true);
  expect(isTrack({ ...track(), suggestions: [] })).toBe(true);

  for (const suggestions of [null, {}, [null], [{ ...good, id: 1 }], [{ ...good, title: 1 }], [{ ...good, artist: 1 }]]) {
    expect(isTrack({ ...track(), suggestions })).toBe(false);
  }
});

it("accepts suggestion score and lowConfidence", () => {
  const suggestion = { id: "choice", title: "추천곡", artist: "가수" };
  for (const fields of [{}, { score: null }, { score: 0.72, lowConfidence: true }, { score: 0, lowConfidence: false }]) {
    expect(isTrack({ ...track(), suggestions: [{ ...suggestion, ...fields }] })).toBe(true);
  }
  for (const fields of [
    { score: "0.7" }, { score: Infinity }, { score: -Infinity }, { score: NaN },
    { lowConfidence: "yes" }, { lowConfidence: null },
  ]) {
    expect(isTrack({ ...track(), suggestions: [{ ...suggestion, ...fields }] })).toBe(false);
  }
});
