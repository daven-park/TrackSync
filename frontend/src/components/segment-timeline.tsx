"use client";

import type { JSX } from "react";
import { AudioWaveform } from "lucide-react";
import { SEGMENT_LEGEND, timelineEnd, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import { CARD } from "./ui";

type Props = {
  segments: Segment[];
  durationSeconds: number | null;
  currentTime: number | null;
  onSeek?: (seconds: number) => void;
};

export function SegmentTimeline({ segments, durationSeconds }: Props): JSX.Element | null {
  const end = timelineEnd(segments, durationSeconds);
  if (segments.length === 0 || end <= 0) return null;
  const useHours = end >= 3600;
  const pct = (time: number) => `${(time / end) * 100}%`;

  return (
    <section aria-label="감지 구간" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
          <AudioWaveform aria-hidden="true" className="size-5 shrink-0 text-secondary" />
          감지 구간
        </h2>
        <ul aria-label="범례" className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-on-surface-variant">
          {Object.entries(SEGMENT_LEGEND).map(([label, { name, color }]) => (
            <li key={label} className="inline-flex items-center gap-1.5">
              <span aria-hidden="true" className={`size-2.5 shrink-0 rounded-full ${color}`} />
              {name}
            </li>
          ))}
        </ul>
      </div>
      <div className="flex flex-col gap-1">
        <div data-testid="segment-bar" aria-hidden="true" className="relative h-10 w-full overflow-hidden rounded-lg bg-surface-container">
          {segments.map((segment, index) => (
            <span
              key={index}
              className={`absolute inset-y-0 ${SEGMENT_LEGEND[segment.label].color}`}
              style={{ left: pct(segment.startTime), width: pct(segment.endTime - segment.startTime) }}
            />
          ))}
        </div>
        <div aria-hidden="true" className="flex justify-between font-mono text-xs tabular-nums text-on-surface-variant">
          {[0, 1, 2, 3, 4].map((step) => (
            <span key={step}>{formatTimestamp((end * step) / 4, useHours)}</span>
          ))}
        </div>
      </div>
    </section>
  );
}
