import { describe, expect, it } from "vitest";

import { isTrack, isTrackList, sortTracks, type Track } from "./tracks";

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
