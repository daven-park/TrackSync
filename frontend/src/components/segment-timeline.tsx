"use client";

import { useState, type JSX } from "react";
import { AudioWaveform, ZoomIn, ZoomOut } from "lucide-react";
import { downsampleMax, labelAt, SEGMENT_FILL, SEGMENT_LEGEND, segmentShares, timelineEnd, UNCLASSIFIED_FILL, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { BUTTON_OUTLINE_SM, CARD, FOCUS, ICON } from "./ui";

type Zoom = 1 | 2 | 4 | 8;
const ZOOM_IN: Record<Zoom, Zoom> = { 1: 2, 2: 4, 4: 8, 8: 8 };
const ZOOM_OUT: Record<Zoom, Zoom> = { 1: 1, 2: 1, 4: 2, 8: 4 };

type Props = {
  loudness?: number[] | null;
  tracks?: Track[];
  segments: Segment[];
  durationSeconds: number | null;
  currentTime: number | null;
  onSeek?: (seconds: number) => void;
};

export function SegmentTimeline({ segments, durationSeconds, currentTime, onSeek, loudness = null, tracks = [] }: Props): JSX.Element | null {
  const [zoom, setZoom] = useState<Zoom>(1);
  const [position, setPosition] = useState(0);
  const [hover, setHover] = useState<{ x: number; time: number } | null>(null);
  const end = timelineEnd(segments, durationSeconds);
  if (segments.length === 0 || end <= 0) return null;
  const shares = segmentShares(segments);
  const useHours = end >= 3600;
  const span = end / zoom;
  const viewStart = Math.min(end - span, Math.max(0, position));
  const pct = (time: number) => `${((time - viewStart) / span) * 100}%`;
  const values = loudness === null ? null : downsampleMax(loudness.slice(Math.floor(viewStart), Math.ceil(viewStart + span)), 240);
  const cursorTime = currentTime === null ? null : Math.min(end, Math.max(0, currentTime));
  const hoverLabel = hover === null ? null : labelAt(segments, hover.time);

  function changeZoom(next: Zoom) {
    setPosition(Math.min(end - end / next, viewStart));
    setZoom(next);
  }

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
        <div className="flex items-center gap-1">
          <button type="button" className={BUTTON_OUTLINE_SM} aria-label="축소" disabled={zoom === 1} onClick={() => changeZoom(ZOOM_OUT[zoom])}><ZoomOut aria-hidden="true" className={ICON} /></button>
          <span className="text-xs tabular-nums text-on-surface-variant">{zoom}×</span>
          <button type="button" className={BUTTON_OUTLINE_SM} aria-label="확대" disabled={zoom === 8} onClick={() => changeZoom(ZOOM_IN[zoom])}><ZoomIn aria-hidden="true" className={ICON} /></button>
        </div>
      </div>
      <div className="flex flex-col gap-1">
        <div
          data-testid="segment-bar"
          onMouseMove={(event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            const x = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
            setHover({ x, time: viewStart + x * span });
          }}
          onMouseLeave={() => setHover(null)}
          className={`relative w-full ${values === null ? "h-14" : "h-20"}${onSeek ? " cursor-pointer" : ""}`}
          onClick={onSeek ? (event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            onSeek(Math.min(end, Math.max(0, viewStart + ((event.clientX - rect.left) / rect.width) * span)));
          } : undefined}
        >
          <div className="absolute inset-0 overflow-hidden rounded-lg bg-surface-container">
            {values !== null ? (
              <svg role="img" aria-label="음량 파형" viewBox={`0 0 ${values.length} 100`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
                {values.map((value, index) => {
                  const label = labelAt(segments, viewStart + ((index + 0.5) / values.length) * span);
                  const height = Math.max(2, value);
                  return <rect key={index} x={index + 0.15} width={0.7} height={height} y={(100 - height) / 2} className={label === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[label]} />;
                })}
              </svg>
            ) : segments.filter((segment) => segment.endTime > viewStart && segment.startTime < viewStart + span).map((segment, index) => (
              <span
                key={index}
                aria-hidden="true"
                className={`absolute inset-y-0 ${SEGMENT_LEGEND[segment.label].color} border-r border-surface-container`}
                style={{
                  left: pct(Math.max(viewStart, segment.startTime)),
                  width: `${(Math.max(0, Math.min(viewStart + span, segment.endTime) - Math.max(viewStart, segment.startTime)) / span) * 100}%`,
                  opacity: segment.confidence === null ? 1 : 0.45 + 0.55 * segment.confidence,
                }}
              />
            ))}
            {cursorTime !== null && cursorTime >= viewStart && cursorTime <= viewStart + span && (
              <span
                data-testid="segment-cursor"
                aria-hidden="true"
                className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface"
                style={{ left: pct(cursorTime) }}
              />
            )}
          </div>
          {tracks.filter((track) => track.title && track.startTime >= viewStart && track.startTime <= viewStart + span).map((track) => (
            <button
              key={track.id}
              type="button"
              aria-label={`${track.title} ${formatTimestamp(track.startTime, useHours)}`}
              className={`absolute top-1 z-10 size-2.5 -translate-x-1/2 rounded-full bg-on-surface ring-2 ring-surface-container-lowest ${FOCUS}`}
              style={{ left: pct(track.startTime) }}
              onClick={onSeek ? (event) => { event.stopPropagation(); onSeek(track.startTime); } : undefined}
              disabled={!onSeek}
            />
          ))}
          {hover !== null && (
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -top-1 z-20 -translate-x-1/2 -translate-y-full rounded-md bg-surface-container-highest px-2 py-1 text-xs font-medium whitespace-nowrap text-on-surface"
              style={{ left: `${Math.min(95, Math.max(5, hover.x * 100))}%` }}
            >
              {formatTimestamp(hover.time, useHours)} · {hoverLabel === null ? "분류 안 됨" : SEGMENT_LEGEND[hoverLabel].name}
            </div>
          )}
        </div>
        <div aria-hidden="true" className="flex justify-between font-mono text-xs tabular-nums text-on-surface-variant">
          {[0, 1, 2, 3, 4].map((step) => (
            <span key={step} className={step === 1 || step === 3 ? "hidden sm:inline" : undefined}>
              {formatTimestamp(viewStart + (span * step) / 4, useHours)}
            </span>
          ))}
        </div>
      </div>
      {zoom > 1 && <input type="range" aria-label="보기 위치" min={0} max={end - span} step={span / 20} value={viewStart} className="w-full accent-secondary" onChange={(event) => setPosition(Number(event.target.value))} />}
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
