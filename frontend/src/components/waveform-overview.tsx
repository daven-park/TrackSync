import { useMemo, useRef, useState, type PointerEvent } from "react";
import { exclusiveLabelAt, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { useElementWidth } from "@/lib/use-element-width";
import {
  aggregateBars, DISPLAY_METHOD, LONG_PRESS_MS, overviewBarCount, TAP_SLOP_PX, timeAtX, type View,
} from "@/lib/waveform";
import { LoudnessBars } from "./loudness-bars";
import { WaveformTooltip } from "./waveform-tooltip";
import { FOCUS } from "./ui";

type Gesture = {
  id: number;
  x: number;
  lastDragX: number | null;
  held: boolean;
  timer: ReturnType<typeof setTimeout> | null;
};

type Props = {
  loudness: number[];
  segments: Segment[];
  tracks: Track[];
  end: number;
  currentTime: number | null;
  view: View;
  onViewChange: (start: number, follow: boolean) => void;
  onSeek?: (seconds: number) => void;
};

export function WaveformOverview({ loudness, segments, tracks, end, currentTime, view, onViewChange, onSeek }: Props) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [hover, setHover] = useState<{ time: number; track?: Track } | null>(null);
  const bars = overviewBarCount(width);
  const { values, labels } = useMemo(() => {
    const values = aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD);
    return {
      values,
      labels: values.map((_, i) => exclusiveLabelAt(segments, ((i + 0.5) / values.length) * end)),
    };
  }, [loudness, segments, end, bars]);
  const index = hover === null ? -1 : Math.min(values.length - 1, Math.floor(hover.time / end * values.length));
  const focus = index < 0 || values[index] === null ? null : (index + 0.5) / values.length;
  const pct = (time: number) => `${(time / end) * 100}%`;
  const zoomed = view.span < end;
  const rangeStart = pct(view.start);
  const rangeEnd = pct(view.start + view.span);
  const useHours = end >= 3600;

  const gesture = useRef<Gesture | null>(null);

  function selectTime(time: number, seek: boolean) {
    if (seek) onSeek?.(time);
    const start = Math.min(end - view.span, Math.max(0, time - view.span / 2));
    onViewChange(start, seek && !!onSeek);
  }

  function finish(event: PointerEvent<HTMLDivElement>) {
    const active = gesture.current;
    if (active?.id !== event.pointerId) return;
    gesture.current = null;
    if (active.timer !== null) clearTimeout(active.timer);
    const root = event.currentTarget;
    if (root.hasPointerCapture(event.pointerId)) root.releasePointerCapture(event.pointerId);
    if (event.type !== "pointerup") return;
    const { left, width } = root.getBoundingClientRect();
    const x = event.clientX - left;
    if (active.lastDragX === x) return;
    const dragged = active.lastDragX !== null || Math.abs(x - active.x) > TAP_SLOP_PX;
    if (active.held && !dragged) return;
    selectTime(timeAtX(x, width, { start: 0, span: end }, end), !dragged);
  }

  return (
    <div
      ref={ref}
      data-testid="waveform-overview"
      onPointerLeave={() => setHover(null)}
      onPointerDown={(event) => {
        setHover(null);
        if (event.pointerType === "mouse" && event.button !== 0) return;
        if (gesture.current) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        const active: Gesture = {
          id: event.pointerId,
          x: event.clientX - event.currentTarget.getBoundingClientRect().left,
          lastDragX: null,
          held: false,
          timer: null,
        };
        if (event.pointerType === "touch" || event.pointerType === "pen") {
          active.timer = setTimeout(() => { active.held = true; }, LONG_PRESS_MS);
        }
        gesture.current = active;
      }}
      onPointerMove={(event) => {
        const active = gesture.current;
        const { left, width } = event.currentTarget.getBoundingClientRect();
        if (!active && event.buttons === 0) {
          const marker = (event.target as Element).closest<HTMLButtonElement>("button[data-track-id]");
          const track = marker ? tracks.find((t) => t.id === Number(marker.dataset.trackId)) : undefined;
          setHover({ time: track?.startTime ?? timeAtX(event.clientX - left, width, { start: 0, span: end }, end), track });
        }
        if (active?.id !== event.pointerId) return;
        const x = event.clientX - left;
        if (active.lastDragX === null && Math.abs(x - active.x) <= TAP_SLOP_PX) return;
        active.lastDragX = x;
        selectTime(timeAtX(x, width, { start: 0, span: end }, end), false);
      }}
      onPointerUp={finish}
      onPointerCancel={finish}
      onLostPointerCapture={finish}
      className="relative h-20 w-full cursor-pointer touch-pan-y select-none"
    >
      <div className="absolute inset-x-0 bottom-0 top-4 overflow-hidden rounded-t-lg bg-surface-container">
        <LoudnessBars
          name="전체 음량 파형"
          overview
          hoverRatio={focus}
          from={0}
          to={end}
          values={values}
          labels={labels}
          playedUntil={currentTime}
        />
        {zoomed && (
          <div
            data-testid="overview-window"
            aria-hidden="true"
            className="overview-range pointer-events-none absolute inset-y-0 bg-secondary/10"
            style={{ left: rangeStart, width: pct(view.span) }}
          >
            <span data-testid="overview-range-line" className="absolute inset-x-0 bottom-0 z-[3] h-0.5 bg-secondary" />
          </div>
        )}
        {currentTime !== null && (
          <span
            data-testid="overview-cursor"
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 z-[2] w-0.5 -translate-x-1/2 bg-on-surface"
            style={{ left: pct(Math.min(end, Math.max(0, currentTime))) }}
          />
        )}
      </div>
      {zoomed && (
        <div
          data-testid="overview-connector"
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-full h-4 bg-linear-to-b from-secondary/20 to-secondary/5"
          style={{ clipPath: `polygon(${rangeStart} 0, ${rangeEnd} 0, 100% 100%, 0 100%)` }}
        />
      )}
      {focus !== null && (
        <span
          data-testid="overview-focus"
          aria-hidden="true"
          className="pointer-events-none absolute top-1 z-10 size-0 -translate-x-1/2 border-x-[5px] border-t-[8px] border-x-transparent border-t-on-surface"
          style={{ left: `${focus * 100}%` }}
        />
      )}
      {hover !== null && (
        <WaveformTooltip ratio={focus ?? hover.time / end} time={hover.time} end={end} tracks={hover.track ? [hover.track] : tracks} segments={segments} loudness={loudness} />
      )}
      {tracks.filter((track) => track.title && track.startTime >= 0 && track.startTime <= end).map((track) => (
        <button
          key={track.id}
          data-track-id={track.id}
          type="button"
          aria-label={`${track.title} ${formatTimestamp(track.startTime, useHours)}`}
          className={`absolute top-1 grid size-2.5 -translate-x-1/2 place-items-center rounded-full after:size-1.5 after:rounded-full after:bg-on-surface after:ring-1 after:ring-surface-container-lowest ${FOCUS}`}
          style={{ left: pct(track.startTime) }}
          onPointerDown={(event) => event.stopPropagation()}
          onClick={(event) => { event.stopPropagation(); selectTime(track.startTime, true); }}
        />
      ))}
    </div>
  );
}
