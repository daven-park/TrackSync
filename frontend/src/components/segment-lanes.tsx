import { useMemo } from "react";
import { EXCLUSIVE_PRIORITY, SEGMENT_LEGEND, type Segment } from "@/lib/segments";
import { laneIntervals } from "@/lib/waveform";

type Props = {
  segments: Segment[];
  from: number;
  to: number;
};

export function SegmentLanes({ segments, from, to }: Props) {
  const lanes = useMemo(
    () => EXCLUSIVE_PRIORITY
      .filter((label) => segments.some((s) => s.label === label))
      .map((label) => ({ label, intervals: laneIntervals(segments, label, from, to) })),
    [segments, from, to],
  );

  return (
    <div data-testid="segment-lanes" aria-hidden="true" className="flex flex-col gap-px">
      {lanes.map(({ label, intervals }) => (
        <div key={label} data-lane={label} className="relative h-1 overflow-hidden rounded-full sm:h-1.5">
          {intervals.map(({ start, end }) => (
            <span
              key={start}
              className={`absolute inset-y-0 ${SEGMENT_LEGEND[label].color}`}
              style={{
                left: `${((start - from) / (to - from)) * 100}%`,
                width: `${((end - start) / (to - from)) * 100}%`,
              }}
            />
          ))}
        </div>
      ))}
    </div>
  );
}
