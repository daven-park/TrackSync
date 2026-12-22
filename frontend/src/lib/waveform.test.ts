import { expect, it } from "vitest";

import { aggregateBars, percentile } from "./waveform";

const V = Object.freeze([0, 100, 50, 50, 10, 20, 30, 40]);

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
