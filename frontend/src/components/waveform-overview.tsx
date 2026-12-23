import { useMemo, useRef, type PointerEvent } from "react";
import { exclusiveLabelAt, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { useElementWidth } from "@/lib/use-element-width";
import { aggregateBars, DISPLAY_METHOD, overviewBarCount, panViewStart, timeAtX, type View } from "@/lib/waveform";
import { LoudnessBars } from "./loudness-bars";
import { FOCUS } from "./ui";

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
  const bars = overviewBarCount(width);
  const { values, labels } = useMemo(() => {
    const values = aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD);
    return {
      values,
      labels: values.map((_, i) => exclusiveLabelAt(segments, ((i + 0.5) / values.length) * end)),
    };
  }, [loudness, segments, end, bars]);
  const pct = (time: number) => `${(time / end) * 100}%`;
  const useHours = end >= 3600;

  const windowRef = useRef<HTMLDivElement>(null);
  const gesture = useRef<{
    id: number;
    x: number;
    start: number | null;
    moved: boolean;
  } | null>(null);

  function finish(event: PointerEvent<HTMLDivElement>) {
    const active = gesture.current;
    if (active?.id !== event.pointerId) return;
    gesture.current = null;
    const root = event.currentTarget;
    if (root.hasPointerCapture(event.pointerId)) root.releasePointerCapture(event.pointerId);
    if (event.type !== "pointerup" || active.start !== null || active.moved || !onSeek) return;
    const { left, width } = root.getBoundingClientRect();
    const x = event.clientX - left;
    if (Math.abs(x - active.x) > 4) return;
    const time = timeAtX(x, width, { start: 0, span: end }, end);
    onSeek(time);
    onViewChange(Math.min(end - view.span, Math.max(0, time - view.span / 2)), true);
  }

  return (
    <div
      ref={ref}
      data-testid="waveform-overview"
      onPointerDown={(event) => {
        if (event.pointerType === "mouse" && event.button !== 0) return;
        if (gesture.current) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        gesture.current = {
          id: event.pointerId,
          x: event.clientX - event.currentTarget.getBoundingClientRect().left,
          start: event.target === windowRef.current ? view.start : null,
          moved: false,
        };
      }}
      onPointerMove={(event) => {
        const active = gesture.current;
        if (active?.id !== event.pointerId) return;
        const { left, width } = event.currentTarget.getBoundingClientRect();
        const dx = event.clientX - left - active.x;
        if (active.start !== null) {
          onViewChange(panViewStart(active.start, dx, width, end, view.span), false);
        } else if (Math.abs(dx) > 4) {
          active.moved = true;
        }
      }}
      onPointerUp={finish}
      onPointerCancel={finish}
      onLostPointerCapture={finish}
      className={`relative h-12 w-full touch-pan-y select-none${onSeek ? " cursor-pointer" : ""}`}
    >
      <div className="absolute inset-0 overflow-hidden rounded-lg bg-surface-container">
        <LoudnessBars
          name="전체 음량 파형"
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
          className="absolute inset-y-0 rounded-md border-2 border-secondary bg-secondary/10 cursor-grab"
          style={{ left: pct(view.start), width: pct(view.span) }}
        />
        {currentTime !== null && (
          <span
            data-testid="overview-cursor"
            aria-hidden="true"
            className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface"
            style={{ left: pct(Math.min(end, Math.max(0, currentTime))) }}
          />
        )}
      </div>
      {tracks.filter((track) => track.title && track.startTime >= 0 && track.startTime <= end).map((track) => (
        <button
          key={track.id}
          type="button"
          aria-label={`${track.title} ${formatTimestamp(track.startTime, useHours)}`}
          className={`absolute top-1 z-10 size-2.5 -translate-x-1/2 rounded-full bg-on-surface ring-2 ring-surface-container-lowest ${FOCUS}`}
          style={{ left: pct(track.startTime) }}
          onPointerDown={(event) => event.stopPropagation()}
          onClick={onSeek ? (event) => { event.stopPropagation(); onSeek(track.startTime); } : undefined}
          disabled={!onSeek}
        />
      ))}
    </div>
  );
}
