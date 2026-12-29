import { SEGMENT_LEGEND } from "@/lib/segments";

import type { Segment } from "./segments";

export type Interval = { start: number; end: number };

export function laneIntervals(
  segments: Segment[],
  label: Segment["label"],
  from: number,
  to: number,
): Interval[] {
  const clipped: Interval[] = [];
  for (const segment of segments) {
    if (segment.label !== label) continue;
    const start = Math.max(segment.startTime, from);
    const end = Math.min(segment.endTime, to);
    if (end > start) clipped.push({ start, end });
  }
  clipped.sort((a, b) => a.start - b.start);

  const merged: Interval[] = [];
  for (const interval of clipped) {
    const last = merged.at(-1);
    if (last && interval.start <= last.end) {
      last.end = Math.max(last.end, interval.end);
    } else {
      merged.push(interval);
    }
  }
  return merged;
}

export type TooltipAlign = "start" | "center" | "end";

export function tooltipAnchor(ratio: number): { left: number; align: TooltipAlign } {
  const r = Math.min(1, Math.max(0, ratio));
  return {
    left: r * 100,
    align: r < 1 / 3 ? "start" : r > 2 / 3 ? "end" : "center",
  };
}

export const TOOLTIP_ALIGN: Record<TooltipAlign, string> = {
  start: "translate-x-0",
  center: "-translate-x-1/2",
  end: "-translate-x-full",
};
export const TOOLTIP =
  "pointer-events-none absolute -top-1 z-20 -translate-y-full w-max max-w-[66%] whitespace-normal break-keep rounded-md px-2 py-1 text-xs font-medium";

export function describeLabels(labels: readonly Segment["label"][]): string {
  if (labels.length === 0) return "미분류";
  return labels.map((l) => SEGMENT_LEGEND[l].name).join(" + ");
}

export type BarMethod = "max" | "median" | "rms" | "p95";
export type Loudness = readonly (number | null)[];

export const DISPLAY_METHOD: BarMethod = "rms";
export const BAR_PITCH_PX = 6;
export const OVERVIEW_BARS = { min: 48, max: 360, fallback: 240 } as const;
export const DETAIL_MAX_BARS = 600;
export const DETAIL_MIN_BAR_PX = 8;
export const DETAIL_SPANS = [60, 120, 300, 600, 1800] as const;
export const DEFAULT_DETAIL_SPAN = 600;
export const FOLLOW_LEAD = 0.1;
export const FOLLOW_EDGE = 0.9;
export const KEY_STEP = 5;
export const KEY_STEP_LARGE = 60;
export const LONG_PRESS_MS = 500;
export const TAP_SLOP_PX = 4;

export type View = { start: number; span: number };

export function overviewBarCount(width: number | null): number {
  if (width === null || width <= 0) return OVERVIEW_BARS.fallback;
  const count = Math.floor(width / BAR_PITCH_PX);
  return Math.min(OVERVIEW_BARS.max, Math.max(OVERVIEW_BARS.min, count));
}

export function detailBarCount(span: number, width: number | null): number {
  const widthLimit =
    width !== null && width > 0 ? Math.max(1, Math.floor(width / DETAIL_MIN_BAR_PX)) : Infinity;
  return Math.min(DETAIL_MAX_BARS, Math.ceil(span), widthLimit);
}

export function detailSpans(end: number): number[] {
  return [...DETAIL_SPANS.filter((s) => s < end), end];
}

export function defaultSpan(end: number): number {
  return detailSpans(end).includes(DEFAULT_DETAIL_SPAN) ? DEFAULT_DETAIL_SPAN : end;
}

export function spanLabel(span: number, end: number): string {
  return span === end ? "전체" : `${span / 60}분`;
}

export function recenterView(view: View, span: number, end: number): View {
  const center = view.start + view.span / 2;
  return { start: Math.min(end - span, Math.max(0, center - span / 2)), span };
}

export function followViewStart(view: View, time: number | null, end: number): number {
  const { start, span } = view;
  if (time === null || (start <= time && time <= start + FOLLOW_EDGE * span)) {
    return start;
  }
  return Math.min(end - span, Math.max(0, time - FOLLOW_LEAD * span));
}

export function timeAtX(x: number, width: number, view: View, end: number): number {
  if (width <= 0) return view.start;
  const fraction = Math.min(width, Math.max(0, x)) / width;
  return Math.min(end, Math.max(0, view.start + fraction * view.span));
}

export function panViewStart(
  start: number,
  dx: number,
  width: number,
  end: number,
  span: number,
): number {
  if (width <= 0) return start;
  return Math.min(end - span, Math.max(0, start + (dx * end) / width));
}

export function keyPreview(
  key: string,
  shift: boolean,
  base: number,
  end: number,
): number | null {
  if (key === "Home") return 0;
  if (key === "End") return end;
  if (key !== "ArrowRight" && key !== "ArrowLeft") return null;

  const step = shift ? KEY_STEP_LARGE : KEY_STEP;
  const next = key === "ArrowRight" ? base + step : base - step;
  return Math.min(end, Math.max(0, next));
}

export function percentile(values: readonly number[], p: number): number | null {
  if (values.length === 0) return null;

  const sorted = [...values].sort((left, right) => left - right);
  const position = (p / 100) * (sorted.length - 1);
  const lowerIndex = Math.floor(position);
  const lower = sorted[lowerIndex];
  const upper = sorted[Math.ceil(position)];
  return lower + (upper - lower) * (position - lowerIndex);
}

function summarizeBar(values: number[], method: BarMethod): number | null {
  if (values.length === 0) return null;

  switch (method) {
    case "max": {
      let max = values[0];
      for (const value of values) max = Math.max(max, value);
      return max;
    }
    case "median":
      return percentile(values, 50);
    case "p95":
      return percentile(values, 95);
    case "rms": {
      // 저장값 기준 에너지 평균
      let energy = 0;
      for (const value of values) {
        const db = value > 0 ? 0.6 * value - 60 : -60;
        energy += 10 ** (db / 10);
      }
      const mean = energy / values.length;
      return Math.min(100, Math.max(0, (10 * Math.log10(mean) + 60) / 0.6));
    }
  }
}

export function aggregateBars(
  loudness: Loudness,
  from: number,
  to: number,
  bars: number,
  method: BarMethod,
): (number | null)[] {
  const first = Math.floor(from);
  const last = Math.ceil(to);
  const count = last - first;
  if (count <= 0) return [];

  const n = Math.min(bars, count);
  return Array.from({ length: n }, (_, i) => {
    const start = first + Math.floor(i * count / n);
    const end = first + Math.floor((i + 1) * count / n);
    const values: number[] = [];
    for (let k = Math.max(0, start); k < Math.min(end, loudness.length); k++) {
      const value = loudness[k];
      if (typeof value === "number") values.push(value);
    }
    return summarizeBar(values, method);
  });
}

export type Distribution = { p5: number | null; p50: number | null; p95: number | null };

function summarizeDistribution(values: Loudness): Distribution {
  const samples = values.filter((value) => value !== null);
  return {
    p5: percentile(samples, 5),
    p50: percentile(samples, 50),
    p95: percentile(samples, 95),
  };
}

export function compareAggregations(
  loudness: Loudness,
  bars: number,
): Record<"raw" | BarMethod, Distribution> {
  const forMethod = (method: BarMethod) =>
    summarizeDistribution(aggregateBars(loudness, 0, loudness.length, bars, method));

  return {
    raw: summarizeDistribution(loudness),
    max: forMethod("max"),
    median: forMethod("median"),
    rms: forMethod("rms"),
    p95: forMethod("p95"),
  };
}

export function normalizeRelative(
  values: readonly (number | null)[],
  lo: number,
  hi: number,
): (number | null)[] {
  const range = hi - lo;
  if (range < 1) return [...values];

  return values.map((value) =>
    value === null ? null : Math.min(1, Math.max(0, (value - lo) / range)) * 100,
  );
}
