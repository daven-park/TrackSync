"use client";

import type { JSX } from "react";
import { AudioWaveform } from "lucide-react";
import { downsampleMax, labelAt, SEGMENT_FILL, SEGMENT_LEGEND, segmentShares, timelineEnd, UNCLASSIFIED_FILL, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { CARD } from "./ui";

type Props = {
  loudness?: number[] | null;
  tracks?: Track[];
  segments: Segment[];
  durationSeconds: number | null;
  currentTime: number | null;
  onSeek?: (seconds: number) => void;
};

export function SegmentTimeline({ segments, durationSeconds, currentTime, onSeek, loudness = null }: Props): JSX.Element | null {
  const end = timelineEnd(segments, durationSeconds);
  if (segments.length === 0 || end <= 0) return null;
  const shares = segmentShares(segments);
  const useHours = end >= 3600;
  const pct = (time: number) => `${(time / end) * 100}%`;
  const values = loudness === null ? null : downsampleMax(loudness.slice(0, Math.ceil(end)), 240);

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
        <div
          data-testid="segment-bar"
          className={`relative w-full ${values === null ? "h-14" : "h-20"}${onSeek ? " cursor-pointer" : ""}`}
          onClick={onSeek ? (event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            onSeek(Math.min(end, Math.max(0, ((event.clientX - rect.left) / rect.width) * end)));
          } : undefined}
        >
          <div className="absolute inset-0 overflow-hidden rounded-lg bg-surface-container">
            {values !== null ? (
              <svg role="img" aria-label="음량 파형" viewBox={`0 0 ${values.length} 100`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
                {values.map((value, index) => {
                  const label = labelAt(segments, ((index + 0.5) / values.length) * end);
                  const height = Math.max(2, value);
                  return <rect key={index} x={index + 0.15} width={0.7} height={height} y={(100 - height) / 2} className={label === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[label]} />;
                })}
              </svg>
            ) : segments.filter((segment) => segment.endTime > 0 && segment.startTime < end).map((segment, index) => (
              <span
                key={index}
                aria-hidden="true"
                className={`absolute inset-y-0 ${SEGMENT_LEGEND[segment.label].color} border-r border-surface-container`}
                style={{
                  left: pct(Math.max(0, segment.startTime)),
                  width: pct(Math.max(0, Math.min(end, segment.endTime) - Math.max(0, segment.startTime))),
                  opacity: segment.confidence === null ? 1 : 0.45 + 0.55 * segment.confidence,
                }}
              />
            ))}
            {currentTime !== null && (
              <span
                data-testid="segment-cursor"
                aria-hidden="true"
                className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface"
                style={{ left: pct(Math.min(end, Math.max(0, currentTime))) }}
              />
            )}
          </div>
        </div>
        <div aria-hidden="true" className="flex justify-between font-mono text-xs tabular-nums text-on-surface-variant">
          {[0, 1, 2, 3, 4].map((step) => (
            <span key={step} className={step === 1 || step === 3 ? "hidden sm:inline" : undefined}>
              {formatTimestamp((end * step) / 4, useHours)}
            </span>
          ))}
        </div>
      </div>
      {onSeek && <p className="text-sm text-on-surface-variant">막대를 누르면 그 시각으로 이동해요</p>}
      <div className="flex flex-col gap-2">
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {(["singing", "humming", "talk", "bgm"] as const).map((label) => (
            <div key={label} className="rounded-lg border border-outline-variant p-3">
              <dt className="flex items-center gap-1.5 text-xs text-on-surface-variant">
                <span aria-hidden="true" className={`size-2 shrink-0 rounded-full ${SEGMENT_LEGEND[label].color}`} />
                {SEGMENT_LEGEND[label].name}
              </dt>
              <dd className="text-lg font-semibold tabular-nums text-on-surface">{shares[label]}%</dd>
            </div>
          ))}
        </dl>
        <p className="text-xs text-on-surface-variant">분류된 시간 기준</p>
      </div>
    </section>
  );
}
