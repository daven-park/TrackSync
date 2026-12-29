import { Disc3 } from "lucide-react";
import Image from "next/image";
import { useState } from "react";
import covers from "@/lib/album-art.json";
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

function coverKey(artist: string, title: string) {
  return JSON.stringify([artist.trim(), title.trim()]).normalize().toLowerCase();
}

const artwork = new Map(covers.map(([artist, title, url]) => [coverKey(artist, title), url]));

function AlbumAvatar({ url, title }: { url?: string; title: string }) {
  const [failed, setFailed] = useState(false);
  return url && !failed ? (
    <Image src={url} width={40} height={40} alt={`${title} 앨범 표지`}
      unoptimized loading="eager" referrerPolicy="no-referrer" onError={() => setFailed(true)}
      className="size-10 shrink-0 rounded-full object-cover ring-1 ring-on-surface/20" />
  ) : (
    <span data-testid="album-fallback" className="grid size-10 shrink-0 place-items-center rounded-full bg-surface">
      <Disc3 size={22} />
    </span>
  );
}

export function WaveformTooltip({ ratio, time, end, tracks, segments, loudness }: Props) {
  const anchor = tooltipAnchor(ratio);
  const track = trackAtTime(tracks, time, end);
  const song = track?.kind === "song" ? track : null;
  const info = song?.title ? song : song?.suggestions?.[0];
  const title = info?.title ?? "곡명 미확인";
  const key = coverKey(info?.artist ?? "", title);
  const sample = loudness[Math.floor(time)];
  const left = `${anchor.left}%`;
  const details = (
    <>
      {formatTimestamp(time, end >= 3600)} · {describeLabels(labelsAt(segments, time))}
      {sample !== undefined && ` · 음량 ${sample}`}
    </>
  );
  return (
    <>
      <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 w-px bg-on-surface/70" style={{ left }} />
      <div
        aria-hidden="true"
        className={`${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface shadow-md [overflow-wrap:anywhere]`}
        style={{ left }}
      >
        {song ? (
          <div className="flex items-center gap-2 py-1">
            <AlbumAvatar key={key} url={artwork.get(key)} title={title} />
            <div className="min-w-0">
              <strong className="mb-0.5 block text-sm">
                {!song.title && info && "후보 · "}{title}{info?.artist && ` · ${info.artist}`}
              </strong>
              {details}
            </div>
          </div>
        ) : details}
      </div>
    </>
  );
}
