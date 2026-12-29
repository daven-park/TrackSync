import { expect, it } from "vitest";

import type { Segment } from "./segments";

import {
  aggregateBars,
  compareAggregations,
  defaultSpan,
  describeLabels,
  detailBarCount,
  detailSpans,
  followViewStart,
  keyPreview,
  laneIntervals,
  normalizeRelative,
  overviewBarCount,
  panViewStart,
  percentile,
  recenterView,
  spanLabel,
  timeAtX,
  TOOLTIP,
  TOOLTIP_ALIGN,
  tooltipAnchor,
} from "./waveform";

it("describes the labels at a moment", () => {
  expect(describeLabels([])).toBe("미분류");
  expect(describeLabels(["singing"])).toBe("완곡 가창");
  expect(describeLabels(["singing", "bgm", "talk"])).toBe("완곡 가창 + BGM + 대화/소통");
  expect(describeLabels(["talk", "singing"])).toBe("대화/소통 + 완곡 가창");
});

it("anchors a tooltip inside the waveform", () => {
  expect(tooltipAnchor(-0.1)).toEqual({ left: 0, align: "start" });
  expect(tooltipAnchor(0.25)).toEqual({ left: 25, align: "start" });
  const third = tooltipAnchor(1 / 3);
  expect(third.left).toBeCloseTo(100 / 3, 9);
  expect(third.align).toBe("center");
  expect(tooltipAnchor(0.5)).toEqual({ left: 50, align: "center" });
  expect(tooltipAnchor(0.75)).toEqual({ left: 75, align: "end" });
  expect(tooltipAnchor(1.2)).toEqual({ left: 100, align: "end" });
  expect(TOOLTIP_ALIGN).toEqual({
    start: "translate-x-0",
    center: "-translate-x-1/2",
    end: "-translate-x-full",
  });
  expect(TOOLTIP).toBe(
    "pointer-events-none absolute -top-1 z-20 -translate-y-full w-max max-w-[66%] whitespace-normal break-keep rounded-md px-2 py-1 text-xs font-medium",
  );
});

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

it("clips and merges one label's segments into lane intervals", () => {
  const original = structuredClone(F1_SEGMENTS);
  expect(laneIntervals(F1_SEGMENTS, "singing", 0, 25.4)).toEqual([
    { start: 0, end: 5 },
    { start: 8, end: 25.4 },
  ]);
  const talk = laneIntervals(F1_SEGMENTS, "talk", 0, 25.4);
  expect(talk).toEqual([
    { start: 6.5, end: 7.5 },
    { start: 10, end: 16 },
  ]);
  expect(laneIntervals(F1_SEGMENTS, "bgm", 0, 25.4)).toEqual([
    { start: 6, end: 7 },
    { start: 12, end: 14 },
  ]);
  expect(laneIntervals(F1_SEGMENTS, "humming", 0, 25.4)).toEqual([]);
  expect(laneIntervals(F1_SEGMENTS, "singing", 10, 13)).toEqual([{ start: 10, end: 13 }]);
  expect(laneIntervals(F1_SEGMENTS, "talk", 10, 13)).toEqual([{ start: 10, end: 13 }]);
  expect(laneIntervals(F1_SEGMENTS, "bgm", 10, 13)).toEqual([{ start: 12, end: 13 }]);

  const singing = (startTime: number, endTime: number): Segment => ({
    label: "singing",
    startTime,
    endTime,
    confidence: null,
  });
  expect(laneIntervals([singing(0, 5), singing(5, 10)], "singing", 0, 10)).toEqual([
    { start: 0, end: 10 },
  ]);
  const invalid = [singing(3, 3), singing(NaN, 5), singing(2, 4)];
  expect(laneIntervals(invalid, "singing", 0, 10)).toEqual([{ start: 2, end: 4 }]);
  expect(laneIntervals([...F1_SEGMENTS].reverse(), "talk", 0, 25.4)).toEqual(talk);
  expect(F1_SEGMENTS).toEqual(original);
});

const V = Object.freeze([0, 100, 50, 50, 10, 20, 30, 40]);

it("steps the preview with arrow, home and end keys", () => {
  expect(keyPreview("ArrowRight", false, 1000, 3600)).toBe(1005);
  expect(keyPreview("ArrowRight", true, 1000, 3600)).toBe(1060);
  expect(keyPreview("ArrowLeft", false, 1000, 3600)).toBe(995);
  expect(keyPreview("ArrowLeft", true, 1000, 3600)).toBe(940);
  expect(keyPreview("ArrowLeft", true, 30, 3600)).toBe(0);
  expect(keyPreview("ArrowRight", false, 3599, 3600)).toBe(3600);
  expect(keyPreview("Home", false, 1000, 3600)).toBe(0);
  expect(keyPreview("End", false, 1000, 3600)).toBe(3600);
  expect(keyPreview("PageUp", false, 1000, 3600)).toBeNull();
});

it("maps pointer x to time and pans the window", () => {
  const view = { start: 1200, span: 600 };
  expect(timeAtX(100, 600, view, 3600)).toBeCloseTo(1300, 3);
  expect(timeAtX(-20, 600, view, 3600)).toBeCloseTo(1200, 3);
  expect(timeAtX(700, 600, view, 3600)).toBeCloseTo(1800, 3);
  expect(timeAtX(200, 300, view, 1500)).toBeCloseTo(1500, 3);
  expect(timeAtX(100, 300, view, 3600)).toBeCloseTo(1400, 3);

  expect(panViewStart(1200, 36, 360, 3600, 600)).toBeCloseTo(1560, 3);
  expect(panViewStart(1200, -200, 360, 3600, 600)).toBeCloseTo(0, 3);
  expect(panViewStart(2900, 100, 360, 3600, 600)).toBeCloseTo(3000, 3);

  for (const width of [0, -1]) {
    expect(timeAtX(100, width, view, 3600)).toBeCloseTo(1200, 3);
    expect(panViewStart(1200, 36, width, 3600, 600)).toBeCloseTo(1200, 3);
  }
});

it("aggregates seconds into bars by max, median, p95 and rms", () => {
  expect(aggregateBars(V, 0, 8, 4, "max")).toEqual([100, 50, 20, 40]);
  expect(aggregateBars(V, 0, 8, 4, "median")).toEqual([50, 50, 15, 35]);

  const p95 = aggregateBars(V, 0, 8, 4, "p95");
  expect(p95).toHaveLength(4);
  expect(p95[0]).toEqual(95);
  expect(p95[1]).toEqual(50);
  expect(p95[2]).toBeCloseTo(19.5, 4);
  expect(p95[3]).toBeCloseTo(39.5, 4);

  const rms = aggregateBars(V, 0, 8, 4, "rms");
  expect(rms).toHaveLength(4);
  for (const [index, value] of [94.98284, 50, 16.60488, 36.60488].entries()) {
    expect(rms[index]).toBeCloseTo(value, 4);
  }
});

it("keeps missing seconds as null and never makes more bars than seconds", () => {
  expect(aggregateBars(V.slice(0, 6), 0, 8, 4, "max")).toEqual([100, 50, 20, null]);
  expect(aggregateBars([0, null, 50, 50], 0, 4, 2, "max")).toEqual([0, 50]);
  expect(aggregateBars([null, null, 50, 50], 0, 4, 2, "rms")).toEqual([null, 50]);
  expect(aggregateBars([null, 50], 0, 2, 1, "rms")).toEqual([50]);
  expect(aggregateBars(V, 2, 5, 10, "max")).toEqual([50, 50, 10]);
  expect(aggregateBars(V, -0.5, 4.5, 4, "max")).toEqual([null, 100, 50, 50]);
  expect(aggregateBars([0, 0], 0, 2, 1, "rms")).toEqual([0]);
  expect(aggregateBars(V, 3, 3, 4, "max")).toEqual([]);

  expect(percentile(V, 5)).toBeCloseTo(3.5, 4);
  expect(percentile(V, 50)).toEqual(35);
  expect(percentile(V, 95)).toBeCloseTo(82.5, 4);
  expect(percentile([], 50)).toEqual(null);
});

it("compares the raw and bar distributions for each method", () => {
  const comparison = compareAggregations(V, 4);
  expect(Object.keys(comparison).sort()).toEqual(["max", "median", "p95", "raw", "rms"]);

  const expected = [
    ["raw", 3.5, 35, 82.5],
    ["max", 23, 45, 92.5],
    ["median", 18, 42.5, 50],
    ["p95", 22.5, 44.75, 88.25],
    ["rms", 19.60488, 43.30244, 88.23541],
  ] as const;
  for (const [method, p5, p50, p95] of expected) {
    expect(comparison[method].p5).toBeCloseTo(p5, 4);
    expect(comparison[method].p50).toBeCloseTo(p50, 4);
    expect(comparison[method].p95).toBeCloseTo(p95, 4);
  }

  const missing = compareAggregations([null, 0, 100], 3);
  for (const distribution of [missing.raw, missing.max]) {
    expect(distribution.p5).toBeCloseTo(5, 4);
    expect(distribution.p50).toBeCloseTo(50, 4);
    expect(distribution.p95).toBeCloseTo(95, 4);
  }

  const grouped = compareAggregations([0, 100, null, 50], 2);
  expect(grouped.max.p50).toBeCloseTo(75, 4);

  const empty = compareAggregations([], 4);
  for (const [method] of expected) {
    expect(empty[method]).toEqual({ p5: null, p50: null, p95: null });
  }
});

it("stretches bar heights between the broadcast p5 and p95", () => {
  const values = Object.freeze([100, 50, 20, 40, null]);
  const normalized = normalizeRelative(values, 3.5, 82.5);
  expect(normalized).toHaveLength(5);
  expect(normalized[0]).toEqual(100);
  expect(normalized[1]).toBeCloseTo(58.86076, 4);
  expect(normalized[2]).toBeCloseTo(20.88608, 4);
  expect(normalized[3]).toBeCloseTo(46.20253, 4);
  expect(normalized[4]).toEqual(null);
  expect(values).toEqual([100, 50, 20, 40, null]);

  const narrowValues = Object.freeze([10]);
  const unchanged = normalizeRelative(narrowValues, 50, 50.5);
  expect(unchanged).toEqual([10]);
  expect(unchanged).not.toBe(narrowValues);

  expect(normalizeRelative([0, 50, 50.5, 51], 50, 51)).toEqual([0, 0, 50, 100]);
});

it("sizes overview and detail bars from the rendered width", () => {
  expect(overviewBarCount(null)).toBe(240);
  expect(overviewBarCount(0)).toBe(240);
  expect(overviewBarCount(-1)).toBe(240);
  expect(overviewBarCount(100)).toBe(48);
  expect(overviewBarCount(375)).toBe(62);
  expect(overviewBarCount(1440)).toBe(240);
  expect(overviewBarCount(1920)).toBe(320);

  expect(detailBarCount(600, 1200)).toBe(150);
  expect(detailBarCount(1800, 1440)).toBe(180);
  expect(detailBarCount(60, 375)).toBe(46);
  expect(detailBarCount(60, 3)).toBe(1);
  expect(detailBarCount(600, 343)).toBe(42);
  expect(detailBarCount(120, 0)).toBe(120);
  expect(detailBarCount(120, null)).toBe(120);
  expect(detailBarCount(900.5, null)).toBe(600);
  expect(detailBarCount(45.2, null)).toBe(46);
});

it("lists the detail spans and keeps the centre when zooming", () => {
  expect(detailSpans(900)).toEqual([60, 120, 300, 600, 900]);
  expect(detailSpans(3600)).toEqual([60, 120, 300, 600, 1800, 3600]);
  expect(detailSpans(600)).toEqual([60, 120, 300, 600]);
  expect(detailSpans(45)).toEqual([45]);
  expect(defaultSpan(3600)).toBe(600);
  expect(defaultSpan(45)).toBe(45);
  expect(spanLabel(60, 3600)).toBe("1분");
  expect(spanLabel(1800, 3600)).toBe("30분");
  expect(spanLabel(900, 900)).toBe("전체");

  const view = { start: 1200, span: 600 };
  expect(recenterView(view, 60, 3600)).toEqual({ start: 1470, span: 60 });
  expect(recenterView(view, 3600, 3600)).toEqual({ start: 0, span: 3600 });
  expect(recenterView({ start: 3540, span: 60 }, 600, 3600)).toEqual({
    start: 3000,
    span: 600,
  });
});

it("pages the detail view to follow the playhead", () => {
  const view = { start: 940, span: 600 };
  expect(followViewStart({ start: 0, span: 600 }, 1000, 3600)).toBe(940);
  expect(followViewStart(view, 1700, 3600)).toBe(1640);
  expect(followViewStart(view, 1200, 3600)).toBe(940);
  expect(followViewStart(view, null, 3600)).toBe(940);
  expect(followViewStart(view, 940, 3600)).toBe(940);
  expect(followViewStart(view, 1480, 3600)).toBe(940);
  expect(followViewStart(view, 1480.1, 3600)).toBeCloseTo(1420.1, 3);
  expect(followViewStart(view, 100, 3600)).toBe(40);
  expect(followViewStart(view, 10, 3600)).toBe(0);
  expect(followViewStart({ start: 3000, span: 600 }, 3590, 3600)).toBe(3000);
});
