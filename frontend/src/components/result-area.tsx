import type { Track } from "@/lib/tracks";
import { TrackList } from "./track-list";

type Props = {
  tracks: Track[];
  durationSeconds: number | null;
};

// The tracklist (013); 014 adds the export.
export function ResultArea({ tracks, durationSeconds }: Props) {
  return (
    <section
      aria-label="분석 결과"
      className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep"
    >
      <h2 className="text-xl font-bold text-on-surface">트랙</h2>
      <TrackList tracks={tracks} durationSeconds={durationSeconds} />
    </section>
  );
}
