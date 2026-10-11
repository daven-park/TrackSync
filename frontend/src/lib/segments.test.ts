import { describe, expect, it } from "vitest";

import { isSegmentList, type Segment } from "./segments";

function segment(overrides: Partial<Segment> = {}): Segment {
  return { startTime: 872, endTime: 1094.5, label: "singing", confidence: 0.91, ...overrides };
}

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
