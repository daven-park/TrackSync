import { isRecord } from "./guards";

const SEGMENT_LABELS = ["singing", "humming", "talk", "bgm"] as const;

// One classified stretch of the video: the API's `SegmentOut` (specs/015), in seconds on the video's timeline.
export type Segment = {
  startTime: number;
  endTime: number;
  label: (typeof SEGMENT_LABELS)[number];
  confidence: number | null;
};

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
