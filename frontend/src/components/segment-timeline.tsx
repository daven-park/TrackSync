"use client";

import { useEffect, useEffectEvent, useRef, useMemo, useState, type JSX, type ReactNode } from "react";
import { AudioWaveform, ChevronLeft, ChevronRight, LocateFixed, ZoomIn, ZoomOut } from "lucide-react";
import { EXCLUSIVE_PRIORITY, labelsAt, percentOf, SEGMENT_LEGEND, segmentCoverage, timelineEnd, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { defaultSpan, describeLabels, detailSpans, followViewStart, recenterView, spanLabel, TOOLTIP, TOOLTIP_ALIGN, tooltipAnchor } from "@/lib/waveform";
import { SegmentLanes } from "./segment-lanes";
import { WaveformDetail } from "./waveform-detail";
import { WaveformOverview } from "./waveform-overview";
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
  const end = timelineEnd(segments, durationSeconds);
  if (segments.length === 0 || end <= 0) return null;
  const props = { segments, tracks, end, durationSeconds, currentTime, onSeek };
  return loudness === null
    ? <SegmentBlocks {...props} />
    : <SegmentWaveforms key={end} {...props} loudness={loudness} />;
}

type TimelineProps = Pick<Props, "segments" | "durationSeconds" | "currentTime" | "onSeek"> & { tracks: Track[]; end: number };

function SegmentWaveforms({ segments, tracks, end, durationSeconds, currentTime, onSeek, loudness }: TimelineProps & { loudness: number[] }) {
  const [view, setView] = useState(() => ({ start: 0, span: defaultSpan(end) }));
  const [follow, setFollow] = useState(true);
  const [lastTime, setLastTime] = useState(currentTime);
  if (currentTime !== lastTime) {
    setLastTime(currentTime);
    if (follow) setView({ ...view, start: followViewStart(view, currentTime, end) });
  }

  function onViewChange(start: number, nextFollow: boolean) {
    setView({ ...view, start });
    setFollow(nextFollow);
  }

  function moveWindow(direction: -1 | 1) {
    const target = view.start + direction * view.span / 2;
    onViewChange(Math.min(end - view.span, Math.max(0, target)), false);
  }

  const spans = detailSpans(end);
  const index = spans.indexOf(view.span);
  const controls = (
    <div className="flex items-center gap-1">
      <button type="button" className={BUTTON_OUTLINE_SM} aria-label="축소" disabled={index === spans.length - 1} onClick={() => setView(recenterView(view, spans[index + 1], end))}>
        <ZoomOut aria-hidden="true" className={ICON} />
      </button>
      <span className="text-xs tabular-nums text-on-surface-variant">{spanLabel(view.span, end)}</span>
      <button type="button" className={BUTTON_OUTLINE_SM} aria-label="확대" disabled={index === 0} onClick={() => setView(recenterView(view, spans[index - 1], end))}>
        <ZoomIn aria-hidden="true" className={ICON} />
      </button>
      {onSeek && (
        <button type="button" className={BUTTON_OUTLINE_SM} aria-pressed={follow} aria-label="현재 위치 따라가기" onClick={() => setFollow(!follow)}>
          <LocateFixed aria-hidden="true" className={ICON} />
        </button>
      )}
    </div>
  );
  const waveform = { loudness, tracks, segments, end, currentTime, view, onViewChange, onSeek };
  return (
    <SegmentCard segments={segments} durationSeconds={durationSeconds} controls={controls} unclassifiedLegend onStep={view.span < end ? moveWindow : undefined}>
      <div className="flex items-center justify-between gap-2">
        <button type="button" className={BUTTON_OUTLINE_SM} aria-label="이전 구간" disabled={view.start <= 0} onClick={() => moveWindow(-1)}>
          <ChevronLeft aria-hidden="true" className={ICON} />
        </button>
        <span className="font-mono text-xs font-medium tabular-nums text-on-surface">
          {formatTimestamp(view.start, end >= 3600)} – {formatTimestamp(view.start + view.span, end >= 3600)}
        </span>
        <button type="button" className={BUTTON_OUTLINE_SM} aria-label="다음 구간" disabled={view.start + view.span >= end} onClick={() => moveWindow(1)}>
          <ChevronRight aria-hidden="true" className={ICON} />
        </button>
      </div>
      <WaveformOverview {...waveform} />
      <SegmentLanes segments={segments} from={view.start} to={view.start + view.span} />
      <WaveformDetail {...waveform} />
      {onSeek && <p className="text-sm text-on-surface-variant">파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요</p>}
    </SegmentCard>
  );
}

function SegmentBlocks({ segments, tracks, end, durationSeconds, currentTime, onSeek }: TimelineProps) {
  const [zoom, setZoom] = useState<Zoom>(1);
  const [position, setPosition] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const useHours = end >= 3600;
  const span = end / zoom;
  const viewStart = Math.min(end - span, Math.max(0, position));
  const pct = (time: number) => `${((time - viewStart) / span) * 100}%`;
  const cursorTime = currentTime === null ? null : Math.min(end, Math.max(0, currentTime));
  const anchor = hover !== null && tooltipAnchor(hover);

  function changeZoom(next: Zoom) {
    setPosition(Math.min(end - end / next, viewStart));
    setZoom(next);
  }

  const controls = (
    <div className="flex items-center gap-1">
      <button type="button" className={BUTTON_OUTLINE_SM} aria-label="축소" disabled={zoom === 1} onClick={() => changeZoom(ZOOM_OUT[zoom])}><ZoomOut aria-hidden="true" className={ICON} /></button>
      <span className="text-xs tabular-nums text-on-surface-variant">{zoom}×</span>
      <button type="button" className={BUTTON_OUTLINE_SM} aria-label="확대" disabled={zoom === 8} onClick={() => changeZoom(ZOOM_IN[zoom])}><ZoomIn aria-hidden="true" className={ICON} /></button>
    </div>
  );
  return (
    <SegmentCard segments={segments} durationSeconds={durationSeconds} controls={controls} unclassifiedLegend={false}
      onStep={zoom === 1 ? undefined : (direction) => setPosition(Math.min(end - span, Math.max(0, viewStart + direction * span / 2)))}>
      <div className="flex flex-col gap-1">
        <div
          data-testid="segment-bar"
          onMouseMove={(event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            const x = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
            setHover(x);
          }}
          onMouseLeave={() => setHover(null)}
          className={`relative w-full h-14${onSeek ? " cursor-pointer" : ""}`}
          onClick={onSeek ? (event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            onSeek(Math.min(end, Math.max(0, viewStart + ((event.clientX - rect.left) / rect.width) * span)));
          } : undefined}
        >
          <div className="absolute inset-0 overflow-hidden rounded-lg bg-surface-container">
            {segments.filter((segment) => segment.endTime > viewStart && segment.startTime < viewStart + span).map((segment, index) => (
              <span
                key={index}
                aria-hidden="true"
                className={`absolute inset-y-0 ${SEGMENT_LEGEND[segment.label].color} border-r border-surface-container`}
                style={{
                  left: pct(Math.max(viewStart, segment.startTime)),
                  width: `${(Math.max(0, Math.min(viewStart + span, segment.endTime) - Math.max(viewStart, segment.startTime)) / span) * 100}%`,
                  zIndex: EXCLUSIVE_PRIORITY.length - EXCLUSIVE_PRIORITY.indexOf(segment.label),
                  opacity: segment.confidence === null ? 1 : 0.45 + 0.55 * segment.confidence,
                }}
              />
            ))}
            {cursorTime !== null && cursorTime >= viewStart && cursorTime <= viewStart + span && (
              <span
                data-testid="segment-cursor"
                aria-hidden="true"
                className="absolute inset-y-0 z-[5] w-0.5 -translate-x-1/2 bg-on-surface"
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
          {hover !== null && anchor && (
            <div
              aria-hidden="true"
              className={`${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface`}
              style={{ left: `${anchor.left}%` }}
            >
              {formatTimestamp(viewStart + hover * span, useHours)} · {describeLabels(labelsAt(segments, viewStart + hover * span))}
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
    </SegmentCard>
  );
}

function SegmentCard({ segments, durationSeconds, controls, children, unclassifiedLegend, onStep }: {
  onStep?: (direction: -1 | 1) => void;
  segments: Segment[];
  durationSeconds: number | null;
  controls: ReactNode;
  children: ReactNode;
  unclassifiedLegend: boolean;
}) {
  const card = useRef<HTMLElement>(null);
  const step = useEffectEvent((direction: -1 | 1) => onStep!(direction));
  const canStep = !!onStep;
  useEffect(() => {
    if (!canStep) return;
    const element = card.current!;
    let distance = 0;
    let lastStep = -Infinity;
    let previous = 0;
    function wheel(event: WheelEvent) {
      if (event.ctrlKey || event.metaKey || event.buttons || Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
      event.preventDefault();
      const now = performance.now();
      const direction = event.deltaY > 0 ? 1 : -1;
      if (direction === previous && now - lastStep < 160) return;
      if (direction !== previous) distance = 0;
      previous = direction;
      // Limit trackpad bursts while still allowing sustained scrolling or an immediate reversal.
      distance += event.deltaMode === 0 ? Math.abs(event.deltaY) : 32;
      if (distance < 32) return;
      lastStep = now;
      distance = 0;
      step(direction);
    }
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, [canStep]);

  const coverage = useMemo(() => segmentCoverage(segments, durationSeconds), [segments, durationSeconds]);
  const unclassified = coverage !== null && coverage.unclassifiedSeconds > 1e-9;
  return (
    <section ref={card} aria-label="감지 구간" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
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
          {unclassifiedLegend && (
            <li className="inline-flex items-center gap-1.5">
              <span aria-hidden="true" className="size-2.5 shrink-0 rounded-full bg-outline-variant" />
              미분류
            </li>
          )}
        </ul>
        {controls}
      </div>
      {children}
      <div className="flex flex-col gap-2">
        <dl className={`grid grid-cols-2 gap-2 ${unclassified ? "sm:grid-cols-5" : "sm:grid-cols-4"}`}>
          {(["singing", "humming", "talk", "bgm"] as const).map((label) => (
            <div key={label} className="rounded-lg border border-outline-variant p-3">
              <dt className="flex items-center gap-1.5 text-xs text-on-surface-variant">
                <span aria-hidden="true" className={`size-2 shrink-0 rounded-full ${SEGMENT_LEGEND[label].color}`} />
                {SEGMENT_LEGEND[label].name}
              </dt>
              <dd className="text-lg font-semibold tabular-nums text-on-surface">
                {coverage === null ? "—" : `${percentOf(coverage.exclusiveSeconds[label], coverage.durationSeconds)}%`}
              </dd>
            </div>
          ))}
          {unclassified && (
            <div className="rounded-lg border border-outline-variant p-3">
              <dt className="flex items-center gap-1.5 text-xs text-on-surface-variant">
                <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-outline-variant" />
                미분류
              </dt>
              <dd className="text-lg font-semibold tabular-nums text-on-surface">
                {percentOf(coverage.unclassifiedSeconds, coverage.durationSeconds)}%
              </dd>
            </div>
          )}
        </dl>
        <p className="text-xs text-on-surface-variant">
          {coverage === null ? "영상 길이를 몰라 비율을 계산하지 않았어요" : "영상 길이 기준"}
        </p>
      </div>
    </section>
  );
}
