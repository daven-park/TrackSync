import { useMemo, useRef, useState, type PointerEvent } from "react";
import { exclusiveLabelAt, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { useElementWidth } from "@/lib/use-element-width";
import {
  aggregateBars, DISPLAY_METHOD, LONG_PRESS_MS, overviewBarCount, panViewStart, TAP_SLOP_PX, timeAtX, type View,
} from "@/lib/waveform";
import { LoudnessBars } from "./loudness-bars";
import { WaveformTooltip } from "./waveform-tooltip";
import { FOCUS } from "./ui";

type Gesture = {
  id: number;
  x: number;
  start: number | null;
  moved: boolean;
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
  const useHours = end >= 3600;

  const windowRef = useRef<HTMLDivElement>(null);
  const gesture = useRef<Gesture | null>(null);

  function finish(event: PointerEvent<HTMLDivElement>) {
    const active = gesture.current;
    if (active?.id !== event.pointerId) return;
    gesture.current = null;
    if (active.timer !== null) clearTimeout(active.timer);
    const root = event.currentTarget;
    if (root.hasPointerCapture(event.pointerId)) root.releasePointerCapture(event.pointerId);
    if (event.type !== "pointerup" || active.start !== null || active.moved || active.held || !onSeek) return;
    const { left, width } = root.getBoundingClientRect();
    const x = event.clientX - left;
    if (Math.abs(x - active.x) > TAP_SLOP_PX) return;
    const time = timeAtX(x, width, { start: 0, span: end }, end);
    onSeek(time);
    onViewChange(Math.min(end - view.span, Math.max(0, time - view.span / 2)), true);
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
          start: event.target === windowRef.current ? view.start : null,
          moved: false,
          held: false,
          timer: null,
        };
        if (active.start === null && (event.pointerType === "touch" || event.pointerType === "pen")) {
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
        const dx = event.clientX - left - active.x;
        if (active.start !== null) {
          onViewChange(panViewStart(active.start, dx, width, end, view.span), false);
        } else if (Math.abs(dx) > TAP_SLOP_PX) {
          active.moved = true;
        }
      }}
      onPointerUp={finish}
      onPointerCancel={finish}
      onLostPointerCapture={finish}
      className={`relative h-20 w-full touch-pan-y select-none${onSeek ? " cursor-pointer" : ""}`}
    >
      <div className="absolute inset-x-0 bottom-0 top-4 overflow-hidden rounded-lg bg-surface-container">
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
        <div
          ref={windowRef}
          data-testid="overview-window"
          aria-hidden="true"
          className="absolute inset-y-0 rounded-sm inset-ring-2 inset-ring-secondary bg-secondary/10 cursor-grab"
          style={{ left: pct(view.start), width: pct(view.span) }}
        />
        {currentTime !== null && (
          <span
            data-testid="overview-cursor"
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 z-[2] w-0.5 -translate-x-1/2 bg-on-surface"
            style={{ left: pct(Math.min(end, Math.max(0, currentTime))) }}
          />
        )}
      </div>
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
          onClick={onSeek ? (event) => { event.stopPropagation(); onSeek(track.startTime); } : undefined}
          disabled={!onSeek}
        />
      ))}
    </div>
  );
}
