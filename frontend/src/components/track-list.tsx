"use client";

import { formatLength, formatTimestamp, useHoursFor } from "@/lib/timecode";
import type { Track } from "@/lib/tracks";

type Props = {
  tracks: Track[]; // already in the API's order: start time, then id
  durationSeconds: number | null;
};

export function TrackList({ tracks, durationSeconds }: Props) {
  const useHours = useHoursFor(
    durationSeconds,
    tracks.map((track) => track.startTime),
  );
  return (
    <section aria-label="트랙 목록" tabIndex={-1} className="break-keep">
      {tracks.length === 0 ? (
        <p className="rounded-2xl border border-outline-variant bg-surface-container-lowest p-4 text-on-surface-variant">
          아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요.
        </p>
      ) : (
        <ul className="divide-y divide-outline-variant rounded-2xl border border-outline-variant bg-surface-container-lowest">
          {tracks.map((track) => (
            <li key={track.id} className="flex flex-col gap-1 p-3">
              <div className="flex items-center gap-3">
                <span className="font-mono tabular-nums text-primary">{formatTimestamp(track.startTime, useHours)}</span>
                {track.endTime !== null && (
                  <span className="font-mono tabular-nums text-on-surface-variant">
                    {formatLength(track.endTime - track.startTime)}
                  </span>
                )}
              </div>
              <p className="font-semibold break-words text-on-surface">{track.title ?? "제목 없음"}</p>
              {track.artist && <p className="text-sm break-words text-on-surface-variant">{track.artist}</p>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
