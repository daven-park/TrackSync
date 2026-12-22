import { labelAt, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";
import { useElementWidth } from "@/lib/use-element-width";
import { aggregateBars, DISPLAY_METHOD, overviewBarCount, type View } from "@/lib/waveform";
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

export function WaveformOverview({ loudness, segments, tracks, end, currentTime, view, onSeek }: Props) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const bars = overviewBarCount(width);
  const values = aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD);
  const labels = values.map((_, i) => labelAt(segments, ((i + 0.5) / bars) * end));
  const pct = (time: number) => `${(time / end) * 100}%`;
  const useHours = end >= 3600;

  return (
    <div
      ref={ref}
      data-testid="waveform-overview"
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
          onClick={onSeek ? (event) => { event.stopPropagation(); onSeek(track.startTime); } : undefined}
          disabled={!onSeek}
        />
      ))}
    </div>
  );
}
