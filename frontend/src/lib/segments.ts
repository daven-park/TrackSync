import { isRecord } from "./guards";

const SEGMENT_LABELS = ["singing", "humming", "talk", "bgm"] as const;

// One classified stretch of the video: the API's `SegmentOut` (specs/015), in seconds on the video's timeline.
export type Segment = {
  startTime: number;
  endTime: number;
  label: (typeof SEGMENT_LABELS)[number];
  confidence: number | null;
};

export const SEGMENT_LEGEND: Record<Segment["label"], { name: string; color: string }> = {
  singing: { name: "완곡 가창", color: "bg-secondary" },
  humming: { name: "짧은 허밍/후렴", color: "bg-secondary/45" },
  talk: { name: "대화/소통", color: "bg-outline" },
  bgm: { name: "BGM", color: "bg-surface-container-highest" },
};

export const SEGMENT_FILL: Record<Segment["label"], string> = {
  singing: "fill-secondary", humming: "fill-secondary/45", talk: "fill-outline", bgm: "fill-surface-container-highest",
};
export const UNCLASSIFIED_FILL = "fill-outline-variant";

export function isLoudness(value: unknown): value is number[] {
  return Array.isArray(value) && value.every(
    (item: unknown) => typeof item === "number" && Number.isInteger(item) && item >= 0 && item <= 100,
  );
}

export function downsampleMax(values: number[], bars: number): number[] {
  if (values.length <= bars) return values;
  return Array.from({ length: bars }, (_, i) => Math.max(...values.slice(
    Math.floor(i * values.length / bars), Math.floor((i + 1) * values.length / bars),
  )));
}

export function labelAt(segments: Segment[], time: number): Segment["label"] | null {
  return segments.find((segment) => segment.startTime <= time && time < segment.endTime)?.label ?? null;
}

export type SegmentShares = Record<Segment["label"], number>;

export function segmentShares(segments: Segment[]): SegmentShares {
  const shares: SegmentShares = { singing: 0, humming: 0, talk: 0, bgm: 0 };
  let total = 0;
  for (const segment of segments) {
    const duration = segment.endTime - segment.startTime;
    shares[segment.label] += duration;
    total += duration;
  }
  if (total === 0) return shares;
  for (const label of SEGMENT_LABELS) {
    shares[label] = Math.round((shares[label] / total) * 100);
  }
  return shares;
}

export function timelineEnd(segments: Segment[], durationSeconds: number | null): number {
  return durationSeconds ?? Math.max(0, ...segments.map((segment) => segment.endTime));
}

// Narrows a `SegmentOut` (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isSegment(value: unknown): value is Segment {
  return (
    isRecord(value) &&
    typeof value.startTime === "number" &&
    typeof value.endTime === "number" &&
    SEGMENT_LABELS.some((label) => label === value.label) &&
    (value.confidence === null || typeof value.confidence === "number")
  );
}

export function isSegmentList(value: unknown): value is Segment[] {
  return Array.isArray(value) && value.every(isSegment);
}

export const EXCLUSIVE_PRIORITY = ["singing", "humming", "bgm", "talk"] as const satisfies readonly Segment["label"][];

export function labelsAt(segments: Segment[], time: number): Segment["label"][] {
  return EXCLUSIVE_PRIORITY.filter((label) =>
    segments.some((segment) => segment.label === label && segment.startTime <= time && time < segment.endTime),
  );
}

export function exclusiveLabelAt(segments: Segment[], time: number): Segment["label"] | null {
  return labelsAt(segments, time)[0] ?? null;
}

export type SegmentCoverage = {
  durationSeconds: number;
  exclusiveSeconds: Record<Segment["label"], number>;
  unionSeconds: Record<Segment["label"], number>;
  unclassifiedSeconds: number;
  multiLabelSeconds: number;
};

export function segmentCoverage(segments: Segment[], durationSeconds: number | null): SegmentCoverage | null {
  if (durationSeconds === null || durationSeconds <= 0 || !Number.isFinite(durationSeconds)) {
    return null;
  }

  const events: { time: number; delta: number; label: Segment["label"] }[] = [];
  for (const { startTime, endTime, label } of segments) {
    const a = Math.max(startTime, 0);
    const b = Math.min(endTime, durationSeconds);
    if (b > a) {
      events.push({ time: a, delta: 1, label }, { time: b, delta: -1, label });
    }
  }
  events.sort((x, y) => x.time - y.time);

  const counts = { singing: 0, humming: 0, bgm: 0, talk: 0 };
  const exclusiveSeconds = { ...counts };
  const unionSeconds = { ...counts };
  let coveredSeconds = 0;
  let multiLabelSeconds = 0;
  let prev = 0;
  for (const { time, delta, label } of events) {
    if (time > prev) {
      const width = time - prev;
      const active = EXCLUSIVE_PRIORITY.filter((key) => counts[key] > 0);
      if (active.length > 0) {
        coveredSeconds += width;
        for (const key of active) unionSeconds[key] += width;
        exclusiveSeconds[active[0]] += width;
        if (active.length > 1) multiLabelSeconds += width;
      }
      prev = time;
    }
    counts[label] += delta;
  }

  return {
    durationSeconds,
    exclusiveSeconds,
    unionSeconds,
    unclassifiedSeconds: durationSeconds - coveredSeconds,
    multiLabelSeconds,
  };
}

export function percentOf(seconds: number, durationSeconds: number): number {
  return Math.round(seconds / durationSeconds * 100);
}
