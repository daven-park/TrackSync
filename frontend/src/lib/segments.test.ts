import { describe, expect, it } from "vitest";

import { isSegmentList, SEGMENT_LEGEND, segmentShares, timelineEnd, type Segment } from "./segments";

function segment(overrides: Partial<Segment> = {}): Segment {
  return { startTime: 872, endTime: 1094.5, label: "singing", confidence: 0.91, ...overrides };
}

const SEGMENTS: Segment[] = [
  segment({ startTime: 0, endTime: 600, label: "singing" }),
  segment({ startTime: 600, endTime: 900, label: "talk" }),
  segment({ startTime: 900, endTime: 1000, label: "humming" }),
  segment({ startTime: 1000, endTime: 1200, label: "bgm" }),
];

it("computes label shares of the classified time", () => {
  expect(SEGMENT_LEGEND).toEqual({
    singing: { name: "완곡 가창", color: "bg-secondary" },
    humming: { name: "짧은 허밍/후렴", color: "bg-secondary/45" },
    talk: { name: "대화/소통", color: "bg-outline" },
    bgm: { name: "BGM", color: "bg-surface-container-highest" },
  });
  expect(Object.keys(SEGMENT_LEGEND)).toEqual(["singing", "humming", "talk", "bgm"]);
  expect(SEGMENT_LEGEND.humming.color).toBe("bg-secondary/45");
  const colors = Object.values(SEGMENT_LEGEND).map(({ color }) => color);
  expect(new Set(colors).size).toBe(4);
  for (const color of colors) expect(color).not.toContain("primary-container");
  expect(segmentShares(SEGMENTS)).toEqual({ singing: 50, humming: 8, talk: 25, bgm: 17 });
  expect(segmentShares([])).toEqual({ singing: 0, humming: 0, talk: 0, bgm: 0 });
  expect(segmentShares([segment({ startTime: 10, endTime: 10 })])).toEqual({ singing: 0, humming: 0, talk: 0, bgm: 0 });
  expect(segmentShares([
    segment({ startTime: 10, endTime: 20, label: "singing" }),
    segment({ startTime: 100, endTime: 110, label: "talk" }),
    segment({ startTime: 200, endTime: 220, label: "singing" }),
  ])).toEqual({ singing: 75, humming: 0, talk: 25, bgm: 0 });
});

it("finds the timeline end", () => {
  expect(timelineEnd(SEGMENTS, 3600)).toBe(3600);
  expect(timelineEnd([...SEGMENTS].reverse(), null)).toBe(1200);
  expect(timelineEnd([], null)).toBe(0);
  expect(timelineEnd(SEGMENTS, 0)).toBe(0);
});

describe("isSegmentList", () => {
  it("accepts well-formed segments", () => {
    expect(isSegmentList([])).toBe(true);
    expect(isSegmentList([segment(), segment({ label: "talk", confidence: null })])).toBe(true);
    for (const label of ["singing", "humming", "talk", "bgm"] as const) expect(isSegmentList([segment({ label })])).toBe(true);
  });

  it("rejects bad labels, times and confidence", () => {
    const bad: unknown[] = [
      null,
      "segments",
      [null],
      ["segment"],
      [{ ...segment(), label: "music" }],
      [{ ...segment(), label: undefined }],
      [{ ...segment(), startTime: "872" }],
      [{ ...segment(), startTime: null }],
      [{ ...segment(), endTime: null }], // a segment always has an end, unlike a track
      [{ ...segment(), endTime: "1094.5" }],
      [{ ...segment(), confidence: "0.9" }],
      [{ ...segment(), confidence: undefined }],
      [segment(), { startTime: 1, endTime: 2, status: "done" }], // the chunk shape this field used to have
    ];
    for (const value of bad) expect(isSegmentList(value), JSON.stringify(value)).toBe(false);
    expect(isSegmentList(segment())).toBe(false);
  });
});
