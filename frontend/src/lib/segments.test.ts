import { describe, expect, it } from "vitest";

import {
  downsampleMax, EXCLUSIVE_PRIORITY, exclusiveLabelAt, isLoudness, isSegmentList, labelAt, labelsAt, percentOf, SEGMENT_FILL, SEGMENT_LEGEND,
  segmentCoverage, segmentShares, timelineEnd, UNCLASSIFIED_FILL, type Segment,
} from "./segments";

function segment(overrides: Partial<Segment> = {}): Segment {
  return { startTime: 872, endTime: 1094.5, label: "singing", confidence: 0.91, ...overrides };
}

const F1_SEGMENTS: Segment[] = [
  { label: "singing", startTime: 0, endTime: 5, confidence: null },
  { label: "singing", startTime: 8, endTime: 30, confidence: null },
  { label: "talk", startTime: 10, endTime: 15, confidence: null },
  { label: "bgm", startTime: 12, endTime: 14, confidence: null },
  { label: "talk", startTime: 14, endTime: 16, confidence: null },
  { label: "humming", startTime: 26, endTime: 27, confidence: null },
  { label: "bgm", startTime: 6, endTime: 7, confidence: null },
  { label: "talk", startTime: 6.5, endTime: 7.5, confidence: null },
]; // D = 25.4

const E1: Segment[] = [
  { label: "singing", startTime: 0, endTime: 5, confidence: null },
  { label: "talk", startTime: 5, endTime: 10, confidence: null },
];
const E2: Segment[] = [
  { label: "singing", startTime: 0, endTime: 4, confidence: null },
  { label: "singing", startTime: 1, endTime: 5, confidence: null },
  { label: "singing", startTime: 2, endTime: 6, confidence: null },
];
const E3: Segment[] = [
  { label: "singing", startTime: 0, endTime: 1, confidence: null },
  { label: "talk", startTime: 0, endTime: 1, confidence: null },
  { label: "bgm", startTime: 0, endTime: 1, confidence: null },
];
const E4: Segment[] = [
  { label: "talk", startTime: 12, endTime: 15, confidence: null },
];
const E5: Segment[] = [];
const C1: Segment[] = [
  { label: "singing", startTime: -5, endTime: 5, confidence: null },
  { label: "talk", startTime: 8, endTime: 12, confidence: null },
];

const SEGMENTS: Segment[] = [
  segment({ startTime: 0, endTime: 600, label: "singing" }),
  segment({ startTime: 600, endTime: 900, label: "talk" }),
  segment({ startTime: 900, endTime: 1000, label: "humming" }),
  segment({ startTime: 1000, endTime: 1200, label: "bgm" }),
];

it("checks, downsamples and labels", () => {
  expect(isLoudness([0, 100])).toBe(true);
  expect(isLoudness([])).toBe(true);
  for (const value of [null, {}, "audio", [101], [-1], [1.5], ["a"], [NaN], [Infinity]]) {
    expect(isLoudness(value)).toBe(false);
  }
  expect(downsampleMax([1, 5, 2, 8, 3, 3], 3)).toEqual([5, 8, 3]);
  expect(downsampleMax([1, 9, 2, 8, 3], 2)).toEqual([9, 8]);
  const short = [1, 5];
  expect(downsampleMax(short, 3)).toBe(short);
  expect(downsampleMax(short, 2)).toBe(short);
  expect(downsampleMax([], 3)).toEqual([]);
  expect(labelAt(SEGMENTS, 0)).toBe("singing");
  expect(labelAt(SEGMENTS, 599.9)).toBe("singing");
  expect(labelAt(SEGMENTS, 600)).toBe("talk");
  expect(labelAt(SEGMENTS, 900)).toBe("humming");
  expect(labelAt(SEGMENTS, 1000)).toBe("bgm");
  expect(labelAt(SEGMENTS, 1200)).toBeNull();
  expect(labelAt(SEGMENTS, -1)).toBeNull();
  expect(labelAt([], 0)).toBeNull();
  expect(labelAt([segment({ startTime: 10, endTime: 20 })], 5)).toBeNull();
  expect(labelAt([segment({ startTime: 0, endTime: 10 }), segment({ startTime: 0, endTime: 10, label: "talk" })], 5)).toBe("singing");
  expect(SEGMENT_FILL).toEqual({
    singing: "fill-secondary", humming: "fill-secondary/45", talk: "fill-outline", bgm: "fill-surface-container-highest",
  });
  expect(UNCLASSIFIED_FILL).toBe("fill-outline-variant");
});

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

it("lists every label covering a moment in exclusive priority order", () => {
  expect(labelsAt(F1_SEGMENTS, 0)).toEqual(["singing"]);
  expect(labelsAt(F1_SEGMENTS, 4.5)).toEqual(["singing"]);
  expect(labelsAt(F1_SEGMENTS, 5)).toEqual([]);
  expect(labelsAt(F1_SEGMENTS, 5.5)).toEqual([]);
  expect(labelsAt(F1_SEGMENTS, 6.5)).toEqual(["bgm", "talk"]);
  expect(labelsAt(F1_SEGMENTS, 7)).toEqual(["talk"]);
  expect(labelsAt(F1_SEGMENTS, 7.5)).toEqual([]);
  expect(labelsAt(F1_SEGMENTS, 8.5)).toEqual(["singing"]);
  expect(labelsAt(F1_SEGMENTS, 12.5)).toEqual(["singing", "bgm", "talk"]);
  expect(labelsAt(F1_SEGMENTS, 14)).toEqual(["singing", "talk"]);
  expect(labelsAt(F1_SEGMENTS, 25.2)).toEqual(["singing"]);
  expect(labelsAt(F1_SEGMENTS, 26.5)).toEqual(["singing", "humming"]);
  expect(labelsAt(F1_SEGMENTS, -1)).toEqual([]);
  expect(labelsAt([], 0)).toEqual([]);
  expect(EXCLUSIVE_PRIORITY).toEqual(["singing", "humming", "bgm", "talk"]);
});

it("picks the highest-priority label at a moment", () => {
  expect(exclusiveLabelAt(F1_SEGMENTS, 0)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, 4.5)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, 5)).toBe(null);
  expect(exclusiveLabelAt(F1_SEGMENTS, 5.5)).toBe(null);
  expect(exclusiveLabelAt(F1_SEGMENTS, 6.5)).toBe("bgm");
  expect(exclusiveLabelAt(F1_SEGMENTS, 7)).toBe("talk");
  expect(exclusiveLabelAt(F1_SEGMENTS, 7.5)).toBe(null);
  expect(exclusiveLabelAt(F1_SEGMENTS, 8.5)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, 12.5)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, 14)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, 25.2)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, 26.5)).toBe("singing");
  expect(exclusiveLabelAt(F1_SEGMENTS, -1)).toBe(null);
  expect(exclusiveLabelAt([], 0)).toBe(null);

  const talkFirst = [
    segment({ startTime: 0, endTime: 10, label: "talk" }),
    segment({ startTime: 0, endTime: 10, label: "singing" }),
  ];
  expect(exclusiveLabelAt(talkFirst, 5)).toBe("singing");
  expect(labelAt(talkFirst, 5)).toBe("talk");
});

it("returns null without a valid length and clips segments to the video", () => {
  for (const duration of [null, 0, -1, NaN, Infinity]) {
    expect(segmentCoverage(F1_SEGMENTS, duration)).toBe(null);
  }

  for (const segments of [E4, E5]) {
    const result = segmentCoverage(segments, 10);
    expect(result?.durationSeconds).toBeCloseTo(10, 9);
    expect(result?.unionSeconds).toEqual({ singing: 0, humming: 0, bgm: 0, talk: 0 });
    expect(result?.exclusiveSeconds).toEqual({ singing: 0, humming: 0, bgm: 0, talk: 0 });
    expect(result?.unclassifiedSeconds).toBeCloseTo(10, 9);
    expect(result?.multiLabelSeconds).toBeCloseTo(0, 9);
  }

  const clipped = segmentCoverage(C1, 10);
  expect(clipped?.durationSeconds).toBeCloseTo(10, 9);
  for (const seconds of [clipped?.unionSeconds, clipped?.exclusiveSeconds]) {
    expect(seconds?.singing).toBeCloseTo(5, 9);
    expect(seconds?.humming).toBeCloseTo(0, 9);
    expect(seconds?.bgm).toBeCloseTo(0, 9);
    expect(seconds?.talk).toBeCloseTo(2, 9);
  }
  expect(clipped?.unclassifiedSeconds).toBeCloseTo(3, 9);
  expect(clipped?.multiLabelSeconds).toBeCloseTo(0, 9);
});

it("measures union, exclusive and overlapping time like the backend fixtures", () => {
  const fixtures = [
    { segments: F1_SEGMENTS, duration: 25.4, union: [22.4, 0, 3, 7], exclusive: [22.4, 0, 1, 0.5], unclassified: 1.5, multi: 6.5 },
    { segments: E1, duration: 10, union: [5, 0, 0, 5], exclusive: [5, 0, 0, 5], unclassified: 0, multi: 0 },
    { segments: E2, duration: 10, union: [6, 0, 0, 0], exclusive: [6, 0, 0, 0], unclassified: 4, multi: 0 },
    { segments: E3, duration: 1, union: [1, 0, 1, 1], exclusive: [1, 0, 0, 0], unclassified: 0, multi: 1 },
  ];
  for (const { segments, duration, union, exclusive, unclassified, multi } of fixtures) {
    const result = segmentCoverage(segments, duration);
    if (result === null) throw new Error("Expected coverage for a valid duration");
    expect(result.durationSeconds).toBeCloseTo(duration, 9);
    let unionTotal = 0;
    let exclusiveTotal = 0;
    for (const [i, label] of EXCLUSIVE_PRIORITY.entries()) {
      expect(result.unionSeconds[label]).toBeCloseTo(union[i], 9);
      expect(result.exclusiveSeconds[label]).toBeCloseTo(exclusive[i], 9);
      unionTotal += result.unionSeconds[label];
      exclusiveTotal += result.exclusiveSeconds[label];
    }
    expect(result.unclassifiedSeconds).toBeCloseTo(unclassified, 9);
    expect(result.multiLabelSeconds).toBeCloseTo(multi, 9);
    expect(exclusiveTotal + result.unclassifiedSeconds).toBeCloseTo(duration, 9);
    expect(unionTotal).toBeGreaterThanOrEqual(duration - result.unclassifiedSeconds - 1e-9);
  }
});

it("gives the same coverage whatever the segment order", () => {
  const original = segmentCoverage(F1_SEGMENTS, 25.4);
  const shuffled = [4, 0, 6, 2, 7, 5, 3, 1].map((i) => F1_SEGMENTS[i]);
  expect(segmentCoverage([...F1_SEGMENTS].reverse(), 25.4)).toEqual(original);
  expect(segmentCoverage(shuffled, 25.4)).toEqual(original);
});

it("rounds each share of the video length on its own", () => {
  expect(percentOf(22.4, 25.4)).toBe(88);
  expect(percentOf(0, 25.4)).toBe(0);
  expect(percentOf(1, 25.4)).toBe(4);
  expect(percentOf(0.5, 25.4)).toBe(2);
  expect(percentOf(1.5, 25.4)).toBe(6);
  expect(percentOf(0.1, 3600)).toBe(0);

  const thirds = [1, 1, 1].map((s) => percentOf(s, 3));
  for (const share of thirds) expect(share).toBe(33);
  expect(thirds.reduce((sum, share) => sum + share, 0)).toBe(99);

  const eighths = [1, 1, 6].map((s) => percentOf(s, 8));
  expect(eighths[0]).toBe(13);
  expect(eighths[1]).toBe(13);
  expect(eighths[2]).toBe(75);
  expect(eighths.reduce((sum, share) => sum + share, 0)).toBe(101);
});
