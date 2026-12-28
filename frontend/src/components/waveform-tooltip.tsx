import { labelsAt, type Segment } from "@/lib/segments";
import { formatTimestamp } from "@/lib/timecode";
import { trackAtTime, type Track } from "@/lib/tracks";
import { describeLabels, TOOLTIP, TOOLTIP_ALIGN, tooltipAnchor } from "@/lib/waveform";

type Props = {
  ratio: number;
  time: number;
  end: number;
  tracks: Track[];
  segments: Segment[];
  loudness: number[];
};

function songLabel(track: Track | null) {
  if (!track || track.kind !== "song") return null;
  if (track.title) return track.artist ? `${track.title} · ${track.artist}` : track.title;
  const candidate = track.suggestions?.[0];
  return candidate ? `후보 · ${candidate.title} · ${candidate.artist}` : "곡명 미확인";
}

export function WaveformTooltip({ ratio, time, end, tracks, segments, loudness }: Props) {
  const anchor = tooltipAnchor(ratio);
  const song = songLabel(trackAtTime(tracks, time, end));
  const sample = loudness[Math.floor(time)];
  const left = `${anchor.left}%`;
  return (
    <>
      <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 w-px bg-on-surface/70" style={{ left }} />
      <div
        aria-hidden="true"
        className={`${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface shadow-md [overflow-wrap:anywhere]`}
        style={{ left }}
      >
        {song && <strong className="mb-0.5 block text-sm">{song}</strong>}
        {formatTimestamp(time, end >= 3600)} · {describeLabels(labelsAt(segments, time))}
        {sample !== undefined && ` · 음량 ${sample}`}
      </div>
    </>
  );
}
