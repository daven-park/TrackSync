import { useMemo, useRef, useState, type PointerEvent } from "react";
import { exclusiveLabelAt, labelsAt, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import { useElementWidth } from "@/lib/use-element-width";
import {
  aggregateBars, describeLabels, detailBarCount, DISPLAY_METHOD, keyPreview, timeAtX,
  LONG_PRESS_MS, TAP_SLOP_PX, TOOLTIP, TOOLTIP_ALIGN, tooltipAnchor, type View,
} from "@/lib/waveform";
import { LoudnessBars } from "./loudness-bars";
import { FOCUS } from "./ui";

type ActivePointer = {
  id: number;
  x: number;
  moved: boolean;
  held: boolean;
  timer: ReturnType<typeof setTimeout> | null;
};

type Props = {
  loudness: number[];
  segments: Segment[];
  end: number;
  currentTime: number | null;
  view: View;
  onViewChange: (start: number, follow: boolean) => void;
  onSeek?: (seconds: number) => void;
};

export function WaveformDetail({ loudness, segments, end, currentTime, view, onViewChange, onSeek }: Props) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [preview, setPreview] = useState<number | null>(null);
  const [hover, setHover] = useState<{ x: number; time: number } | null>(null);
  const describe = (t: number) => describeLabels(labelsAt(segments, t));
  const anchor = hover && tooltipAnchor(hover.x);
  const sample = hover && loudness[Math.floor(hover.time)];
  const pointer = useRef<ActivePointer | null>(null);
  const { start, span } = view;
  const bars = detailBarCount(span, width);
  const { values, labels } = useMemo(() => {
    const values = aggregateBars(loudness, start, start + span, bars, DISPLAY_METHOD);
    return {
      values,
      labels: values.map((_, i) => exclusiveLabelAt(segments, start + ((i + 0.5) / values.length) * span)),
    };
  }, [loudness, segments, start, span, bars]);
  const pct = (time: number) => `${((time - start) / span) * 100}%`;
  const useHours = end >= 3600;
  const value = preview ?? currentTime ?? start;
  const valueText = `${formatTimestamp(value, useHours)} · ${describe(value)}`;
  const previewAnchor = preview !== null && tooltipAnchor((preview - start) / span);

  if (!onSeek && preview !== null) setPreview(null);

  function pointerTime(event: PointerEvent<HTMLDivElement>) {
    const { left, width } = event.currentTarget.getBoundingClientRect();
    return timeAtX(event.clientX - left, width, view, end);
  }

  function finish(event: PointerEvent<HTMLDivElement>) {
    const active = pointer.current;
    if (active?.id !== event.pointerId) return;
    pointer.current = null;
    if (active.timer !== null) clearTimeout(active.timer);
    setPreview(null);
    const root = event.currentTarget;
    if (root.hasPointerCapture(event.pointerId)) root.releasePointerCapture(event.pointerId);
    if (event.type === "pointerup" && !(active.held && !active.moved)) {
      onSeek?.(pointerTime(event));
    }
  }

  return (
    <div className="flex flex-col gap-1">
      <div
        ref={ref}
        data-testid="waveform-detail"
        className={`relative h-24 w-full touch-pan-y select-none [-webkit-touch-callout:none]${onSeek ? ` ${FOCUS} cursor-ew-resize` : ""}`}
        {...(onSeek && {
          role: "slider",
          tabIndex: 0,
          "aria-label": "재생 위치",
          "aria-valuemin": 0,
          "aria-valuemax": Math.round(end),
          "aria-valuenow": Math.round(value),
          "aria-valuetext": valueText,
          onKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
            const next = keyPreview(event.key, event.shiftKey, value, end);
            if (next !== null) {
              event.preventDefault();
              setPreview(next);
              if (next < start || next > start + span) {
                onViewChange(Math.min(end - span, Math.max(0, next - span / 2)), false);
              }
            } else if ((event.key === "Enter" || event.key === " ") && preview !== null) {
              event.preventDefault();
              onSeek(preview);
              setPreview(null);
            } else if (event.key === "Escape") {
              setPreview(null);
            }
          },
        })}
        onPointerDown={(event) => {
          setHover(null);
          if (event.pointerType === "mouse" && event.button !== 0) return;
          if (!onSeek || pointer.current !== null) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          const active: ActivePointer = {
            id: event.pointerId, x: event.clientX, moved: false, held: false, timer: null,
          };
          if (event.pointerType === "touch" || event.pointerType === "pen") {
            active.timer = setTimeout(() => { active.held = true; }, LONG_PRESS_MS);
          }
          pointer.current = active;
          setPreview(pointerTime(event));
        }}
        onPointerMove={(event) => {
          const active = pointer.current;
          if (active?.id === event.pointerId) {
            active.moved ||= Math.abs(event.clientX - active.x) > TAP_SLOP_PX;
            setPreview(pointerTime(event));
          } else if (pointer.current === null && event.buttons === 0) {
            const { left, width } = event.currentTarget.getBoundingClientRect();
            const x = event.clientX - left;
            setHover({ x: x / width, time: timeAtX(x, width, view, end) });
          }
        }}
        onPointerLeave={() => setHover(null)}
        onPointerUp={finish}
        onPointerCancel={finish}
        onLostPointerCapture={finish}
      >
        <div className="absolute inset-0 overflow-hidden rounded-lg bg-surface-container">
          <LoudnessBars
            name="상세 음량 파형"
            from={start}
            to={start + span}
            values={values}
            labels={labels}
            playedUntil={currentTime}
          />
          {currentTime !== null && currentTime >= start && currentTime <= start + span && (
            <span
              data-testid="segment-cursor"
              aria-hidden="true"
              className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface"
              style={{ left: pct(currentTime) }}
            />
          )}
          {preview !== null && (
            <span
              data-testid="preview-cursor"
              aria-hidden="true"
              className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-secondary"
              style={{ left: pct(preview) }}
            />
          )}
        </div>
        {previewAnchor && (
          <div
            aria-hidden="true"
            className={`${TOOLTIP} ${TOOLTIP_ALIGN[previewAnchor.align]} bg-secondary tabular-nums text-on-secondary`}
            style={{ left: `${previewAnchor.left}%` }}
          >
            {valueText}
          </div>
        )}
        {preview === null && hover && anchor && (
          <div
            aria-hidden="true"
            className={`${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface`}
            style={{ left: `${anchor.left}%` }}
          >
            {formatTimestamp(hover.time, useHours)} · {describe(hover.time)}
            {sample !== undefined && ` · 음량 ${sample}`}
          </div>
        )}
      </div>
      <div aria-hidden="true" className="flex justify-between font-mono text-xs tabular-nums text-on-surface-variant">
        {[0, 1, 2, 3, 4].map((step) => (
          <span key={step} className={step === 1 || step === 3 ? "hidden sm:inline" : undefined}>
            {formatTimestamp(start + (span * step) / 4, useHours)}
          </span>
        ))}
      </div>
    </div>
  );
}
